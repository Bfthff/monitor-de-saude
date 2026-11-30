"""Testes automatizados para o módulo de Clima & Qualidade do Ar (v1.1.0)."""

from datetime import date
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import api as api_module
from app import config as config_module
from app.database import Base, get_db
from app.services import weather_service
from app.services.importers import generate_sample_sleep_data, generate_sample_steps_data
from app.services.sleep_service import upsert_sleep_batch
from app.services.steps_service import upsert_steps_batch


@pytest.fixture()
def weather_client(monkeypatch):
    """Cria TestClient com banco SQLite isolado em memória."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(api_module, "init_db", lambda: Base.metadata.create_all(bind=test_engine))
    monkeypatch.setenv("WEBHOOK_API_KEY", "")
    monkeypatch.setattr(config_module, "settings", config_module.get_settings())
    api_module.app.dependency_overrides[get_db] = override_get_db

    with TestClient(api_module.app) as client:
        yield client, TestingSessionLocal

    api_module.app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def _mock_open_meteo_transport(aq_status: int = 200) -> httpx.MockTransport:
    forecast_payload = {
        "daily": {
            "time": ["2026-11-28", "2026-11-29", "2026-11-30"],
            "temperature_2m_mean": [20.5, 24.0, 29.2],
            "temperature_2m_max": [24.0, 28.5, 34.0],
            "temperature_2m_min": [17.0, 20.1, 24.5],
            "apparent_temperature_mean": [20.0, 26.2, 33.5],
            "relative_humidity_2m_mean": [62.0, 78.0, 88.0],
            "dew_point_2m_mean": [12.5, 19.5, 23.2],
            "wind_speed_10m_max": [18.0, 22.0, 38.0],
            "wind_direction_10m_dominant": [135.0, 45.0, 190.0],
            "surface_pressure_mean": [1018.0, 1015.0, 1009.0],
            "precipitation_sum": [0.0, 2.4, 24.0],
            "uv_index_max": [6.0, 8.5, 10.5],
        }
    }
    aq_payload = {
        "hourly": {
            "time": [
                "2026-11-28T06:00",
                "2026-11-28T12:00",
                "2026-11-29T06:00",
                "2026-11-29T12:00",
                "2026-11-30T06:00",
                "2026-11-30T12:00",
            ],
            "pm2_5": [6.0, 10.0, 15.0, 25.0, 35.0, 45.0],
            "pm10": [12.0, 16.0, 24.0, 36.0, 50.0, 62.0],
            "ozone": [35.0, 45.0, 50.0, 60.0, 70.0, 80.0],
            "us_aqi": [25.0, 38.0, 55.0, 78.0, 105.0, 130.0],
            "uv_index": [2.0, 6.0, 3.0, 8.5, 4.0, 10.5],
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if "air-quality-api.open-meteo.com" in str(request.url):
            if aq_status != 200:
                return httpx.Response(aq_status, json={"error": True})
            return httpx.Response(200, json=aq_payload)
        return httpx.Response(200, json=forecast_payload)

    return httpx.MockTransport(handler)


def test_compute_thermal_stress_score():
    mild = {
        "dew_point_mean_c": 11.0,
        "apparent_temp_mean_c": 18.0,
        "us_aqi_max": 30.0,
        "uv_index_max": 3.0,
        "wind_speed_max_kmh": 15.0,
        "precipitation_mm": 0.0,
    }
    severe = {
        "dew_point_mean_c": 23.5,
        "apparent_temp_mean_c": 33.5,
        "us_aqi_max": 140.0,
        "uv_index_max": 10.0,
        "wind_speed_max_kmh": 40.0,
        "precipitation_mm": 25.0,
    }
    mild_score = weather_service.compute_thermal_stress_score(mild)
    severe_score = weather_service.compute_thermal_stress_score(severe)
    assert mild_score == 0.0
    assert severe_score > 80.0
    assert severe_score <= 100.0


def test_fetch_open_meteo_weather_with_mock_and_aq_aggregation():
    transport = _mock_open_meteo_transport(aq_status=200)
    with httpx.Client(transport=transport) as mock_client:
        records = weather_service.fetch_open_meteo_weather(
            days=3,
            latitude=-27.6775,
            longitude=-48.4828,
            location_name="Florianópolis",
            client=mock_client,
        )

    assert len(records) == 3
    assert records[0].weather_date == date(2026, 11, 28)
    assert records[0].pm2_5_mean == 8.0
    assert records[0].us_aqi_max == 38.0
    assert records[2].pm2_5_mean == 40.0
    assert records[2].us_aqi_max == 130.0
    assert records[2].thermal_stress_score > records[0].thermal_stress_score


def test_fetch_open_meteo_graceful_degradation_on_aq_503():
    transport = _mock_open_meteo_transport(aq_status=503)
    with httpx.Client(transport=transport) as mock_client:
        records = weather_service.fetch_open_meteo_weather(days=3, client=mock_client)

    assert len(records) == 3
    assert records[0].temp_mean_c == 20.5
    assert records[0].pm2_5_mean is None
    assert records[0].us_aqi_max is None
    assert records[0].thermal_stress_score is not None


def test_weather_sync_summary_and_environment_health_endpoints(weather_client, monkeypatch):
    client, SessionCls = weather_client
    transport = _mock_open_meteo_transport(aq_status=200)
    real_httpx_client = httpx.Client

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_httpx_client(*args, **kwargs)

    monkeypatch.setattr(weather_service.httpx, "Client", patched_client)

    # Sincronização via API + verificação de upsert idempotente
    sync_resp = client.post("/api/v1/weather/sync", json={"days": 3, "location_name": "Florianópolis"})
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["synced"] == 3
    assert sync_data["location"] == "Florianópolis"

    sync_resp2 = client.post("/api/v1/weather/sync", json={"days": 3})
    assert sync_resp2.status_code == 200
    assert len(client.get("/api/v1/weather").json()) == 3

    # Summary verifica Δ pressão 24h (1015.0 -> 1009.0 = -6.0 hPa) e alertas
    summary_resp = client.get("/api/v1/weather/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["has_data"] is True
    assert summary["pressure_delta_24h"] == -6.0
    assert summary["status_color"] == "red"
    assert any("Queda barométrica" in msg for msg in summary["insights"])

    # Popula passos e sono em datas alinhadas com 2026-11-28..30 e testa cruzamento
    with SessionCls() as db:
        sample_steps = generate_sample_steps_data(days=5)
        sample_sleep = generate_sample_sleep_data(days=5)
        upsert_steps_batch(db, sample_steps)
        upsert_sleep_batch(db, sample_sleep)

    env_resp = client.get("/api/v1/analytics/environment-health")
    assert env_resp.status_code == 200
    env_data = env_resp.json()
    assert env_data["has_weather"] is True
    assert len(env_data["records"]) == 3
