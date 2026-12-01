"""Monitor de Saúde e Desempenho — Frontend Streamlit (Design System v1.1.10)."""

from __future__ import annotations

import json
import math
from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app.config import settings
from app.database import SessionLocal, init_db
from app.schemas import SleepIn, StepsIn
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
from app.services.hc_webhook_service import list_webhook_events, process_hc_webhook_payload
from app.services.importers import (
    generate_csv_template,
    generate_sample_sleep_data,
    generate_sample_steps_data,
    generate_steps_csv_template,
    parse_samsung_health_or_generic_csv,
    parse_samsung_health_or_generic_steps_csv,
    parse_sleep_json,
    parse_steps_json,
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
from app.services.weather_service import list_weather_logs, sync_weather_from_open_meteo
from app.ui_theme import (
    PLOTLY_CONFIG,
    VARIABLE_ORDER,
    VARIABLES_META,
    apply_telemetry_plotly_theme,
    clean_status_text,
    compute_pairwise_correlation_matrix,
    get_theme,
    inject_design_system_css,
    render_brand_header,
    render_correlation_matrix,
    render_empty_state,
    render_metric_card,
    render_page_header,
    render_summary_strip,
)

st.set_page_config(
    page_title="Monitor Biométrico — Telemetria Diária",
    page_icon="▣",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PERIOD_DAYS: dict[str, int] = {
    "7D": 7,
    "14D": 14,
    "30D": 30,
    "90D": 90,
    "1A": 365,
}

PAGES: list[str] = ["Visão Geral", "Telemetria", "Dados & Conexões"]


def _init_session_state() -> None:
    st.session_state.setdefault("theme", "dark")
    st.session_state.setdefault("active_page", "Visão Geral")
    st.session_state.setdefault("period_key", "30D")
    st.session_state.setdefault("telemetry_discipline", "PASSOS")
    st.session_state.setdefault("telemetry_period", "30D")
    st.session_state.setdefault("data_section", "Samsung Health")
    st.session_state.setdefault("complete_days_only", False)
    st.session_state.setdefault("corr_var_a", "PAS")
    st.session_state.setdefault("corr_var_b", "SON")
    st.session_state.setdefault("corr_mode", "Temporal")


def _reindex_daily_gaps(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    """Reindex a date-indexed frame onto continuous daily dates so gaps remain NaN."""
    if df.empty or date_col not in df.columns:
        return df.copy()
    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col]).dt.normalize()
    work = work.sort_values(date_col).drop_duplicates(subset=[date_col], keep="last")
    full_range = pd.date_range(work[date_col].min(), work[date_col].max(), freq="D")
    work = work.set_index(date_col).reindex(full_range).rename_axis(date_col).reset_index()
    return work


def _status_kind_from_label(label: str) -> str:
    low = clean_status_text(label).lower()
    if any(k in low for k in ("baixo estresse", "confort", "ótimo", "otimo", "ideal", "equilibrad", "meta", "bom", "favor")):
        return "positive"
    if any(k in low for k in ("atenç", "atenc", "sobrec", "alta", "alto", "crít", "crit", "estresse", "alerta", "elevad", "ruim")):
        return "negative"
    if any(k in low for k in ("moderad", "baixo", "destrein", "ajuste")):
        return "warning"
    return "neutral"


def _compact_status_tag(label: str, domain: str = "") -> str:
    """Convert verbose analytics status labels into crisp 1-word Garmin-style tags."""
    cleaned = clean_status_text(label)
    if not cleaned:
        return "—"
    low = cleaned.lower()

    if domain == "sleep":
        if any(k in low for k in ("ótimo", "otimo", "pronto", "intenso", "ideal")):
            return "ALTA"
        if any(k in low for k in ("bom", "boa", "adequado", "estável", "estavel")):
            return "BOA"
        if any(k in low for k in ("moderad", "ajuste", "leve")):
            return "MODERADA"
        if any(k in low for k in ("baixo", "baixa", "atenç", "atenc", "fadiga", "crít", "crit", "alerta")):
            return "BAIXA"

    if domain == "steps":
        if any(k in low for k in ("equilibrad", "sweet spot", "ideal", "ótimo", "otimo", "meta")):
            return "IDEAL"
        if any(k in low for k in ("sobrec", "alto", "alta", "atenç", "atenc", "alerta")):
            return "SOBRECARGA"
        if "moderad" in low:
            return "MODERADA"
        if any(k in low for k in ("baixo", "baixa", "destrein")):
            return "BAIXA"

    if domain == "climate":
        if any(k in low for k in ("baixo estresse", "confort", "ideal", "favor")):
            return "CONFORTÁVEL"
        if "moderad" in low:
            return "MODERADO"
        if any(k in low for k in ("crít", "crit", "extremo", "alerta")):
            return "CRÍTICO"
        if any(k in low for k in ("alto", "alta", "elevad", "atenç", "atenc", "estresse")):
            return "ELEVADO"

    words = cleaned.split()
    return " ".join(words[:2]).upper()


def _build_unified_daily_df(
    steps_df: pd.DataFrame,
    sleep_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    period_days: int,
    complete_days_only: bool,
) -> pd.DataFrame:
    """Merge PAS, SON, CLI into continuous daily series with canonical variable columns."""
    frames: list[pd.DataFrame] = []

    if not steps_df.empty:
        s = steps_df[["step_date", "steps_count"]].copy()
        s["date"] = pd.to_datetime(s["step_date"]).dt.normalize()
        frames.append(s[["date", "steps_count"]].drop_duplicates("date", keep="last"))

    if not sleep_df.empty:
        sl = sleep_df[["sleep_date", "duration_hours", "sleep_score"]].copy()
        sl["date"] = pd.to_datetime(sl["sleep_date"]).dt.normalize()
        sl = sl.rename(columns={"duration_hours": "sleep_hours"})
        frames.append(sl[["date", "sleep_hours", "sleep_score"]].drop_duplicates("date", keep="last"))

    if not weather_df.empty:
        w = weather_df[["weather_date", "thermal_stress_score", "temp_mean_c"]].copy()
        w["date"] = pd.to_datetime(w["weather_date"]).dt.normalize()
        frames.append(w[["date", "thermal_stress_score", "temp_mean_c"]].drop_duplicates("date", keep="last"))

    if not frames:
        return pd.DataFrame(
            columns=["date", "steps_count", "sleep_hours", "thermal_stress_score", "alcohol_doses", "nutrition_score", "weight_kg"]
        )

    merged = frames[0]
    for nxt in frames[1:]:
        merged = pd.merge(merged, nxt, on="date", how="outer")

    for col in ("steps_count", "sleep_hours", "thermal_stress_score", "alcohol_doses", "nutrition_score", "weight_kg"):
        if col not in merged.columns:
            merged[col] = np.nan

    merged = merged.sort_values("date")
    max_dt = merged["date"].max()
    cutoff = max_dt - pd.Timedelta(days=period_days - 1)
    merged = merged[merged["date"] >= cutoff].copy()

    if complete_days_only:
        merged = merged.dropna(subset=["steps_count", "sleep_hours"])

    return _reindex_daily_gaps(merged, "date")


def _build_summary_strip_items(
    steps_sum: dict[str, Any],
    sleep_sum: dict[str, Any],
    weather_sum: dict[str, Any],
    steps_sleep_rel: dict[str, Any],
    env_rel: dict[str, Any],
    theme_name: str,
) -> list[dict[str, Any]]:
    t = get_theme(theme_name)

    # 1. Prontidão
    readiness = sleep_sum.get("readiness_score") if sleep_sum.get("has_data") else None
    sleep_lbl = sleep_sum.get("status_label", "") if sleep_sum.get("has_data") else ""
    sleep_kind = _status_kind_from_label(sleep_lbl)
    if sleep_kind == "neutral" and readiness is not None:
        sleep_kind = "positive" if float(readiness) >= 75 else ("warning" if float(readiness) >= 50 else "negative")

    # 2. Carga (ACWR)
    acwr = steps_sum.get("steps_acwr") if steps_sum.get("has_data") else None
    steps_lbl = steps_sum.get("status_label", "") if steps_sum.get("has_data") else ""
    steps_kind = _status_kind_from_label(steps_lbl)

    # 3. Ambiente
    stress = weather_sum.get("thermal_stress_score") if weather_sum.get("has_data") else None
    temp_c = weather_sum.get("temp_mean_c") if weather_sum.get("has_data") else None
    if stress is not None:
        env_kind = "positive" if float(stress) <= 35 else ("warning" if float(stress) <= 65 else "negative")
    else:
        env_kind = "neutral"

    # 4. Correlação líder (objetiva)
    paired_candidates: list[tuple[float, str, float, int]] = []
    p_s2s = int(steps_sleep_rel.get("paired_morning_days") or 0)
    r_s2s = steps_sleep_rel.get("corr_sleep_to_steps")
    if r_s2s is not None and p_s2s >= 7:
        paired_candidates.append((abs(float(r_s2s)), "SON × PAS", float(r_s2s), p_s2s))

    p_next = int(steps_sleep_rel.get("paired_next_days") or 0)
    r_deep = steps_sleep_rel.get("corr_steps_to_next_deep")
    if r_deep is not None and p_next >= 7:
        paired_candidates.append((abs(float(r_deep)), "PAS × PRO", float(r_deep), p_next))

    p_env = int(env_rel.get("paired_steps_days") or 0)
    r_clim = env_rel.get("corr_thermal_to_steps")
    if r_clim is not None and p_env >= 7:
        paired_candidates.append((abs(float(r_clim)), "CLI × PAS", float(r_clim), p_env))

    if paired_candidates:
        paired_candidates.sort(key=lambda item: item[0], reverse=True)
        _, corr_pair, corr_val, corr_n = paired_candidates[0]
        corr_str = f"{corr_val:+.2f}"
        corr_tag = f"{corr_pair} · n={corr_n}"
        corr_kind = "positive" if corr_val >= 0 else "negative"
    else:
        max_p = max(p_s2s, p_next, p_env)
        corr_str = f"{max_p}/7"
        corr_tag = "CALIBRANDO"
        corr_kind = "warning"

    return [
        {
            "label": "PRONTIDÃO",
            "value": f"{readiness:.0f}" if readiness is not None else "—",
            "unit": "/100",
            "tag": _compact_status_tag(sleep_lbl, "sleep") if sleep_lbl else "SEM DADOS",
            "status_kind": sleep_kind,
            "dot_color": t["sleep"],
        },
        {
            "label": "CARGA (ACWR)",
            "value": f"{acwr:.2f}" if acwr is not None else "—",
            "unit": "RAZÃO",
            "tag": _compact_status_tag(steps_lbl, "steps") if steps_lbl else "SEM DADOS",
            "status_kind": steps_kind,
            "dot_color": t["steps"],
        },
        {
            "label": "AMBIENTE",
            "value": f"{stress:.0f}" if stress is not None else "—",
            "unit": "/100",
            "tag": f"{temp_c:.1f}°C" if temp_c is not None else "SEM DADOS",
            "status_kind": env_kind,
            "dot_color": t["climate"],
        },
        {
            "label": "CORRELAÇÃO (r)",
            "value": corr_str,
            "unit": "" if paired_candidates else "DIAS",
            "tag": corr_tag,
            "status_kind": corr_kind,
            "dot_color": t["brand_accent"],
        },
    ]


@st.dialog("Registro Diário — QuickLog")
def _open_quick_log_drawer() -> None:
    """QuickLogDrawer modal for manual Steps and Sleep entry."""
    tab_steps, tab_sleep = st.tabs(["PASSOS", "SONO"])

    with tab_steps:
        with st.form("quick_steps_form"):
            c1, c2 = st.columns(2)
            step_dt = c1.date_input("Data", value=date.today(), key="ql_step_date")
            steps_val = c2.number_input("Passos", min_value=0, max_value=150000, value=8500, step=250)
            c3, c4 = st.columns(2)
            dist_km = c3.number_input("Distância (km)", min_value=0.0, max_value=200.0, value=6.2, step=0.1)
            active_min = c4.number_input("Minutos ativos", min_value=0, max_value=1440, value=60, step=5)
            goal_steps = st.number_input("Meta diária", min_value=1000, max_value=50000, value=settings.STEPS_TARGET, step=500)
            submitted = st.form_submit_button("Salvar Passos", type="primary", width="stretch")
            if submitted:
                payload = StepsIn(
                    step_date=step_dt,
                    steps_count=int(steps_val),
                    goal_steps=int(goal_steps),
                    distance_km=float(dist_km),
                    active_minutes=int(active_min),
                    source="manual",
                )
                with SessionLocal() as db:
                    upsert_steps_log(db, payload)
                st.success(f"Passos de {step_dt.isoformat()} salvos.")
                st.rerun()

    with tab_sleep:
        with st.form("quick_sleep_form"):
            c1, c2 = st.columns(2)
            sleep_dt = c1.date_input("Data do despertar", value=date.today(), key="ql_sleep_date")
            duration_h = c2.number_input("Duração total (h)", min_value=0.5, max_value=20.0, value=7.5, step=0.25)
            c3, c4, c5 = st.columns(3)
            deep_m = c3.number_input("Profundo (min)", min_value=0, max_value=600, value=95, step=5)
            rem_m = c4.number_input("REM (min)", min_value=0, max_value=600, value=110, step=5)
            awake_m = c5.number_input("Acordado (min)", min_value=0, max_value=300, value=15, step=5)
            c6, c7, c8 = st.columns(3)
            score = c6.number_input("Score (0-100)", min_value=0, max_value=100, value=82, step=1)
            rhr = c7.number_input("FC Repouso (bpm)", min_value=30, max_value=140, value=54, step=1)
            hrv = c8.number_input("HRV RMSSD (ms)", min_value=5.0, max_value=250.0, value=52.0, step=1.0)
            submitted_sl = st.form_submit_button("Salvar Sono", type="primary", width="stretch")
            if submitted_sl:
                total_min = int(round(duration_h * 60))
                light_m = max(0, total_min - int(deep_m) - int(rem_m))
                bedtime = datetime.combine(sleep_dt - timedelta(days=1), time(23, 0))
                waketime = bedtime + timedelta(minutes=total_min + int(awake_m))
                payload = SleepIn(
                    sleep_date=sleep_dt,
                    bedtime=bedtime,
                    wake_time=waketime,
                    duration_minutes=total_min,
                    deep_sleep_minutes=int(deep_m),
                    light_sleep_minutes=light_m,
                    rem_sleep_minutes=int(rem_m),
                    awake_minutes=int(awake_m),
                    sleep_efficiency=round((total_min / max(1, total_min + int(awake_m))) * 100, 1),
                    sleep_score=int(score),
                    resting_hr=float(rhr),
                    hrv_rmssd=float(hrv),
                    source="manual",
                )
                with SessionLocal() as db:
                    upsert_sleep_log(db, payload)
                st.success(f"Sono de {sleep_dt.isoformat()} salvo.")
                st.rerun()


def _render_app_shell(theme_name: str, sync_label: str) -> str:
    """Render top brand bar + global 3-page navigation bar + global actions."""
    render_brand_header(theme_name, sync_label=sync_label)

    col_nav, col_spacer, col_theme, col_add = st.columns([4.2, 2.1, 1.25, 1.35], vertical_alignment="center")
    with col_nav:
        selected = st.segmented_control(
            "Página",
            options=PAGES,
            default=st.session_state["active_page"],
            label_visibility="collapsed",
            key="nav_active_page",
        )
        if selected and selected != st.session_state["active_page"]:
            st.session_state["active_page"] = selected

    with col_theme:
        next_label = "Modo Claro" if theme_name == "dark" else "Modo Escuro"
        if st.button(next_label, width="stretch", key="shell_theme_btn"):
            st.session_state["theme"] = "light" if theme_name == "dark" else "dark"
            st.rerun()

    with col_add:
        if st.button("+ Registrar", type="primary", width="stretch", key="shell_quick_log_btn"):
            _open_quick_log_drawer()

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
    return str(st.session_state["active_page"])


def _render_correlation_chart_panel(
    unified_df: pd.DataFrame,
    corr_map: dict[tuple[str, str], float | None],
    n_map: dict[tuple[str, str], int],
    theme_name: str,
) -> tuple[str, str]:
    """Render CorrelationChart (max 2 variables, Temporal vs Dispersao, gap-safe)."""
    t = get_theme(theme_name)
    options = VARIABLE_ORDER

    def _fmt_var(code: str) -> str:
        meta = VARIABLES_META[code]
        return f"{code} · {meta['label']}"

    with st.container(border=True):
        c_a, c_swap, c_b, c_mode = st.columns([2.1, 0.65, 2.1, 1.9], vertical_alignment="center")
        with c_a:
            var_a = st.selectbox(
                "Variável A",
                options=options,
                index=options.index(st.session_state["corr_var_a"]),
                format_func=_fmt_var,
                label_visibility="collapsed",
                key="sel_corr_var_a",
            )
        with c_swap:
            if st.button("⇄", help="Inverter eixos A e B", width="stretch", key="btn_swap_corr"):
                st.session_state["corr_var_a"], st.session_state["corr_var_b"] = (
                    st.session_state["corr_var_b"],
                    st.session_state["corr_var_a"],
                )
                st.rerun()
        with c_b:
            var_b = st.selectbox(
                "Variável B",
                options=options,
                index=options.index(st.session_state["corr_var_b"]),
                format_func=_fmt_var,
                label_visibility="collapsed",
                key="sel_corr_var_b",
            )
        with c_mode:
            mode = st.segmented_control(
                "Modo",
                options=["Temporal", "Dispersão"],
                default=st.session_state["corr_mode"],
                label_visibility="collapsed",
                key="ctrl_corr_mode",
            )

        st.session_state["corr_var_a"] = var_a
        st.session_state["corr_var_b"] = var_b
        if mode:
            st.session_state["corr_mode"] = mode

        r_val = corr_map.get((var_a, var_b))
        n_val = n_map.get((var_a, var_b), 0)
        r_badge = f"r = {r_val:+.2f} · n = {n_val}" if r_val is not None else f"r = indisp. · n = {n_val}"
        st.markdown(
            f'<div class="ds-section-head" style="margin-top:0.35rem;">'
            f'<span class="ds-label-tech">{VARIABLES_META[var_a]["label"].upper()} × {VARIABLES_META[var_b]["label"].upper()}</span>'
            f'<span class="ds-section-note tabular-nums">{r_badge}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        col_a = VARIABLES_META[var_a]["col"]
        col_b = VARIABLES_META[var_b]["col"]
        color_a = t[VARIABLES_META[var_a]["color_key"]]
        color_b = t[VARIABLES_META[var_b]["color_key"]]

        has_a = col_a in unified_df.columns and unified_df[col_a].notna().any()
        has_b = col_b in unified_df.columns and unified_df[col_b].notna().any()

        if not has_a or not has_b:
            render_empty_state("Sem dados nesta combinação", "Selecione Passos, Sono ou Clima.")
            return var_a, var_b

        if st.session_state["corr_mode"] == "Dispersão":
            paired = unified_df[["date", col_a, col_b]].dropna()
            if len(paired) < 2:
                render_empty_state("Mínimo de 2 dias pareados", "Amplie a janela temporal.")
                return var_a, var_b

            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=paired[col_a],
                    y=paired[col_b],
                    mode="markers",
                    name="Dias pareados",
                    text=paired["date"].dt.strftime("%d/%m/%Y"),
                    marker={"color": color_a, "size": 9, "opacity": 0.88, "line": {"color": t["bg_surface"], "width": 1}},
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        f"{VARIABLES_META[var_a]['label']}: %{{x:.2f}}<br>"
                        f"{VARIABLES_META[var_b]['label']}: %{{y:.2f}}<extra></extra>"
                    ),
                )
            )
            if len(paired) >= 3 and paired[col_a].std() > 1e-9:
                coeffs = np.polyfit(paired[col_a].astype(float), paired[col_b].astype(float), 1)
                x_line = np.linspace(float(paired[col_a].min()), float(paired[col_a].max()), 30)
                y_line = coeffs[0] * x_line + coeffs[1]
                fig.add_trace(
                    go.Scatter(
                        x=x_line,
                        y=y_line,
                        mode="lines",
                        name="Tendência linear",
                        line={"color": color_b, "width": 2, "dash": "dash"},
                    )
                )
            apply_telemetry_plotly_theme(fig, theme_name, height=310)
            fig.update_layout(
                hovermode="closest",
                xaxis_title=f"{VARIABLES_META[var_a]['label']} ({VARIABLES_META[var_a]['unit']})",
                yaxis_title=f"{VARIABLES_META[var_b]['label']} ({VARIABLES_META[var_b]['unit']})",
            )
            st.plotly_chart(fig, config=PLOTLY_CONFIG)
        else:
            fig = make_subplots(specs=[[{"secondary_y": var_a != var_b}]])
            fig.add_trace(
                go.Scatter(
                    x=unified_df["date"],
                    y=unified_df[col_a],
                    mode="lines+markers",
                    name=f"{VARIABLES_META[var_a]['label']} ({VARIABLES_META[var_a]['unit']})",
                    line={"color": color_a, "width": 2.4},
                    marker={"size": 5, "color": color_a},
                    connectgaps=False,
                ),
                secondary_y=False,
            )
            if var_a != var_b:
                fig.add_trace(
                    go.Scatter(
                        x=unified_df["date"],
                        y=unified_df[col_b],
                        mode="lines+markers",
                        name=f"{VARIABLES_META[var_b]['label']} ({VARIABLES_META[var_b]['unit']})",
                        line={"color": color_b, "width": 2.2, "dash": "dot"},
                        marker={"size": 5, "color": color_b},
                        connectgaps=False,
                    ),
                    secondary_y=True,
                )
            apply_telemetry_plotly_theme(fig, theme_name, height=310)
            fig.update_yaxes(
                title_text=VARIABLES_META[var_a]["unit"],
                secondary_y=False,
                gridcolor=t["border_subtle"],
                tickfont={"color": t["text_muted"], "size": 10},
            )
            if var_a != var_b:
                fig.update_yaxes(
                    title_text=VARIABLES_META[var_b]["unit"],
                    secondary_y=True,
                    showgrid=False,
                    tickfont={"color": t["text_muted"], "size": 10},
                )
            st.plotly_chart(fig, config=PLOTLY_CONFIG)

    return var_a, var_b


