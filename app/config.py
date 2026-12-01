"""Configurações da aplicação carregadas via variáveis de ambiente (.env)."""

from dataclasses import dataclass
import os
from pathlib import Path
import sys
from dotenv import load_dotenv

load_dotenv()


def _ensure_sqlite_dir(database_url: str) -> None:
    """Garante que o diretório pai de bancos SQLite locais exista."""
    if not database_url.startswith("sqlite:///"):
        return
    raw_path = database_url.removeprefix("sqlite:///")
    if raw_path in ("", ":memory:"):
        return
    db_path = Path(raw_path)
    if db_path.parent and str(db_path.parent) != ".":
        db_path.parent.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class Settings:
    """Configurações centralizadas da aplicação."""

    DATABASE_URL: str
    WEBHOOK_API_KEY: str
    SLEEP_TARGET_HOURS: float
    STEPS_TARGET: int
    TIMEZONE: str
    DEFAULT_LOCATION_NAME: str
    DEFAULT_LAT: float
    DEFAULT_LON: float
    PUBLIC_API_URL: str
    AUTO_WEATHER_SYNC_HOURS: int


def _get_env(key: str, default: str = "") -> str:
    """Lê variável de ambiente ou fallback em st.secrets (Streamlit Cloud)."""
    val = os.getenv(key)
    if val is not None and val.strip() != "":
        return val.strip()
    if "streamlit" in sys.modules:
        try:
            st_mod = sys.modules["streamlit"]
            if key in st_mod.secrets:
                secret_val = str(st_mod.secrets[key]).strip()
                if secret_val:
                    return secret_val
        except Exception:
            pass
    return default


def get_settings() -> Settings:
    """Lê as configurações atuais do ambiente com valores padrão seguros."""
    db_url = _get_env("DATABASE_URL", "sqlite:///./data/fitness_monitor.db")
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    _ensure_sqlite_dir(db_url)

    return Settings(
        DATABASE_URL=db_url,
        WEBHOOK_API_KEY=_get_env("WEBHOOK_API_KEY", ""),
        SLEEP_TARGET_HOURS=float(_get_env("SLEEP_TARGET_HOURS", "8.0")),
        STEPS_TARGET=int(_get_env("STEPS_TARGET", "10000")),
        TIMEZONE=_get_env("TIMEZONE", "America/Sao_Paulo") or "America/Sao_Paulo",
        DEFAULT_LOCATION_NAME=_get_env("DEFAULT_LOCATION_NAME", "Florianópolis")
        or "Florianópolis",
        DEFAULT_LAT=float(_get_env("DEFAULT_LAT", "-27.6775")),
        DEFAULT_LON=float(_get_env("DEFAULT_LON", "-48.4828")),
        PUBLIC_API_URL=_get_env("PUBLIC_API_URL", "").rstrip("/"),
        AUTO_WEATHER_SYNC_HOURS=int(_get_env("AUTO_WEATHER_SYNC_HOURS", "0")),
    )


settings = get_settings()
