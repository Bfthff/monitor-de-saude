"""Serviço de coleta (Open-Meteo), cálculo térmico e persistência de clima/qualidade do ar."""

from collections import defaultdict
from datetime import date
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DailyWeatherLog
from app.schemas import WeatherIn

FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def _safe_idx(values: list | None, idx: int) -> float | None:
    if not values or idx >= len(values):
        return None
    val = values[idx]
    return float(val) if val is not None else None


def compute_thermal_stress_score(data: dict) -> float:
    """Calcula índice de estresse ambiental/térmico (0 = ideal, 100 = severo)."""
    score = 0.0

    dew_point = data.get("dew_point_mean_c")
    if dew_point is not None:
        score += min(45.0, max(0.0, ((float(dew_point) - 13.0) / 11.0) * 45.0))

    temp_ref = data.get("apparent_temp_mean_c")
    if temp_ref is None:
        temp_ref = data.get("temp_max_c")
    if temp_ref is None:
        temp_ref = data.get("temp_mean_c")
    if temp_ref is not None:
        score += min(25.0, max(0.0, ((float(temp_ref) - 20.0) / 14.0) * 25.0))

    aqi = data.get("us_aqi_max")
    pm25 = data.get("pm2_5_mean")
    if aqi is not None:
        score += min(15.0, max(0.0, ((float(aqi) - 50.0) / 100.0) * 15.0))
    elif pm25 is not None:
        score += min(15.0, max(0.0, ((float(pm25) - 12.0) / 43.0) * 15.0))

    uv = data.get("uv_index_max")
    if uv is not None:
        score += min(10.0, max(0.0, ((float(uv) - 3.0) / 7.0) * 10.0))

    wind = data.get("wind_speed_max_kmh")
    precip = data.get("precipitation_mm")
    weather_penalty = 0.0
    if wind is not None and float(wind) > 35.0:
        weather_penalty += 2.5
    if precip is not None and float(precip) > 20.0:
        weather_penalty += 2.5
    score += min(5.0, weather_penalty)

    return round(min(100.0, max(0.0, score)), 1)


def _aggregate_air_quality_by_date(aq_json: dict) -> dict[str, dict[str, float]]:
    """Agrega séries horárias da Open-Meteo Air Quality por data (YYYY-MM-DD)."""
    hourly = aq_json.get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        return {}

    buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    fields = ("pm2_5", "pm10", "ozone", "us_aqi", "uv_index")

    for idx, ts in enumerate(times):
        day_key = str(ts)[:10]
        for field in fields:
            val = _safe_idx(hourly.get(field), idx)
            if val is not None:
                buckets[day_key][field].append(val)

    aggregated: dict[str, dict[str, float]] = {}
    for day_key, metrics in buckets.items():
        day_agg: dict[str, float] = {}
        if metrics["pm2_5"]:
            day_agg["pm2_5_mean"] = round(sum(metrics["pm2_5"]) / len(metrics["pm2_5"]), 2)
        if metrics["pm10"]:
            day_agg["pm10_mean"] = round(sum(metrics["pm10"]) / len(metrics["pm10"]), 2)
        if metrics["ozone"]:
            day_agg["ozone_mean"] = round(sum(metrics["ozone"]) / len(metrics["ozone"]), 2)
        if metrics["us_aqi"]:
            day_agg["us_aqi_max"] = round(max(metrics["us_aqi"]), 1)
        if metrics["uv_index"]:
            day_agg["uv_index_max_aq"] = round(max(metrics["uv_index"]), 1)
        aggregated[day_key] = day_agg

    return aggregated


