"""API HTTP (Webhook) em FastAPI para coleta e consulta dos dados de sono."""

import asyncio
from contextlib import asynccontextmanager
from datetime import date
import hmac
import logging
from typing import Any
from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import RedirectResponse
import pandas as pd
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, get_db, init_db
from app.schemas import (
    SleepBatchIn,
    SleepIn,
    SleepOut,
    StepsBatchIn,
    StepsIn,
    StepsOut,
    WeatherIn,
    WeatherOut,
    WeatherSyncRequest,
)
from app.services.analytics import (
    build_environment_health_relation,
    build_sleep_analytics_df,
    build_steps_analytics_df,
    build_steps_sleep_relation,
    build_weather_analytics_df,
    compute_readiness_summary,
    compute_steps_summary,
    compute_weather_summary,
)
from app.services.sleep_service import (
    delete_sleep_log_by_date,
    list_sleep_logs,
    upsert_sleep_batch,
    upsert_sleep_log,
)
from app.services.steps_service import (
    delete_steps_log_by_date,
    list_steps_logs,
    upsert_steps_batch,
    upsert_steps_log,
)
from app.services.weather_service import (
    delete_weather_log_by_date,
    list_weather_logs,
    sync_weather_from_open_meteo,
    upsert_weather_log,
)
from app.services.hc_webhook_service import (
    list_webhook_events,
    process_hc_webhook_payload,
)


logger = logging.getLogger(__name__)


def _sync_weather_once() -> None:
    """Executa sincronização rápida de clima em sessão isolada."""
    with SessionLocal() as db:
        sync_weather_from_open_meteo(db, days=3)


async def _auto_weather_sync_loop(interval_hours: int) -> None:
    """Agenda sincronização periódica de clima em background na nuvem."""
    interval_seconds = max(1, interval_hours) * 3600
    while True:
        try:
            await asyncio.to_thread(_sync_weather_once)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Sincronização automática de clima falhou: %s", exc)
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inicializa as tabelas do banco e inicia sync periódico se configurado."""
    init_db()
    weather_task: asyncio.Task | None = None
    sync_hours = get_settings().AUTO_WEATHER_SYNC_HOURS
    if sync_hours > 0:
        weather_task = asyncio.create_task(_auto_weather_sync_loop(sync_hours))
    try:
        yield
    finally:
        if weather_task is not None:
            weather_task.cancel()
            try:
                await weather_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Monitor de Desempenho & Saúde - API v1.1.3",
    description="Webhook HTTP e API REST para Passos, Sono, Clima/Qualidade do Ar e HC Webhook Android.",
    version="1.1.3",
    lifespan=lifespan,
)


def verify_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    api_key: str | None = Query(default=None),
) -> None:
    """Valida X-API-Key ou query param api_key quando WEBHOOK_API_KEY estiver configurada."""
    expected_key = get_settings().WEBHOOK_API_KEY
    if not expected_key:
        return
    provided_key = x_api_key or api_key
    if not provided_key or not hmac.compare_digest(provided_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key inválida ou ausente (header X-API-Key ou query ?api_key=).",
        )


@app.get("/", include_in_schema=False)
def root_redirect() -> RedirectResponse:
    """Redireciona a raiz da API para a documentação interativa (/docs)."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health_check() -> dict:
    """Verifica disponibilidade da API e módulos ativos."""
    return {"status": "ok", "version": "1.1.3", "modules": ["sleep", "steps", "weather", "hc_webhook"]}