def _render_overview_page(
    steps_df: pd.DataFrame,
    sleep_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    steps_sum: dict[str, Any],
    sleep_sum: dict[str, Any],
    weather_sum: dict[str, Any],
    steps_sleep_rel: dict[str, Any],
    env_rel: dict[str, Any],
    theme_name: str,
) -> None:
    """Page 1: Visao Geral — summary strip, 3 Bento cards, correlation chart + 6x6 matrix."""
    latest_date = sleep_sum.get("latest_date") or steps_sum.get("latest_date") or weather_sum.get("latest_date")
    note = f"ÚLTIMO REGISTRO · {latest_date}" if latest_date else "SEM REGISTROS"
    render_page_header("RESUMO DIÁRIO", "Visão Geral", right_note=note)

    c_per, c_tog, _ = st.columns([2.8, 1.8, 3.4], vertical_alignment="center")
    with c_per:
        period_choice = st.segmented_control(
            "Janela",
            options=list(PERIOD_DAYS.keys()),
            default=st.session_state["period_key"],
            label_visibility="collapsed",
            key="ov_period",
        )
        if period_choice and period_choice != st.session_state["period_key"]:
            st.session_state["period_key"] = period_choice
    with c_tog:
        complete_only = st.toggle(
            "Dias completos",
            value=st.session_state["complete_days_only"],
            key="ov_complete_days",
        )
        st.session_state["complete_days_only"] = bool(complete_only)

    period_days = PERIOD_DAYS[st.session_state["period_key"]]
    unified_df = _build_unified_daily_df(steps_df, sleep_df, weather_df, period_days, bool(complete_only))

    strip_items = _build_summary_strip_items(
        steps_sum=steps_sum,
        sleep_sum=sleep_sum,
        weather_sum=weather_sum,
        steps_sleep_rel=steps_sleep_rel,
        env_rel=env_rel,
        theme_name=theme_name,
    )
    render_summary_strip(strip_items, theme_name=theme_name)

    c1, c2, c3 = st.columns(3)

    with c1:
        if steps_sum.get("has_data"):
            last_st = float(steps_sum["last_steps"])
            base_st = steps_sum.get("steps_ewma_28d")
            goal_pct = float(steps_sum.get("goal_pct") or 0.0)
            st_reidx = _reindex_daily_gaps(steps_df, "step_date") if not steps_df.empty else pd.DataFrame()
            spark_st = st_reidx["steps_count"].tail(14).tolist() if not st_reidx.empty else []
            acwr_val = steps_sum.get("steps_acwr")
            score_badge = f"ACWR {acwr_val:.2f}" if acwr_val is not None else f"{goal_pct:.0f}% META"
            ref_marker = (
                max(0.0, min(100.0, (float(base_st) / max(1, settings.STEPS_TARGET)) * 100.0))
                if base_st
                else None
            )
            ref_lbl = (
                f"Média 28d: {int(round(base_st)):,}".replace(",", ".")
                if base_st
                else f"Meta: {settings.STEPS_TARGET:,}".replace(",", ".")
            )
            render_metric_card(
                color_key="steps",
                label="PASSOS",
                value_str=f"{int(round(last_st)):,}".replace(",", "."),
                unit_str="PASSOS",
                bar_pct=max(0.0, min(100.0, goal_pct)),
                scale_left_label=f"Meta diária: {goal_pct:.0f}%",
                reference_label=ref_lbl,
                ref_marker_pct=ref_marker,
                spark_values=spark_st,
                subtitle=f"7d: {int(steps_sum.get('rolling_steps_7d', 0)):,} passos · {steps_sum.get('rolling_km_7d', 0.0):.1f} km".replace(",", "."),
                score_badge=score_badge,
                status_label=_compact_status_tag(steps_sum.get("status_label", ""), "steps"),
                status_kind=_status_kind_from_label(steps_sum.get("status_label", "")),
                theme_name=theme_name,
            )
        else:
            render_empty_state("Sem dados de Passos", "Use + Registrar.")

    with c2:
        if sleep_sum.get("has_data"):
            last_sl = float(sleep_sum["last_duration_hours"])
            base_sl = sleep_sum.get("sleep_ewma_28d")
            last_sleep_score = sleep_sum.get("last_sleep_score")
            sl_reidx = _reindex_daily_gaps(sleep_df, "sleep_date") if not sleep_df.empty else pd.DataFrame()
            spark_sl = sl_reidx["duration_hours"].tail(14).tolist() if not sl_reidx.empty else []
            score_val = sleep_sum.get("readiness_score")
            debt_val = sleep_sum.get("sleep_debt_7d_hours", 0.0)
            if score_val is not None:
                card_val = f"{score_val:.0f}"
                card_unit = "/ 100 PRONTIDÃO"
                card_bar = float(score_val)
                card_badge = f"{last_sl:.2f}h"
                card_ref_marker = None
            else:
                card_val = f"{last_sl:.2f}"
                card_unit = "HORAS"
                card_bar = min(100.0, (last_sl / max(1.0, settings.SLEEP_TARGET_HOURS)) * 100.0)
                card_badge = f"META {settings.SLEEP_TARGET_HOURS:.1f}h"
                card_ref_marker = (
                    min(100.0, (float(base_sl) / max(1.0, settings.SLEEP_TARGET_HOURS)) * 100.0)
                    if base_sl
                    else None
                )
            sleep_status_lbl = sleep_sum.get("status_label", "")
            sleep_status_kind = _status_kind_from_label(sleep_status_lbl)
            if sleep_status_kind == "neutral" and score_val is not None:
                sleep_status_kind = "positive" if score_val >= 75 else ("warning" if score_val >= 50 else "negative")
            scale_left = (
                f"Score sono: {int(last_sleep_score)}/100"
                if last_sleep_score is not None
                else f"Duração: {last_sl:.2f}h"
            )
            ref_lbl = f"Média 28d: {base_sl:.2f}h" if base_sl else f"Alvo: {settings.SLEEP_TARGET_HOURS:.1f}h"
            render_metric_card(
                color_key="sleep",
                label="SONO",
                value_str=card_val,
                unit_str=card_unit,
                bar_pct=card_bar,
                scale_left_label=scale_left,
                reference_label=ref_lbl,
                ref_marker_pct=card_ref_marker,
                spark_values=spark_sl,
                subtitle=f"Dívida 7d: {debt_val:.1f}h",
                score_badge=card_badge,
                status_label=_compact_status_tag(sleep_status_lbl, "sleep"),
                status_kind=sleep_status_kind,
                theme_name=theme_name,
            )
        else:
            render_empty_state("Sem dados de Sono", "Use + Registrar.")

    with c3:
        if weather_sum.get("has_data"):
            stress = weather_sum.get("thermal_stress_score")
            stress_base = weather_sum.get("thermal_stress_ewma_7d")
            w_reidx = _reindex_daily_gaps(weather_df, "weather_date") if not weather_df.empty else pd.DataFrame()
            spark_cl = w_reidx["thermal_stress_score"].tail(14).tolist() if not w_reidx.empty else []
            temp_c = weather_sum.get("temp_mean_c")
            aqi = weather_sum.get("us_aqi_max")
            press = weather_sum.get("surface_pressure_hpa")
            temp_str = f"{temp_c:.1f}°C" if temp_c is not None else "—"
            aqi_str = f"AQI {aqi:.0f}" if aqi is not None else "AQI —"
            press_str = f"{press:.0f} hPa" if press is not None else "—"
            weather_status_lbl = weather_sum.get("status_label", "")
            if stress is not None:
                climate_status_kind = "positive" if float(stress) <= 35 else ("warning" if float(stress) <= 65 else "negative")
            else:
                climate_status_kind = _status_kind_from_label(weather_status_lbl)
            render_metric_card(
                color_key="climate",
                label="CLIMA",
                value_str=f"{stress:.0f}" if stress is not None else "—",
                unit_str="/ 100 AMBIENTE",
                bar_pct=max(0.0, min(100.0, float(stress))) if stress is not None else None,
                scale_left_label=f"Índice ambiental: {stress:.0f}/100" if stress is not None else "Índice ambiental",
                reference_label=f"Média 7d: {stress_base:.0f}/100" if stress_base is not None else "Média 7d",
                ref_marker_pct=max(0.0, min(100.0, float(stress_base))) if stress_base is not None else None,
                spark_values=spark_cl,
                subtitle=f"{weather_sum.get('location_name', 'Local')} · {aqi_str} · {press_str}",
                score_badge=temp_str,
                status_label=_compact_status_tag(weather_status_lbl, "climate"),
                status_kind=climate_status_kind,
                theme_name=theme_name,
            )
        else:
            render_empty_state("Sem dados Climáticos", "Sincronize em Dados & Conexões → Open-Meteo.")

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    corr_map, n_map = compute_pairwise_correlation_matrix(unified_df)
    col_chart, col_matrix = st.columns([2.0, 1.0], vertical_alignment="top")
    with col_chart:
        var_a, var_b = _render_correlation_chart_panel(unified_df, corr_map, n_map, theme_name)
    with col_matrix:
        render_correlation_matrix(corr_map, n_map, active_pair=(var_a, var_b), theme_name=theme_name)


