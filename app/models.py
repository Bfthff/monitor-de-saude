"""Modelos ORM do banco de dados."""

from datetime import date, datetime, timezone
from sqlalchemy import Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utc_now_naive() -> datetime:
    """Retorna timestamp UTC sem tzinfo para armazenamento consistente em SQLite/Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SleepLog(Base):
    """Registro diário de sono e telemetria fisiológica noturna."""

    __tablename__ = "sleep_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sleep_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    bedtime: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    wake_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    duration_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    time_in_bed_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    deep_sleep_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    light_sleep_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    rem_sleep_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    awake_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)

    sleep_efficiency: Mapped[float | None] = mapped_column(Float, nullable=True)
    sleep_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    resting_hr: Mapped[float | None] = mapped_column(Float, nullable=True)
    hrv_rmssd: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    respiratory_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    skin_temp_delta: Mapped[float | None] = mapped_column(Float, nullable=True)

    subjective_feeling: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )


class DailyStepsLog(Base):
    """Registro diário de passos e volume ambulatorial."""

    __tablename__ = "daily_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    step_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    steps_count: Mapped[int] = mapped_column(Integer, nullable=False)
    goal_steps: Mapped[int | None] = mapped_column(Integer, nullable=True, default=10000)

    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    active_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    calories_kcal: Mapped[float | None] = mapped_column(Float, nullable=True)
    floors_climbed: Mapped[int | None] = mapped_column(Integer, nullable=True)

    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )


class DailyWeatherLog(Base):
    """Registro diário de condições climáticas e qualidade do ar (Open-Meteo)."""

    __tablename__ = "daily_weather"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    weather_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    location_name: Mapped[str] = mapped_column(
        String(100), default="Florianópolis", nullable=False
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)

    temp_mean_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temp_max_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temp_min_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    apparent_temp_mean_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_mean_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    dew_point_mean_c: Mapped[float | None] = mapped_column(Float, nullable=True)

    wind_speed_max_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    surface_pressure_hpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    precipitation_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    uv_index_max: Mapped[float | None] = mapped_column(Float, nullable=True)

    pm2_5_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    ozone_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    us_aqi_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    thermal_stress_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    source: Mapped[str] = mapped_column(String(50), default="open_meteo", nullable=False)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False
    )


class WebhookEventLog(Base):
    """Auditoria de payloads recebidos pelo webhook do celular (HC Webhook)."""

    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive, nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(50), default="hc_webhook", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ok", nullable=False)
    steps_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sleep_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
