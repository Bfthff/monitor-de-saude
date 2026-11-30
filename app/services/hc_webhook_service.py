"""Adaptador idempotente para payloads do app Android HC Webhook (Health Connect)."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from typing import Any
from zoneinfo import ZoneInfo
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DailyStepsLog, SleepLog, WebhookEventLog
from app.schemas import SleepIn, SleepStageItem, StepsIn
from app.services.sleep_service import upsert_sleep_log
from app.services.steps_service import get_steps_log_by_date, upsert_steps_log

INT_STAGE_MAP: dict[int, str] = {
    1: "awake",
    2: "light",
    3: "awake",
    4: "light",
    5: "deep",
    6: "rem",
    7: "awake",
}

STR_STAGE_MAP: dict[str, str] = {
    "deep": "deep",
    "sleeping_deep": "deep",
    "light": "light",
    "sleeping_light": "light",
    "rem": "rem",
    "sleeping_rem": "rem",
    "awake": "awake",
    "awakening": "awake",
    "out_of_bed": "awake",
    "awake_in_bed": "awake",
    "sleeping": "light",
}


def _get_field(item: dict[str, Any], *names: str) -> Any:
    """Retorna o primeiro campo presente e não nulo dentre os aliases."""
    for name in names:
        if name in item and item[name] is not None:
            return item[name]
    return None


def _extract_metric_list(payload: dict[str, Any], aliases: tuple[str, ...]) -> list[dict[str, Any]]:
    """Extrai listas de registros no nível raiz ou dentro de payload['data']."""
    containers: list[dict[str, Any]] = [payload]
    if isinstance(payload.get("data"), dict):
        containers.append(payload["data"])

    extracted: list[dict[str, Any]] = []
    for container in containers:
        for alias in aliases:
            val = container.get(alias)
            if isinstance(val, list):
                extracted.extend(entry for entry in val if isinstance(entry, dict))
    return extracted


def _parse_ts_local(value: Any, tz_name: str) -> datetime | None:
    """Converte ISO 8601 ou Unix epoch (s/ms) para datetime local sem tzinfo."""
    if value is None:
        return None
    tz = ZoneInfo(tz_name)
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        num = float(value)
        seconds = num / 1000.0 if num > 1e11 else num
        dt = datetime.fromtimestamp(seconds, tz=timezone.utc)
    else:
        text = str(value).strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None

    if dt.tzinfo is not None:
        return dt.astimezone(tz).replace(tzinfo=None)
    return dt


def _resolve_interval_date(start_dt: datetime | None, end_dt: datetime | None, tz_name: str) -> date:
    """Resolve a data local do intervalo, evitando virar o dia quando termina exatamente à 00:00."""
    if start_dt is not None and end_dt is not None:
        if (
            end_dt > start_dt
            and end_dt.hour == 0
            and end_dt.minute == 0
            and end_dt.second == 0
            and start_dt.date() < end_dt.date()
        ):
            return (end_dt - timedelta(seconds=1)).date()
        return end_dt.date()
    if end_dt is not None:
        return end_dt.date()
    if start_dt is not None:
        return start_dt.date()
    return datetime.now(ZoneInfo(tz_name)).date()


def _interval_key_and_flag(
    day: date,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> tuple[str, bool, float]:
    """Gera chave idempotente; intervalos iniciados à 00:00:00 são cumulativos do dia."""
    span_hours = 0.0
    if start_dt is not None and end_dt is not None and end_dt > start_dt:
        span_hours = round((end_dt - start_dt).total_seconds() / 3600.0, 2)

    is_midnight_start = (
        start_dt is not None
        and start_dt.hour == 0
        and start_dt.minute == 0
        and start_dt.second == 0
    )
    if is_midnight_start or span_hours >= 20.0:
        return f"{day.isoformat()}|DAILY_CUMULATIVE", True, span_hours

    key = f"{start_dt.isoformat() if start_dt else 'na'}|{end_dt.isoformat() if end_dt else 'na'}"
    return key, False, span_hours


def _combine_interval_values(intervals: dict[str, dict[str, float | int | bool]]) -> float:
    """Combina leituras cumulativas diárias (substituição) e sub-intervalos (soma)."""
    cumulative_vals = [
        float(v["val"])
        for v in intervals.values()
        if v.get("is_cumulative") or float(v.get("span_hours", 0)) >= 20.0
    ]
    sub_vals = [
        float(v["val"])
        for v in intervals.values()
        if not v.get("is_cumulative") and float(v.get("span_hours", 0)) < 20.0
    ]
    return max(max(cumulative_vals, default=0.0), sum(sub_vals))


def _extract_distance_by_date(payload: dict[str, Any], tz_name: str) -> dict[date, float]:
    """Agrega distância em km por data local sem somar intervalos cumulativos em dobro."""
    items = _extract_metric_list(payload, ("distance", "distances", "Distance"))
    by_date_intervals: dict[date, dict[str, dict[str, float | bool]]] = defaultdict(dict)

    for item in items:
        km_val = _get_field(item, "km", "distance_km", "inKilometers")
        if km_val is None:
            meters_val = _get_field(item, "meters", "distance_meters", "inMeters", "distance", "value")
            if isinstance(meters_val, dict):
                meters_val = _get_field(meters_val, "inMeters", "meters", "value")
            if meters_val is None:
                continue
            km_num = float(meters_val) / 1000.0
        else:
            km_num = float(km_val)

        if km_num <= 0:
            continue
        start_dt = _parse_ts_local(_get_field(item, "start_time", "startTime", "time"), tz_name)
        end_dt = _parse_ts_local(_get_field(item, "end_time", "endTime"), tz_name) or start_dt
        day = _resolve_interval_date(start_dt, end_dt, tz_name)
        key, is_cum, span_hours = _interval_key_and_flag(day, start_dt, end_dt)
        by_date_intervals[day][key] = {
            "val": km_num,
            "is_cumulative": is_cum,
            "span_hours": span_hours,
        }

    return {day: round(_combine_interval_values(vals), 2) for day, vals in by_date_intervals.items()}


def _extract_calories_by_date(payload: dict[str, Any], tz_name: str) -> dict[date, float]:
    """Agrega calorias gastas (kcal) por data local sem somar intervalos cumulativos em dobro."""
    items = _extract_metric_list(
        payload,
        (
            "total_calories_burned",
            "totalCaloriesBurned",
            "active_calories_burned",
            "activeCaloriesBurned",
            "calories",
        ),
    )
    by_date_intervals: dict[date, dict[str, dict[str, float | bool]]] = defaultdict(dict)

    for item in items:
        kcal_val = _get_field(item, "kcal", "calories", "energy_kcal", "inKilocalories", "energy", "value")
        if isinstance(kcal_val, dict):
            kcal_val = _get_field(kcal_val, "inKilocalories", "kcal", "value")
        if kcal_val is None:
            continue
        kcal_num = float(kcal_val)
        if kcal_num <= 0:
            continue
        start_dt = _parse_ts_local(_get_field(item, "start_time", "startTime", "time"), tz_name)
        end_dt = _parse_ts_local(_get_field(item, "end_time", "endTime"), tz_name) or start_dt
        day = _resolve_interval_date(start_dt, end_dt, tz_name)
        key, is_cum, span_hours = _interval_key_and_flag(day, start_dt, end_dt)
        by_date_intervals[day][key] = {
            "val": kcal_num,
            "is_cumulative": is_cum,
            "span_hours": span_hours,
        }

    return {day: round(_combine_interval_values(vals), 1) for day, vals in by_date_intervals.items()}


def _extract_resting_hr_by_date(payload: dict[str, Any], tz_name: str) -> dict[date, float]:
    """Extrai FC de repouso por data (explícita ou percentil 10 das amostras noturnas)."""
    rhr_by_date: dict[date, list[float]] = defaultdict(list)

    explicit_items = _extract_metric_list(payload, ("resting_heart_rate", "restingHeartRate"))
    for item in explicit_items:
        bpm = _get_field(item, "bpm", "beats_per_minute", "beatsPerMinute", "value")
        if bpm is None or not (25 <= float(bpm) <= 220):
            continue
        ts = _parse_ts_local(
            _get_field(item, "time", "timestamp", "start_time", "startTime", "end_time", "endTime"),
            tz_name,
        )
        day = ts.date() if ts is not None else datetime.now(ZoneInfo(tz_name)).date()
        rhr_by_date[day].append(float(bpm))

    if rhr_by_date:
        return {day: round(sum(vals) / len(vals), 1) for day, vals in rhr_by_date.items()}

    # Fallback: amostras de heart_rate na janela noturna (00:00 - 07:00)
    hr_items = _extract_metric_list(payload, ("heart_rate", "heartRate"))
    nocturnal_by_date: dict[date, list[float]] = defaultdict(list)

    def _collect_hr_sample(ts_raw: Any, bpm_raw: Any) -> None:
        if bpm_raw is None or not (25 <= float(bpm_raw) <= 220):
            return
        dt = _parse_ts_local(ts_raw, tz_name)
        if dt is not None and 0 <= dt.hour < 7:
            nocturnal_by_date[dt.date()].append(float(bpm_raw))

    for item in hr_items:
        if isinstance(item.get("samples"), list):
            for sample in item["samples"]:
                if isinstance(sample, dict):
                    _collect_hr_sample(
                        _get_field(sample, "time", "timestamp"),
                        _get_field(sample, "bpm", "beats_per_minute", "beatsPerMinute", "value"),
                    )
        else:
            _collect_hr_sample(
                _get_field(item, "time", "timestamp", "start_time", "startTime"),
                _get_field(item, "bpm", "beats_per_minute", "beatsPerMinute", "value"),
            )

    return {
        day: round(float(np.percentile(vals, 10)), 1)
        for day, vals in nocturnal_by_date.items()
        if vals
    }


def _sync_steps_from_payload(
    db: Session,
    payload: dict[str, Any],
    tz_name: str,
) -> list[str]:
    """Processa intervalos de passos com merge idempotente para evitar contagem dupla."""
    step_items = _extract_metric_list(payload, ("steps", "step_count", "steps_count", "Steps"))
    if not step_items:
        return []

    distance_by_date = _extract_distance_by_date(payload, tz_name)
    calories_by_date = _extract_calories_by_date(payload, tz_name)

    grouped: dict[date, dict[str, dict[str, float | int | bool]]] = defaultdict(dict)
    for item in step_items:
        raw_count = _get_field(item, "count", "steps", "steps_count", "value")
        if raw_count is None:
            continue
        count_int = int(round(float(raw_count)))
        if count_int <= 0:
            continue

        start_dt = _parse_ts_local(_get_field(item, "start_time", "startTime", "time", "timestamp"), tz_name)
        end_dt = _parse_ts_local(_get_field(item, "end_time", "endTime"), tz_name) or start_dt
        step_day = _resolve_interval_date(start_dt, end_dt, tz_name)

        key, is_cumulative, span_hours = _interval_key_and_flag(step_day, start_dt, end_dt)
        grouped[step_day][key] = {
            "count": count_int,
            "span_hours": span_hours,
            "is_cumulative": is_cumulative,
        }

    updated_dates: list[str] = []
    for step_day, new_intervals in sorted(grouped.items()):
        existing = get_steps_log_by_date(db, step_day)
        merged_intervals: dict[str, dict[str, float | int | bool]] = {}
        if existing is not None and existing.raw_payload:
            try:
                prev_raw = json.loads(existing.raw_payload)
                if isinstance(prev_raw, dict) and isinstance(prev_raw.get("intervals"), dict):
                    merged_intervals.update(prev_raw["intervals"])
            except (ValueError, TypeError):
                pass

        merged_intervals.update(new_intervals)

        cumulative_counts = [
            int(v["count"])
            for v in merged_intervals.values()
            if v.get("is_cumulative") or float(v.get("span_hours", 0)) >= 20.0
        ]
        sub_counts = [
            int(v["count"])
            for v in merged_intervals.values()
            if not v.get("is_cumulative") and float(v.get("span_hours", 0)) < 20.0
        ]
        total_steps = max(max(cumulative_counts, default=0), sum(sub_counts))
        if total_steps <= 0:
            continue

        steps_in = StepsIn(
            step_date=step_day,
            steps_count=total_steps,
            distance_km=distance_by_date.get(step_day),
            calories_kcal=calories_by_date.get(step_day),
            source="hc_webhook",
            notes=f"Sincronizado via HC Webhook ({len(merged_intervals)} intervalo(s))",
        )
        raw_meta = json.dumps({"intervals": merged_intervals}, ensure_ascii=False)
        upsert_steps_log(db, steps_in, raw_json=raw_meta, commit=False)
        updated_dates.append(str(step_day))

    return updated_dates


def _normalize_stage_name(raw_stage: Any) -> str | None:
    if raw_stage is None:
        return None
    if isinstance(raw_stage, int):
        return INT_STAGE_MAP.get(raw_stage)
    text = str(raw_stage).strip()
    if text.isdigit():
        return INT_STAGE_MAP.get(int(text))
    return STR_STAGE_MAP.get(text.lower())


def _sync_sleep_from_payload(
    db: Session,
    payload: dict[str, Any],
    rhr_by_date: dict[date, float],
    tz_name: str,
) -> list[str]:
    """Processa sessões de sono e estágios do Health Connect."""
    sleep_items = _extract_metric_list(payload, ("sleep", "sleep_sessions", "sleepSessions", "SleepSession"))
    if not sleep_items:
        return []

    by_date: dict[date, SleepIn] = {}
    for item in sleep_items:
        bedtime = _parse_ts_local(_get_field(item, "start_time", "startTime", "bedtime"), tz_name)
        wake_time = _parse_ts_local(_get_field(item, "end_time", "endTime", "wake_time"), tz_name)

        parsed_stages: list[SleepStageItem] = []
        raw_stages = item.get("stages")
        if isinstance(raw_stages, list):
            for st_item in raw_stages:
                if not isinstance(st_item, dict):
                    continue
                stage_name = _normalize_stage_name(_get_field(st_item, "stage", "stageType", "type"))
                if stage_name is None:
                    continue
                st_start = _parse_ts_local(_get_field(st_item, "start_time", "startTime"), tz_name)
                st_end = _parse_ts_local(_get_field(st_item, "end_time", "endTime"), tz_name)
                st_dur = _get_field(st_item, "duration_minutes", "durationMinutes")
                try:
                    parsed_stages.append(
                        SleepStageItem(
                            stage=stage_name,
                            start_time=st_start,
                            end_time=st_end,
                            duration_minutes=float(st_dur) if st_dur is not None else None,
                        )
                    )
                except ValueError:
                    continue

        sleep_day = wake_time.date() if wake_time is not None else None
        if sleep_day is None and parsed_stages:
            ends = [s.end_time for s in parsed_stages if s.end_time is not None]
            if ends:
                sleep_day = max(ends).date()

        try:
            sleep_in = SleepIn(
                sleep_date=sleep_day,
                bedtime=bedtime,
                wake_time=wake_time,
                duration_minutes=_get_field(item, "duration_minutes", "durationMinutes"),
                resting_hr=rhr_by_date.get(sleep_day) if sleep_day is not None else None,
                stages=parsed_stages or None,
                source="hc_webhook",
                notes="Sincronizado automaticamente via HC Webhook",
            )
        except ValueError:
            continue

        if sleep_in.sleep_date is not None:
            prev = by_date.get(sleep_in.sleep_date)
            if prev is None or (sleep_in.duration_minutes or 0) >= (prev.duration_minutes or 0):
                by_date[sleep_in.sleep_date] = sleep_in

    updated_dates: list[str] = []
    for sleep_day, sleep_in in sorted(by_date.items()):
        upsert_sleep_log(db, sleep_in, raw_json=sleep_in.model_dump_json(), commit=False)
        updated_dates.append(str(sleep_day))

    return updated_dates


def _enrich_existing_sleep_with_rhr(db: Session, rhr_by_date: dict[date, float]) -> None:
    """Preenche resting_hr em registros de sono já salvos caso chegue separado."""
    for day, rhr_val in rhr_by_date.items():
        existing = db.scalar(select(SleepLog).where(SleepLog.sleep_date == day))
        if existing is not None and existing.resting_hr is None:
            existing.resting_hr = rhr_val


def process_hc_webhook_payload(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    """Processa payload bruto do HC Webhook, atualiza tabelas e grava log de auditoria."""
    tz_name = get_settings().TIMEZONE
    safe_payload = payload if isinstance(payload, dict) else {}

    detected_keys = sorted(safe_payload.keys())
    if isinstance(safe_payload.get("data"), dict):
        detected_keys.extend(f"data.{k}" for k in sorted(safe_payload["data"].keys()))

    rhr_by_date = _extract_resting_hr_by_date(safe_payload, tz_name)
    steps_dates = _sync_steps_from_payload(db, safe_payload, tz_name)
    sleep_dates = _sync_sleep_from_payload(db, safe_payload, rhr_by_date, tz_name)
    if rhr_by_date:
        _enrich_existing_sleep_with_rhr(db, rhr_by_date)

    has_updates = bool(steps_dates or sleep_dates or rhr_by_date)
    status_str = "ok" if has_updates else "ignored"
    summary_text = (
        f"passos={len(steps_dates)} dia(s), sono={len(sleep_dates)} noite(s), fc_repouso={len(rhr_by_date)} dia(s)"
        if has_updates
        else f"ping/sem dados reconhecidos (chaves: {', '.join(detected_keys) or 'vazio'})"
    )

    event = WebhookEventLog(
        source="hc_webhook",
        status=status_str,
        steps_synced=len(steps_dates),
        sleep_synced=len(sleep_dates),
        summary=summary_text[:255],
        raw_payload=json.dumps(safe_payload, ensure_ascii=False)[:200000],
    )
    db.add(event)
    db.commit()

    return {
        "status": status_str,
        "steps_synced": len(steps_dates),
        "sleep_synced": len(sleep_dates),
        "heart_rate_days": len(rhr_by_date),
        "dates_updated": {"steps": steps_dates, "sleep": sleep_dates},
        "detected_keys": detected_keys,
        "summary": summary_text,
    }


def list_webhook_events(db: Session, limit: int = 10) -> list[WebhookEventLog]:
    """Lista os últimos eventos recebidos pelo webhook para diagnóstico e auditoria."""
    stmt = select(WebhookEventLog).order_by(WebhookEventLog.received_at.desc(), WebhookEventLog.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())