def _render_steps_telemetry(steps_df: pd.DataFrame, period_days: int, theme_name: str) -> None:
    t = get_theme(theme_name)
    if steps_df.empty:
        render_empty_state("Sem registros de passos", "Lance manualmente ou importe em Dados & Conexões.")
        return

    max_dt = pd.to_datetime(steps_df["step_date"]).max()
    win = steps_df[pd.to_datetime(steps_df["step_date"]) >= (max_dt - pd.Timedelta(days=period_days - 1))].copy()
    win_gap = _reindex_daily_gaps(win, "step_date")

    c1, c2 = st.columns(2)
    with c1:
        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                x=win_gap["step_date"],
                y=win_gap["steps_count"],
                name="Passos diários",
                marker_color=t["steps"],
                opacity=0.82,
            )
        )
        fig.add_trace(
            go.Scatter(
                x=win_gap["step_date"],
                y=win_gap["steps_ewma_28d"],
                mode="lines",
                name="Baseline 28d",
                line={"color": t["text_primary"], "width": 2.2},
                connectgaps=False,
            )
        )
        apply_telemetry_plotly_theme(fig, theme_name, height=320, title="PASSOS DIÁRIOS × BASELINE 28D")
        st.plotly_chart(fig, config=PLOTLY_CONFIG)

    with c2:
        fig_acwr = go.Figure()
        fig_acwr.add_trace(
            go.Scatter(
                x=win_gap["step_date"],
                y=win_gap["steps_ewma_7d"],
                mode="lines+markers",
                name="Carga aguda (7d)",
                line={"color": t["steps"], "width": 2.4},
                marker={"size": 4},
                connectgaps=False,
            )
        )
        fig_acwr.add_trace(
            go.Scatter(
                x=win_gap["step_date"],
                y=win_gap["steps_ewma_28d"],
                mode="lines",
                name="Carga crônica (28d)",
                line={"color": t["climate"], "width": 2, "dash": "dot"},
                connectgaps=False,
            )
        )
        apply_telemetry_plotly_theme(fig_acwr, theme_name, height=320, title="CARGA AGUDA (7D) × CRÔNICA (28D)")
        st.plotly_chart(fig_acwr, config=PLOTLY_CONFIG)

    show_cols = ["step_date", "steps_count", "goal_steps", "goal_pct", "distance_km", "active_minutes", "steps_acwr", "source"]
    available = [c for c in show_cols if c in win.columns]
    st.dataframe(win.sort_values("step_date", ascending=False)[available], hide_index=True, width="stretch")


