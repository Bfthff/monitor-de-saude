"""Testes automatizados para o receptor idempotente do HC Webhook (v1.1.1)."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import api as api_module
from app import config as config_module
from app.database import Base, get_db


@pytest.fixture()
def hc_client(monkeypatch):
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
        yield client

    api_module.app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_hc_webhook_top_level_payload_and_idempotent_steps(hc_client):
    payload_1 = {
        "timestamp": "2026-11-30T10:00:00-03:00",
        "app_version": "1.9.28",
        "steps": [
            {
                "start_time": "2026-11-30T07:00:00-03:00",
                "end_time": "2026-11-30T07:30:00-03:00",
                "count": 3200,
            }
        ],
        "distance": [
            {
                "start_time": "2026-11-30T07:00:00-03:00",
                "end_time": "2026-11-30T07:30:00-03:00",
                "meters": 2500,
            }
        ],
        "resting_heart_rate": [
            {"time": "2026-11-30T06:30:00-03:00", "bpm": 52}
        ],
        "sleep": [
            {
                "start_time": "2026-11-29T23:00:00-03:00",
                "end_time": "2026-11-30T06:30:00-03:00",
                "stages": [
                    {
                        "start_time": "2026-11-29T23:00:00-03:00",
                        "end_time": "2026-11-30T00:30:00-03:00",
                        "stage": "DEEP",
                    },
                    {
                        "start_time": "2026-11-30T00:30:00-03:00",
                        "end_time": "2026-11-30T04:30:00-03:00",
                        "stage": "LIGHT",
                    },
                    {
                        "start_time": "2026-11-30T04:30:00-03:00",
                        "end_time": "2026-11-30T06:15:00-03:00",
                        "stage": "REM",
                    },
                    {
                        "start_time": "2026-11-30T06:15:00-03:00",
                        "end_time": "2026-11-30T06:30:00-03:00",
                        "stage": "AWAKE",
                    },
                ],
            }
        ],
    }

    resp1 = hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_1)
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert body1["status"] == "ok"
    assert body1["steps_synced"] == 1
    assert body1["sleep_synced"] == 1
    assert body1["heart_rate_days"] == 1

    # Reenviar exatamente o mesmo intervalo NÃO pode duplicar os passos (idempotência)
    resp_dup = hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_1)
    assert resp_dup.status_code == 200
    steps_list = hc_client.get("/api/v1/steps").json()
    assert len(steps_list) == 1
    assert steps_list[0]["steps_count"] == 3200
    assert steps_list[0]["distance_km"] == 2.5

    # Enviar um novo intervalo no mesmo dia soma corretamente com o anterior
    payload_2 = {
        "steps": [
            {
                "start_time": "2026-11-30T09:00:00-03:00",
                "end_time": "2026-11-30T09:30:00-03:00",
                "count": 1800,
            }
        ]
    }
    resp2 = hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_2)
    assert resp2.status_code == 200
    steps_list = hc_client.get("/api/v1/steps").json()
    assert steps_list[0]["steps_count"] == 5000

    # Enviar um resumo do dia inteiro (>= 20h) usa max(resumo_dia, soma_sub_intervalos) sem somar em dobro
    payload_full_day = {
        "steps": [
            {
                "start_time": "2026-11-30T00:00:00-03:00",
                "end_time": "2026-11-30T23:59:00-03:00",
                "count": 7200,
            }
        ]
    }
    hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_full_day)
    steps_list = hc_client.get("/api/v1/steps").json()
    assert steps_list[0]["steps_count"] == 7200

    sleep_list = hc_client.get("/api/v1/sleep").json()
    assert len(sleep_list) == 1
    assert sleep_list[0]["sleep_date"] == "2026-11-30"
    assert sleep_list[0]["deep_sleep_minutes"] == 90.0
    assert sleep_list[0]["rem_sleep_minutes"] == 105.0
    assert sleep_list[0]["resting_hr"] == 52.0


def test_hc_webhook_nested_data_camelcase_and_int_stages(hc_client):
    nested_payload = {
        "sync_timestamp": 1795950000000,
        "data": {
            "steps": [
                {
                    "startTime": "2026-11-29T10:00:00-03:00",
                    "endTime": "2026-11-29T10:30:00-03:00",
                    "count": 4100,
                }
            ],
            "heart_rate": [
                {
                    "startTime": "2026-11-29T02:00:00-03:00",
                    "samples": [
                        {"time": "2026-11-29T02:00:00-03:00", "beatsPerMinute": 48},
                        {"time": "2026-11-29T03:00:00-03:00", "beatsPerMinute": 50},
                        {"time": "2026-11-29T04:00:00-03:00", "beatsPerMinute": 54},
                    ],
                }
            ],
            "sleep": [
                {
                    "startTime": "2026-11-28T23:30:00-03:00",
                    "endTime": "2026-11-29T06:30:00-03:00",
                    "stages": [
                        {
                            "startTime": "2026-11-28T23:30:00-03:00",
                            "endTime": "2026-11-29T01:00:00-03:00",
                            "stageType": 5,
                        },
                        {
                            "startTime": "2026-11-29T01:00:00-03:00",
                            "endTime": "2026-11-29T05:00:00-03:00",
                            "stageType": 4,
                        },
                        {
                            "startTime": "2026-11-29T05:00:00-03:00",
                            "endTime": "2026-11-29T06:20:00-03:00",
                            "stageType": 6,
                        },
                        {
                            "startTime": "2026-11-29T06:20:00-03:00",
                            "endTime": "2026-11-29T06:30:00-03:00",
                            "stageType": 1,
                        },
                    ],
                }
            ],
        },
    }

    resp = hc_client.post("/api/v1/webhooks/hc-webhook", json=nested_payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["steps_synced"] == 1
    assert body["sleep_synced"] == 1
    assert body["heart_rate_days"] == 1

    sleep_row = hc_client.get("/api/v1/sleep").json()[0]
    assert sleep_row["deep_sleep_minutes"] == 90.0
    assert sleep_row["light_sleep_minutes"] == 240.0
    assert sleep_row["rem_sleep_minutes"] == 80.0
    assert sleep_row["awake_minutes"] == 10.0
    assert sleep_row["resting_hr"] is not None and 48.0 <= sleep_row["resting_hr"] <= 50.0


def test_hc_webhook_empty_ping_returns_200_and_logs(hc_client):
    resp = hc_client.post("/api/v1/webhooks/hc-webhook", json={"ping": True})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ignored"
    assert "ping" in data["detected_keys"]

    logs = hc_client.get("/api/v1/webhooks/logs").json()
    assert len(logs) == 1
    assert logs[0]["status"] == "ignored"
    assert logs[0]["source"] == "hc_webhook"


def test_hc_webhook_cumulative_midnight_steps_do_not_double_count(hc_client):
    # Simula payload real do HC Webhook v1.9.33: 00:00:00 -> hora atual
    payload_15h = {
        "steps": [
            {
                "count": 3608,
                "start_time": "2026-11-30T00:00:00-03:00",
                "end_time": "2026-11-30T15:42:01-03:00",
            }
        ],
        "distance": [
            {
                "meters": 1523.3,
                "start_time": "2026-11-30T00:00:00-03:00",
                "end_time": "2026-11-30T15:42:01-03:00",
            }
        ],
    }
    payload_17h = {
        "steps": [
            {
                "count": 4500,
                "start_time": "2026-11-30T00:00:00-03:00",
                "end_time": "2026-11-30T17:00:00-03:00",
            }
        ],
        "distance": [
            {
                "meters": 2100.0,
                "start_time": "2026-11-30T00:00:00-03:00",
                "end_time": "2026-11-30T17:00:00-03:00",
            }
        ],
    }

    assert hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_15h).status_code == 200
    assert hc_client.post("/api/v1/webhooks/hc-webhook", json=payload_17h).status_code == 200

    steps = hc_client.get("/api/v1/steps").json()
    assert len(steps) == 1
    assert steps[0]["steps_count"] == 4500
    assert steps[0]["distance_km"] == 2.1


def test_hc_webhook_query_param_api_key_auth(hc_client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_API_KEY", "chave-nuvem-123")

    unauth = hc_client.post("/api/v1/webhooks/hc-webhook", json={"ping": True})
    assert unauth.status_code == 401

    wrong = hc_client.post("/api/v1/webhooks/hc-webhook?api_key=errada", json={"ping": True})
    assert wrong.status_code == 401

    ok = hc_client.post("/api/v1/webhooks/hc-webhook?api_key=chave-nuvem-123", json={"ping": True})
    assert ok.status_code == 200


def test_supabase_database_kwargs_and_config_env_fallback(monkeypatch):
    from sqlalchemy.engine.url import make_url
    from app.database import _build_engine_kwargs, _normalize_database_url

    assert _normalize_database_url("postgres://u:p@host:5432/db").startswith("postgresql://")

    # Senha com caracteres especiais (@, #, :, /) e prefixo psql colado por engano
    dirty_url = "psql 'postgresql://postgres.proj:Minha@Senha#1:2/3@aws-0-sa-east-1.pooler.supabase.com:5432/postgres'"
    normalized = _normalize_database_url(dirty_url)
    parsed = make_url(normalized)
    assert parsed.username == "postgres.proj"
    assert parsed.password == "Minha@Senha#1:2/3"
    assert parsed.host == "aws-0-sa-east-1.pooler.supabase.com"
    assert parsed.port == 5432
    assert parsed.database == "postgres"
    assert _build_engine_kwargs("sqlite:///./data/test.db") == {
        "connect_args": {"check_same_thread": False}
    }
    assert _build_engine_kwargs("postgresql://postgres.abc:pwd@aws-0-sa-east-1.pooler.supabase.com:5432/postgres") == {
        "pool_pre_ping": True,
        "connect_args": {"sslmode": "require"},
    }
    assert _build_engine_kwargs("postgresql://u:p@aws-0.pooler.supabase.com:5432/postgres?sslmode=verify-full") == {
        "pool_pre_ping": True,
    }

    monkeypatch.setenv("PUBLIC_API_URL", "https://monitor-de-saude-api.onrender.com/")
    monkeypatch.setenv("AUTO_WEATHER_SYNC_HOURS", "12")
    cfg = config_module.get_settings()
    assert cfg.PUBLIC_API_URL == "https://monitor-de-saude-api.onrender.com"
    assert cfg.AUTO_WEATHER_SYNC_HOURS == 12