@app.post(
    "/api/v1/sleep",
    response_model=SleepOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_sleep(
    payload: SleepIn,
    db: Session = Depends(get_db),
) -> SleepOut:
    """Recebe dados de uma noite de sono (celular/webhook) e faz upsert por sleep_date."""
    record = upsert_sleep_log(db, payload, raw_json=payload.model_dump_json())
    return SleepOut.model_validate(record)


@app.post(
    "/api/v1/sleep/batch",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_sleep_batch(
    payload: SleepBatchIn,
    db: Session = Depends(get_db),
) -> dict:
    """Importa um lote de registros de sono em transação única."""
    saved = upsert_sleep_batch(db, payload.records)
    return {
        "imported": len(saved),
        "records": [SleepOut.model_validate(item) for item in saved],
    }


@app.get(
    "/api/v1/sleep",
    response_model=list[SleepOut],
    dependencies=[Depends(verify_api_key)],
)
def get_sleep_history(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[SleepOut]:
    """Lista os registros recentes de sono ordenados da data mais recente para a mais antiga."""
    records = list_sleep_logs(db, limit=limit)
    return [SleepOut.model_validate(item) for item in records]


@app.get(
    "/api/v1/sleep/readiness",
    dependencies=[Depends(verify_api_key)],
)
def get_sleep_readiness(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Retorna o índice de prontidão diária, dívida de sono 7d e tendências EWMA."""
    target_hours = get_settings().SLEEP_TARGET_HOURS
    records = list_sleep_logs(db, limit=limit)
    df = build_sleep_analytics_df(records, target_hours=target_hours)
    return compute_readiness_summary(df, target_hours=target_hours)


@app.delete(
    "/api/v1/sleep/{sleep_date}",
    dependencies=[Depends(verify_api_key)],
)
def delete_sleep(
    sleep_date: date,
    db: Session = Depends(get_db),
) -> dict:
    """Remove o registro de sono de uma data específica."""
    deleted = delete_sleep_log_by_date(db, sleep_date)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum registro encontrado para {sleep_date}.",
        )
    return {"deleted": True, "sleep_date": str(sleep_date)}


@app.post(
    "/api/v1/steps",
    response_model=StepsOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_steps(
    payload: StepsIn,
    db: Session = Depends(get_db),
) -> StepsOut:
    """Recebe contagem diária de passos (Android/webhook) e faz upsert por step_date."""
    record = upsert_steps_log(db, payload, raw_json=payload.model_dump_json())
    return StepsOut.model_validate(record)


@app.post(
    "/api/v1/steps/quick",
    response_model=StepsOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_steps_quick(
    steps: int = Query(..., gt=0, le=250000),
    step_date: date | None = Query(default=None),
    distance_km: float | None = Query(default=None, ge=0, le=300),
    notes: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> StepsOut:
    """Endpoint simplificado via query string para envio rápido de passos pelo celular."""
    payload = StepsIn(
        steps=steps,
        step_date=step_date,
        distance_km=distance_km,
        notes=notes,
        source="mobile_quick_url",
    )
    record = upsert_steps_log(db, payload, raw_json=payload.model_dump_json())
    return StepsOut.model_validate(record)


@app.post(
    "/api/v1/steps/batch",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_steps_batch(
    payload: StepsBatchIn,
    db: Session = Depends(get_db),
) -> dict:
    """Importa um lote de registros de passos em transação única."""
    saved = upsert_steps_batch(db, payload.records)
    return {
        "imported": len(saved),
        "records": [StepsOut.model_validate(item) for item in saved],
    }


@app.get(
    "/api/v1/steps",
    response_model=list[StepsOut],
    dependencies=[Depends(verify_api_key)],
)
def get_steps_history(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[StepsOut]:
    """Lista registros diários de passos do mais recente para o mais antigo."""
    records = list_steps_logs(db, limit=limit)
    return [StepsOut.model_validate(item) for item in records]


@app.get(
    "/api/v1/steps/summary",
    dependencies=[Depends(verify_api_key)],
)
def get_steps_summary(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Retorna o resumo de passos com EWMA 7d/28d e ACWR."""
    target_steps = get_settings().STEPS_TARGET
    records = list_steps_logs(db, limit=limit)
    df = build_steps_analytics_df(records, target_steps=target_steps)
    return compute_steps_summary(df, target_steps=target_steps)


def _serialize_relation_df(relation: dict) -> dict:
    """Converte o DataFrame de cruzamento em lista JSON segura (sem NaN)."""
    rel_df = relation.pop("df")
    if not rel_df.empty:
        clean_df = rel_df.astype(object).where(pd.notna(rel_df), None)
        records_out = clean_df.to_dict(orient="records")
        for row in records_out:
            if row.get("date") is not None:
                row["date"] = str(row["date"])
    else:
        records_out = []
    relation["records"] = records_out
    return relation


@app.get(
    "/api/v1/analytics/steps-sleep",
    dependencies=[Depends(verify_api_key)],
)
def get_steps_sleep_relation(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Retorna o cruzamento estatístico e série temporal entre passos diários e sono."""
    cfg = get_settings()
    steps_records = list_steps_logs(db, limit=limit)
    sleep_records = list_sleep_logs(db, limit=limit)
    relation = build_steps_sleep_relation(
        steps_records,
        sleep_records,
        target_steps=cfg.STEPS_TARGET,
        target_sleep_hours=cfg.SLEEP_TARGET_HOURS,
    )
    return _serialize_relation_df(relation)


@app.get(
    "/api/v1/analytics/environment-health",
    dependencies=[Depends(verify_api_key)],
)
def get_environment_health_relation(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Cruza condições ambientais (clima/AQI/pressão) com passos e sono seguinte."""
    weather_records = list_weather_logs(db, limit=limit)
    steps_records = list_steps_logs(db, limit=limit)
    sleep_records = list_sleep_logs(db, limit=limit)
    relation = build_environment_health_relation(weather_records, steps_records, sleep_records)
    return _serialize_relation_df(relation)


@app.post(
    "/api/v1/weather/sync",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def sync_weather(
    payload: WeatherSyncRequest = Body(default_factory=WeatherSyncRequest),
    db: Session = Depends(get_db),
) -> dict:
    """Sincroniza histórico recente + hoje de clima e qualidade do ar via Open-Meteo."""
    saved = sync_weather_from_open_meteo(
        db,
        days=payload.days,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location_name=payload.location_name,
    )
    location = saved[-1].location_name if saved else (payload.location_name or get_settings().DEFAULT_LOCATION_NAME)
    return {
        "synced": len(saved),
        "location": location,
        "records": [WeatherOut.model_validate(item) for item in saved],
    }


@app.post(
    "/api/v1/weather",
    response_model=WeatherOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def ingest_weather(
    payload: WeatherIn,
    db: Session = Depends(get_db),
) -> WeatherOut:
    """Insere ou atualiza manualmente o registro climático de uma data."""
    record = upsert_weather_log(db, payload, raw_json=payload.model_dump_json())
    return WeatherOut.model_validate(record)


@app.get(
    "/api/v1/weather",
    response_model=list[WeatherOut],
    dependencies=[Depends(verify_api_key)],
)
def get_weather_history(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[WeatherOut]:
    """Lista os registros climáticos recentes ordenados do mais novo para o mais antigo."""
    records = list_weather_logs(db, limit=limit)
    return [WeatherOut.model_validate(item) for item in records]


@app.get(
    "/api/v1/weather/summary",
    dependencies=[Depends(verify_api_key)],
)
def get_weather_summary(
    limit: int = Query(default=90, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Retorna o resumo ambiental atual, variação de pressão 24h e alertas térmicos."""
    records = list_weather_logs(db, limit=limit)
    df = build_weather_analytics_df(records)
    return compute_weather_summary(df)


@app.delete(
    "/api/v1/weather/{weather_date}",
    dependencies=[Depends(verify_api_key)],
)
def delete_weather(
    weather_date: date,
    db: Session = Depends(get_db),
) -> dict:
    """Remove o registro climático de uma data específica."""
    deleted = delete_weather_log_by_date(db, weather_date)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum registro climático encontrado para {weather_date}.",
        )
    return {"deleted": True, "weather_date": str(weather_date)}


@app.delete(
    "/api/v1/steps/{step_date}",
    dependencies=[Depends(verify_api_key)],
)
def delete_steps(
    step_date: date,
    db: Session = Depends(get_db),
) -> dict:
    """Remove o registro de passos de uma data específica."""
    deleted = delete_steps_log_by_date(db, step_date)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum registro de passos encontrado para {step_date}.",
        )
    return {"deleted": True, "step_date": str(step_date)}


@app.post(
    "/api/v1/webhooks/hc-webhook",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def receive_hc_webhook(
    payload: dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Recebe payloads automáticos do app Android HC Webhook (Passos, Sono, FC, Distância)."""
    return process_hc_webhook_payload(db, payload)


@app.get(
    "/api/v1/webhooks/logs",
    dependencies=[Depends(verify_api_key)],
)
def get_webhook_logs(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Lista os últimos eventos recebidos pelos webhooks para diagnóstico."""
    events = list_webhook_events(db, limit=limit)
    return [
        {
            "id": ev.id,
            "received_at": ev.received_at.isoformat(),
            "source": ev.source,
            "status": ev.status,
            "steps_synced": ev.steps_synced,
            "sleep_synced": ev.sleep_synced,
            "summary": ev.summary,
            "raw_payload": ev.raw_payload,
        }
        for ev in events
    ]