def _render_sleep_telemetry(sleep_df: pd.DataFrame, period_days: int, theme_name: str) -> None:
    t = get_theme(theme_name)
    if sleep_df.empty:
        render_empty_state("Sem registros de sono", "Lance manualmente ou importe em Dados & Conexões.")
        return

    max_dt = pd.to_datetime(sleep_df["sleep_date"]).max()
    win = sleep_df[pd.to_datetime(sleep_df["sleep_date"]) >= (max_dt - pd.Timedelta(days=period_days - 1))].copy()
    win_gap = _reindex_daily_gaps(win, "sleep_date")

    c1, c2 = st.columns(2)
    with c1:
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=win_gap["sleep_date"],
                y=win_gap["duration_hours"],
                mode="lines+markers",
                name="Duração (h)",
                line={"color": t["sleep"], "width": 2.4},
                marker={"size": 5},
                connectgaps=False,
            )
        )
        fig.add_trace(
            go.Scatter(
                x=win_gap["sleep_date"],
                y=win_gap["sleep_ewma_28d"],
                mode="lines",
                name="Baseline 28d (h)",
                line={"color": t["text_secondary"], "width": 2, "dash": "dash"},
                connectgaps=False,
            )
        )
        apply_telemetry_plotly_theme(fig, theme_name, height=320, title="DURAÇÃO DE SONO × BASELINE 28D")
        st.plotly_chart(fig, config=PLOTLY_CONFIG)

    with c2:
        fig_arch = go.Figure()
        for col, name, color in (
            ("deep_sleep_minutes", "Profundo (min)", t["sleep"]),
            ("rem_sleep_minutes", "REM (min)", t["climate"]),
            ("light_sleep_minutes", "Leve (min)", t["border_strong"]),
        ):
            if col in win_gap.columns and win_gap[col].notna().any():
                fig_arch.add_trace(go.Bar(x=win_gap["sleep_date"], y=win_gap[col], name=name, marker_color=color))
        fig_arch.update_layout(barmode="stack")
        apply_telemetry_plotly_theme(fig_arch, theme_name, height=320, title="ARQUITETURA DO SONO (MIN)")
        st.plotly_chart(fig_arch, config=PLOTLY_CONFIG)

    has_hrv = "hrv_rmssd" in win_gap.columns and win_gap["hrv_rmssd"].notna().any()
    has_rhr = "resting_hr" in win_gap.columns and win_gap["resting_hr"].notna().any()
    if has_hrv or has_rhr:
        fig_auto = make_subplots(specs=[[{"secondary_y": has_hrv and has_rhr}]])
        if has_hrv:
            fig_auto.add_trace(
                go.Scatter(
                    x=win_gap["sleep_date"],
                    y=win_gap["hrv_rmssd"],
                    mode="lines+markers",
                    name="HRV RMSSD (ms)",
                    line={"color": t["positive"], "width": 2.2},
                    connectgaps=False,
                ),
                secondary_y=False,
            )
        if has_rhr:
            fig_auto.add_trace(
                go.Scatter(
                    x=win_gap["sleep_date"],
                    y=win_gap["resting_hr"],
                    mode="lines+markers",
                    name="FC Repouso (bpm)",
                    line={"color": t["negative"], "width": 2.0, "dash": "dot"},
                    connectgaps=False,
                ),
                secondary_y=has_hrv,
            )
        apply_telemetry_plotly_theme(fig_auto, theme_name, height=280, title="RECUPERAÇÃO AUTONÔMICA (HRV × FC REPOUSO)")
        st.plotly_chart(fig_auto, config=PLOTLY_CONFIG)

    show_cols = ["sleep_date", "duration_hours", "deep_sleep_minutes", "rem_sleep_minutes", "sleep_score", "resting_hr", "hrv_rmssd", "rolling_debt_7d"]
    available = [c for c in show_cols if c in win.columns]
    st.dataframe(win.sort_values("sleep_date", ascending=False)[available], hide_index=True, width="stretch")