def fetch_open_meteo_weather(
    days: int = 14,
    latitude: float | None = None,
    longitude: float | None = None,
    location_name: str | None = None,
    client: httpx.Client | None = None,
) -> list[WeatherIn]:
    """Busca clima diário e qualidade do ar horária na Open-Meteo e converte em WeatherIn."""
    cfg = get_settings()
    lat = latitude if latitude is not None else cfg.DEFAULT_LAT
    lon = longitude if longitude is not None else cfg.DEFAULT_LON
    loc_name = (location_name or cfg.DEFAULT_LOCATION_NAME).strip() or cfg.DEFAULT_LOCATION_NAME

    forecast_params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": cfg.TIMEZONE,
        "past_days": days,
        "forecast_days": 1,
        "daily": ",".join(
            [
                "temperature_2m_mean",
                "temperature_2m_max",
                "temperature_2m_min",
                "apparent_temperature_mean",
                "relative_humidity_2m_mean",
                "dew_point_2m_mean",
                "wind_speed_10m_max",
                "wind_direction_10m_dominant",
                "surface_pressure_mean",
                "precipitation_sum",
                "uv_index_max",
            ]
        ),
    }

    aq_params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": cfg.TIMEZONE,
        "past_days": days,
        "forecast_days": 1,
        "hourly": "pm2_5,pm10,ozone,us_aqi,uv_index",
    }

    owns_client = client is None
    http_client = client or httpx.Client(timeout=15.0)
    try:
        forecast_resp = http_client.get(FORECAST_API_URL, params=forecast_params)
        forecast_resp.raise_for_status()
        forecast_json = forecast_resp.json()

        aq_by_date: dict[str, dict[str, float]] = {}
        try:
            aq_resp = http_client.get(AIR_QUALITY_API_URL, params=aq_params)
            aq_resp.raise_for_status()
            aq_by_date = _aggregate_air_quality_by_date(aq_resp.json())
        except (httpx.HTTPError, ValueError):
            aq_by_date = {}
    finally:
        if owns_client:
            http_client.close()

    daily = forecast_json.get("daily") or {}
    dates = daily.get("time") or []
    records: list[WeatherIn] = []

    for idx, day_str in enumerate(dates):
        day_key = str(day_str)[:10]
        aq = aq_by_date.get(day_key, {})

        uv_forecast = _safe_idx(daily.get("uv_index_max"), idx)
        uv_val = uv_forecast if uv_forecast is not None else aq.get("uv_index_max_aq")

        raw_dict = {
            "weather_date": date.fromisoformat(day_key),
            "location_name": loc_name,
            "latitude": lat,
            "longitude": lon,
            "temp_mean_c": _safe_idx(daily.get("temperature_2m_mean"), idx),
            "temp_max_c": _safe_idx(daily.get("temperature_2m_max"), idx),
            "temp_min_c": _safe_idx(daily.get("temperature_2m_min"), idx),
            "apparent_temp_mean_c": _safe_idx(daily.get("apparent_temperature_mean"), idx),
            "humidity_mean_pct": _safe_idx(daily.get("relative_humidity_2m_mean"), idx),
            "dew_point_mean_c": _safe_idx(daily.get("dew_point_2m_mean"), idx),
            "wind_speed_max_kmh": _safe_idx(daily.get("wind_speed_10m_max"), idx),
            "wind_direction_deg": _safe_idx(daily.get("wind_direction_10m_dominant"), idx),
            "surface_pressure_hpa": _safe_idx(daily.get("surface_pressure_mean"), idx),
            "precipitation_mm": _safe_idx(daily.get("precipitation_sum"), idx),
            "uv_index_max": uv_val,
            "pm2_5_mean": aq.get("pm2_5_mean"),
            "pm10_mean": aq.get("pm10_mean"),
            "ozone_mean": aq.get("ozone_mean"),
            "us_aqi_max": aq.get("us_aqi_max"),
            "source": "open_meteo",
        }
        raw_dict["thermal_stress_score"] = compute_thermal_stress_score(raw_dict)
        records.append(WeatherIn.model_validate(raw_dict))

    return sorted(records, key=lambda r: r.weather_date)


def upsert_weather_log(
    db: Session,
    payload: WeatherIn,
    raw_json: str | None = None,
    commit: bool = True,
) -> DailyWeatherLog:
    """Insere ou atualiza o registro climático identificado por weather_date."""
    values = payload.model_dump()
    if values.get("thermal_stress_score") is None:
        values["thermal_stress_score"] = compute_thermal_stress_score(values)

    existing = db.scalar(
        select(DailyWeatherLog).where(DailyWeatherLog.weather_date == payload.weather_date)
    )
    if existing is not None:
        for field, value in values.items():
            setattr(existing, field, value)
        if raw_json is not None:
            existing.raw_payload = raw_json
        record = existing
    else:
        if raw_json is not None:
            values["raw_payload"] = raw_json
        record = DailyWeatherLog(**values)
        db.add(record)

    if commit:
        db.commit()
        db.refresh(record)
    else:
        db.flush()

    return record


def upsert_weather_batch(db: Session, records: list[WeatherIn]) -> list[DailyWeatherLog]:
    """Processa um lote de registros climáticos em uma única transação."""
    saved: list[DailyWeatherLog] = []
    for item in records:
        record = upsert_weather_log(
            db,
            item,
            raw_json=item.model_dump_json(),
            commit=False,
        )
        saved.append(record)
    db.commit()
    for record in saved:
        db.refresh(record)
    return saved


def sync_weather_from_open_meteo(
    db: Session,
    days: int = 14,
    latitude: float | None = None,
    longitude: float | None = None,
    location_name: str | None = None,
    client: httpx.Client | None = None,
) -> list[DailyWeatherLog]:
    """Coleta histórico recente + hoje da Open-Meteo e persiste no banco."""
    records = fetch_open_meteo_weather(
        days=days,
        latitude=latitude,
        longitude=longitude,
        location_name=location_name,
        client=client,
    )
    return upsert_weather_batch(db, records)


def list_weather_logs(db: Session, limit: int = 90) -> list[DailyWeatherLog]:
    """Lista registros climáticos ordenados da data mais recente para a mais antiga."""
    stmt = select(DailyWeatherLog).order_by(DailyWeatherLog.weather_date.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def delete_weather_log_by_date(db: Session, weather_date: date) -> bool:
    """Remove o registro climático da data especificada."""
    existing = db.scalar(
        select(DailyWeatherLog).where(DailyWeatherLog.weather_date == weather_date)
    )
    if existing is None:
        return False
    db.delete(existing)
    db.commit()
    return True
