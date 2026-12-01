"""Configuração de engine, sessão e inicialização do banco de dados."""

from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _normalize_database_url(url: str) -> str:
    """Converte prefixo postgres:// legado para postgresql:// compatível com SQLAlchemy 2."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def _build_engine_kwargs(url: str) -> dict:
    """Configura parâmetros do SQLAlchemy para SQLite local ou PostgreSQL/Supabase."""
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
        if "supabase." in url and "sslmode=" not in url:
            kwargs["connect_args"] = {"sslmode": "require"}
    return kwargs


DATABASE_URL = _normalize_database_url(settings.DATABASE_URL)

engine_kwargs = _build_engine_kwargs(DATABASE_URL)

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Classe base declarativa do SQLAlchemy 2.0."""


def init_db() -> None:
    """Cria as tabelas registradas no metadata caso ainda não existam."""
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Fornece uma sessão de banco por requisição e garante o fechamento."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