def _render_weather_telemetry(weather_df: pd.DataFrame, period_days: int, theme_name: str) -> None:
    t = get_theme(theme_name)
    if weather_df.empty:
        render_empty_state("Sem dados climáticos", "Sincronize em Dados & Conexões → Open-Meteo.")
        return

    max_dt = pd.to_datetime(weather_df["weather_date"]).max()
    win = weather_df[pd.to_datetime(weather_df["weather_date"]) >= (max_dt - pd.Timedelta(days=period_days - 1))].copy()
    win_gap = _reindex_daily_gaps(win, "weather_date")

    c1, c2 = st.columns(2)
    with c1:
        fig_temp = go.Figure()
        fig_temp.add_trace(
            go.Scatter(
                x=win_gap["weather_date"],
                y=win_gap["temp_mean_c"],
                mode="lines+markers",
                name="Temp média (°C)",
                line={"color": t["climate"], "width": 2.3},
                connectgaps=False,
            )
        )
        fig_temp.add_trace(
            go.Scatter(
                x=win_gap["weather_date"],
                y=win_gap["apparent_temp_mean_c"],
                mode="lines",
                name="Sensação térmica (°C)",
                line={"color": t["steps"], "width": 2.0, "dash": "dash"},
                connectgaps=False,
            )
        )
        apply_telemetry_plotly_theme(fig_temp, theme_name, height=310, title="TEMPERATURA × SENSAÇÃO TÉRMICA")
        st.plotly_chart(fig_temp, config=PLOTLY_CONFIG)

    with c2:
        fig_env = make_subplots(specs=[[{"secondary_y": True}]])
        fig_env.add_trace(
            go.Scatter(
                x=win_gap["weather_date"],
                y=win_gap["thermal_stress_score"],
                mode="lines+markers",
                name="Índice ambiental (0-100)",
                line={"color": t["warning"], "width": 2.2},
                connectgaps=False,
            ),
            secondary_y=False,
        )
        fig_env.add_trace(
            go.Scatter(
                x=win_gap["weather_date"],
                y=win_gap["surface_pressure_hpa"],
                mode="lines",
                name="Pressão (hPa)",
                line={"color": t["text_secondary"], "width": 1.8, "dash": "dot"},
                connectgaps=False,
            ),
            secondary_y=True,
        )
        apply_telemetry_plotly_theme(fig_env, theme_name, height=310, title="ÍNDICE AMBIENTAL × PRESSÃO ATMOSFÉRICA")
        st.plotly_chart(fig_env, config=PLOTLY_CONFIG)

    show_cols = ["weather_date", "location_name", "temp_mean_c", "humidity_mean_pct", "dew_point_mean_c", "us_aqi_max", "surface_pressure_hpa", "thermal_stress_score"]
    available = [c for c in show_cols if c in win.columns]
    st.dataframe(win.sort_values("weather_date", ascending=False)[available], hide_index=True, width="stretch")


def _render_telemetry_page(
    steps_df: pd.DataFrame,
    sleep_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    theme_name: str,
) -> None:
    """Page 2: Telemetria — discipline selector + period window + charts & tables only."""
    render_page_header("SÉRIES TEMPORAIS", "Telemetria")

    c_disc, _, c_per = st.columns([2.6, 2.6, 2.8], vertical_alignment="center")
    with c_disc:
        disc = st.segmented_control(
            "Disciplina",
            options=["PASSOS", "SONO", "CLIMA"],
            default=st.session_state["telemetry_discipline"],
            label_visibility="collapsed",
            key="tel_discipline",
        )
        if disc:
            st.session_state["telemetry_discipline"] = disc
    with c_per:
        t_per = st.segmented_control(
            "Período",
            options=list(PERIOD_DAYS.keys()),
            default=st.session_state["telemetry_period"],
            label_visibility="collapsed",
            key="tel_period",
        )
        if t_per:
            st.session_state["telemetry_period"] = t_per

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)
    period_days = PERIOD_DAYS[st.session_state["telemetry_period"]]
    active_disc = st.session_state["telemetry_discipline"]

    if active_disc == "PASSOS":
        _render_steps_telemetry(steps_df, period_days, theme_name)
    elif active_disc == "SONO":
        _render_sleep_telemetry(sleep_df, period_days, theme_name)
    else:
        _render_weather_telemetry(weather_df, period_days, theme_name)


def _render_data_connections_page() -> None:
    """Page 3: Dados & Conexoes — imports, HC Webhook, Open-Meteo sync, and maintenance."""
    render_page_header("INTEGRAÇÕES & ARQUIVOS", "Dados & Conexões")

    section = st.segmented_control(
        "Seção",
        options=["Samsung Health", "HC Webhook", "Open-Meteo", "Manutenção"],
        default=st.session_state["data_section"],
        label_visibility="collapsed",
        key="dc_section",
    )
    if section:
        st.session_state["data_section"] = section

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
    active = st.session_state["data_section"]

    if active == "Samsung Health":
        col_s, col_sl = st.columns(2)
        with col_s:
            st.markdown('<div class="ds-section-title">PASSOS · CSV / JSON</div>', unsafe_allow_html=True)
            st.download_button(
                "Baixar modelo CSV de Passos",
                data=generate_steps_csv_template(),
                file_name="modelo_passos.csv",
                mime="text/csv",
            )
            steps_file = st.file_uploader("Arquivo de Passos", type=["csv", "json"], key="up_steps")
            if steps_file is not None and st.button("Importar Passos", type="primary", key="btn_imp_steps"):
                raw = steps_file.read()
                records, warnings = (
                    parse_steps_json(raw)
                    if steps_file.name.lower().endswith(".json")
                    else parse_samsung_health_or_generic_steps_csv(raw)
                )
                with SessionLocal() as db:
                    saved = upsert_steps_batch(db, records) if records else 0
                st.success(f"{saved} dias importados.")
                for w in warnings[:5]:
                    st.warning(w)
                if saved:
                    st.rerun()

        with col_sl:
            st.markdown('<div class="ds-section-title">SONO · CSV / JSON</div>', unsafe_allow_html=True)
            st.download_button(
                "Baixar modelo CSV de Sono",
                data=generate_csv_template(),
                file_name="modelo_sono.csv",
                mime="text/csv",
            )
            sleep_file = st.file_uploader("Arquivo de Sono", type=["csv", "json"], key="up_sleep")
            if sleep_file is not None and st.button("Importar Sono", type="primary", key="btn_imp_sleep"):
                raw = sleep_file.read()
                records, warnings = (
                    parse_sleep_json(raw)
                    if sleep_file.name.lower().endswith(".json")
                    else parse_samsung_health_or_generic_csv(raw)
                )
                with SessionLocal() as db:
                    saved = upsert_sleep_batch(db, records) if records else 0
                st.success(f"{saved} noites importadas.")
                for w in warnings[:5]:
                    st.warning(w)
                if saved:
                    st.rerun()

    elif active == "HC Webhook":
        st.markdown('<div class="ds-section-title">ENDPOINT HEALTH CONNECT WEBHOOK</div>', unsafe_allow_html=True)
        api_base = settings.PUBLIC_API_URL or "http://localhost:8000"
        key_preview = f"{settings.WEBHOOK_API_KEY[:4]}••••" if settings.WEBHOOK_API_KEY else "desativada (dev)"
        st.code(f"POST {api_base.rstrip('/')}/api/v1/webhooks/hc-webhook\nHeader: X-API-Key: {key_preview}", language="text")

        with st.expander("Testar payload JSON"):
            sample_payload = {
                "source": "health_connect",
                "steps": [{"date": date.today().isoformat(), "steps": 9200, "distance_km": 6.8, "active_minutes": 68}],
                "sleep": [{"date": date.today().isoformat(), "duration_minutes": 455, "deep_minutes": 92, "rem_minutes": 108, "sleep_score": 84}],
            }
            raw_json = st.text_area("Payload JSON", value=json.dumps(sample_payload, indent=2), height=180)
            if st.button("Enviar Payload", type="primary"):
                try:
                    parsed = json.loads(raw_json)
                    with SessionLocal() as db:
                        res = process_hc_webhook_payload(db, parsed)
                    st.success(res.get("summary", "Processado."))
                    st.rerun()
                except Exception as exc:
                    st.error(f"Erro JSON: {exc}")

        with SessionLocal() as db:
            events = list_webhook_events(db, limit=15)
        if events:
            ev_df = pd.DataFrame(
                [
                    {
                        "Recebido em": ev.received_at,
                        "Origem": ev.source,
                        "Status": ev.status,
                        "Passos": ev.steps_synced,
                        "Sono": ev.sleep_synced,
                        "Resumo": ev.summary,
                    }
                    for ev in events
                ]
            )
            st.dataframe(ev_df, hide_index=True, width="stretch")
        else:
            render_empty_state("Nenhum evento webhook registrado")

    elif active == "Open-Meteo":
        st.markdown('<div class="ds-section-title">SINCRONIZAÇÃO OPEN-METEO</div>', unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns([2, 1.2, 1.2, 1.2], vertical_alignment="bottom")
        loc_name = c1.text_input("Cidade", value=settings.DEFAULT_LOCATION_NAME)
        lat = c2.number_input("Latitude", value=float(settings.DEFAULT_LAT), format="%.4f")
        lon = c3.number_input("Longitude", value=float(settings.DEFAULT_LON), format="%.4f")
        sync_days = c4.number_input("Dias", min_value=7, max_value=90, value=30, step=1)
        if st.button("Sincronizar Clima Agora", type="primary"):
            with SessionLocal() as db:
                saved = sync_weather_from_open_meteo(
                    db,
                    days=int(sync_days),
                    latitude=float(lat),
                    longitude=float(lon),
                    location_name=loc_name.strip() or settings.DEFAULT_LOCATION_NAME,
                )
            st.success(f"{saved} dias sincronizados.")
            st.rerun()

    else:
        c_demo, c_del = st.columns(2)
        with c_demo:
            st.markdown('<div class="ds-section-title">CARGA DEMONSTRATIVA (30D)</div>', unsafe_allow_html=True)
            if st.button("Carregar 30 dias de demonstração", type="primary"):
                with SessionLocal() as db:
                    s_count = upsert_steps_batch(db, generate_sample_steps_data(days=30))
                    sl_count = upsert_sleep_batch(db, generate_sample_sleep_data(days=30))
                st.success(f"{s_count} dias de passos · {sl_count} noites de sono.")
                st.rerun()

        with c_del:
            st.markdown('<div class="ds-section-title">REMOVER REGISTRO POR DATA</div>', unsafe_allow_html=True)
            del_kind = st.radio("Série", options=["Passos", "Sono"], horizontal=True)
            del_date = st.date_input("Data", value=date.today(), key="del_rec_date")
            if st.button("Excluir registro"):
                with SessionLocal() as db:
                    ok = (
                        delete_steps_log_by_date(db, del_date)
                        if del_kind == "Passos"
                        else delete_sleep_log_by_date(db, del_date)
                    )
                if ok:
                    st.success(f"{del_kind} de {del_date.isoformat()} removido.")
                    st.rerun()
                else:
                    st.warning("Nenhum registro encontrado.")


def main() -> None:
    _init_session_state()
    theme_name = st.session_state["theme"]
    inject_design_system_css(theme_name)
    init_db()

    with SessionLocal() as db:
        steps_logs = list_steps_logs(db, limit=365)
        sleep_logs = list_sleep_logs(db, limit=365)
        weather_logs = list_weather_logs(db, limit=365)
        latest_events = list_webhook_events(db, limit=1)

    steps_df = build_steps_analytics_df(steps_logs, settings.STEPS_TARGET)
    sleep_df = build_sleep_analytics_df(sleep_logs, settings.SLEEP_TARGET_HOURS)
    weather_df = build_weather_analytics_df(weather_logs)

    steps_sum = compute_steps_summary(steps_df, settings.STEPS_TARGET)
    sleep_sum = compute_readiness_summary(sleep_df, settings.SLEEP_TARGET_HOURS)
    weather_sum = compute_weather_summary(weather_df)

    steps_sleep_rel = build_steps_sleep_relation(
        steps_logs, sleep_logs, settings.STEPS_TARGET, settings.SLEEP_TARGET_HOURS
    )
    env_rel = build_environment_health_relation(weather_logs, steps_logs, sleep_logs)

    if latest_events:
        sync_label = f"WEBHOOK · {latest_events[0].received_at.strftime('%d/%m %H:%M')}"
    else:
        sync_label = "SYNC // PASSOS · SONO · CLIMA"

    active_page = _render_app_shell(theme_name, sync_label)

    if active_page == "Visão Geral":
        _render_overview_page(
            steps_df=steps_df,
            sleep_df=sleep_df,
            weather_df=weather_df,
            steps_sum=steps_sum,
            sleep_sum=sleep_sum,
            weather_sum=weather_sum,
            steps_sleep_rel=steps_sleep_rel,
            env_rel=env_rel,
            theme_name=theme_name,
        )
    elif active_page == "Telemetria":
        _render_telemetry_page(
            steps_df=steps_df,
            sleep_df=sleep_df,
            weather_df=weather_df,
            theme_name=theme_name,
        )
    else:
        _render_data_connections_page()


if __name__ == "__main__":
    main()
