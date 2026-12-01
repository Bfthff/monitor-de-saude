"""Dashboard minimalista Dark Mode para Passos Diários, Sono e Clima/Qualidade do Ar."""

from datetime import date, datetime, time, timedelta
import json
import socket
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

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
    PALETTE,
    PLOTLY_CONFIG,
    STATUS_DOT_COLORS,
    apply_plotly_theme,
    inject_custom_css,
    render_insight_list,
    render_kpi_card,
    render_page_header,
)

st.set_page_config(
    page_title="Monitor Fit",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()
init_db()


def get_local_lan_ip() -> str:
    """Detecta o IP local da máquina na rede Wi-Fi/LAN."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def _fmt(val: float | None, suffix: str = "", decimals: int = 1) -> str:
    if val is None or pd.isna(val):
        return "—"
    return f"{float(val):.{decimals}f}{suffix}"


def _fmt_int(val: float | int | None) -> str:
    if val is None or pd.isna(val):
        return "—"
    return f"{int(round(float(val))):,}".replace(",", ".")


def _slice_recent(df: pd.DataFrame, date_col: str, days: int) -> pd.DataFrame:
    """Recorta os últimos N dias para exibição mantendo EWMA/baselines calculados no histórico."""
    if df.empty or date_col not in df.columns:
        return df
    dates = pd.to_datetime(df[date_col])
    cutoff = dates.max() - pd.Timedelta(days=days - 1)
    return df[dates >= cutoff].copy()


def load_all_analytics(
    target_steps: int,
    target_hours: float,
    limit: int = 180,
) -> tuple[pd.DataFrame, dict, pd.DataFrame, dict, dict, pd.DataFrame, dict, dict]:
    """Carrega registros do banco e calcula analytics de passos, sono, clima e cruzamentos."""
    with SessionLocal() as db:
        steps_logs = list_steps_logs(db, limit=limit)
        sleep_logs = list_sleep_logs(db, limit=limit)
        weather_logs = list_weather_logs(db, limit=limit)

    steps_df = build_steps_analytics_df(steps_logs, target_steps=target_steps)
    steps_summary = compute_steps_summary(steps_df, target_steps=target_steps)

    sleep_df = build_sleep_analytics_df(sleep_logs, target_hours=target_hours)
    readiness = compute_readiness_summary(sleep_df, target_hours=target_hours)

    relation = build_steps_sleep_relation(
        steps_logs,
        sleep_logs,
        target_steps=target_steps,
        target_sleep_hours=target_hours,
    )

    weather_df = build_weather_analytics_df(weather_logs)
    weather_summary = compute_weather_summary(weather_df)
    env_relation = build_environment_health_relation(weather_logs, steps_logs, sleep_logs)
    return (
        steps_df,
        steps_summary,
        sleep_df,
        readiness,
        relation,
        weather_df,
        weather_summary,
        env_relation,
    )


def save_sample_datasets(days: int = 30, include_sleep: bool = True) -> tuple[int, int]:
    """Popula o banco com 30 dias de exemplo (passos e opcionalmente sono)."""
    sample_steps = generate_sample_steps_data(days=days)
    with SessionLocal() as db:
        saved_steps = upsert_steps_batch(db, sample_steps)
        saved_sleep_count = 0
        if include_sleep:
            sample_sleep = generate_sample_sleep_data(days=days)
            saved_sleep = upsert_sleep_batch(db, sample_sleep)
            saved_sleep_count = len(saved_sleep)
    return len(saved_steps), saved_sleep_count


# --- Gráficos Minimalistas (Plotly Dark Mode) ---


def plot_steps_trend(df: pd.DataFrame, target_steps: int, compact: bool = False) -> go.Figure:
    """Barras de passos diários com EWMA 7d/28d e linha de meta sutil."""
    fig = go.Figure()
    dates = pd.to_datetime(df["step_date"])
    colors = [
        "rgba(52, 211, 153, 0.78)" if s >= target_steps else "rgba(56, 189, 248, 0.60)"
        for s in df["steps_count"]
    ]

    fig.add_trace(
        go.Bar(
            x=dates,
            y=df["steps_count"],
            name="Passos",
            marker_color=colors,
            marker_line_width=0,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["steps_ewma_7d"],
            name="EWMA 7d",
            mode="lines",
            line=dict(color=PALETTE["sky"], width=2.5, shape="spline"),
        )
    )
    if not compact:
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=df["steps_ewma_28d"],
                name="EWMA 28d",
                mode="lines",
                line=dict(color=PALETTE["text_muted"], width=1.8, dash="dot"),
            )
        )

    fig.add_hline(
        y=target_steps,
        line_dash="dash",
        line_color="rgba(148, 163, 184, 0.35)",
        line_width=1,
    )
    apply_plotly_theme(
        fig,
        height=310 if compact else 360,
        title="Volume de Passos & Tendência" if compact else "Passos Diários vs. Carga Aguda/Crônica",
    )
    fig.update_yaxes(title_text="Passos", rangemode="tozero")
    return fig


def plot_steps_acwr(df: pd.DataFrame) -> go.Figure:
    """Curva ACWR de Passos com zona de equilíbrio (0.80 a 1.30)."""
    fig = go.Figure()
    dates = pd.to_datetime(df["step_date"])

    fig.add_hrect(
        y0=0.80,
        y1=1.30,
        fillcolor="rgba(52, 211, 153, 0.08)",
        line_width=0,
        annotation_text="Zona segura (0.80–1.30)",
        annotation_position="top left",
        annotation_font=dict(color=PALETTE["text_subtle"], size=11),
    )
    fig.add_hline(y=1.0, line_dash="dot", line_color="rgba(148, 163, 184, 0.28)", line_width=1)
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["steps_acwr"],
            name="ACWR Passos",
            mode="lines+markers",
            line=dict(color=PALETTE["indigo"], width=2.5, shape="spline"),
            marker=dict(size=5, color=PALETTE["indigo"]),
        )
    )
    apply_plotly_theme(fig, height=280, title="Razão Carga Aguda:Crônica (ACWR)")
    fig.update_yaxes(title_text="ACWR", rangemode="tozero")
    return fig


def plot_sleep_duration(df: pd.DataFrame, target_hours: float, compact: bool = False) -> go.Figure:
    """Duração de sono diária, EWMA 7d/28d e dívida acumulada 7d."""
    fig = make_subplots(specs=[[{"secondary_y": not compact}]])
    dates = pd.to_datetime(df["sleep_date"])
    colors = [
        "rgba(129, 140, 248, 0.78)" if h >= target_hours else "rgba(167, 139, 250, 0.45)"
        for h in df["duration_hours"]
    ]

    fig.add_trace(
        go.Bar(
            x=dates,
            y=df["duration_hours"],
            name="Sono (h)",
            marker_color=colors,
            marker_line_width=0,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["sleep_ewma_7d"],
            name="EWMA 7d",
            mode="lines",
            line=dict(color=PALETTE["teal"], width=2.5, shape="spline"),
        ),
        secondary_y=False,
    )
    if not compact:
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=df["sleep_ewma_28d"],
                name="EWMA 28d",
                mode="lines",
                line=dict(color=PALETTE["text_muted"], width=1.8, dash="dot"),
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=df["rolling_debt_7d"],
                name="Dívida 7d (h)",
                mode="lines",
                line=dict(color=PALETTE["coral"], width=1.8, dash="dash"),
                fill="tozeroy",
                fillcolor="rgba(251, 113, 133, 0.08)",
            ),
            secondary_y=True,
        )

    fig.add_hline(
        y=target_hours,
        line_dash="dash",
        line_color="rgba(148, 163, 184, 0.35)",
        line_width=1,
        secondary_y=False,
    )
    apply_plotly_theme(
        fig,
        height=310 if compact else 360,
        title="Duração do Sono & Tendência" if compact else "Duração do Sono, EWMA 7d/28d e Dívida 7d",
    )
    fig.update_yaxes(title_text="Horas", secondary_y=False, rangemode="tozero")
    if not compact:
        fig.update_yaxes(title_text="Dívida 7d (h)", secondary_y=True, rangemode="tozero")
    return fig


def plot_sleep_architecture(df: pd.DataFrame) -> go.Figure | None:
    """Estágios empilhados do sono (Profundo, REM, Leve, Acordado)."""
    stage_cols = [
        "deep_sleep_minutes",
        "rem_sleep_minutes",
        "light_sleep_minutes",
        "awake_minutes",
    ]
    stage_df = df.dropna(subset=stage_cols, how="all").copy()
    if stage_df.empty:
        return None

    dates = pd.to_datetime(stage_df["sleep_date"])
    fig = go.Figure()
    series_cfg = [
        ("deep_sleep_minutes", "Profundo", "#3B82F6"),
        ("rem_sleep_minutes", "REM", "#A78BFA"),
        ("light_sleep_minutes", "Leve", "rgba(56, 189, 248, 0.48)"),
        ("awake_minutes", "Acordado", "rgba(245, 158, 11, 0.65)"),
    ]
    for col, label, color in series_cfg:
        fig.add_trace(
            go.Bar(
                x=dates,
                y=stage_df[col].fillna(0.0),
                name=label,
                marker_color=color,
                marker_line_width=0,
            )
        )

    apply_plotly_theme(fig, height=330, title="Arquitetura do Sono (minutos)")
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title_text="Minutos")
    return fig


def plot_autonomic_telemetry(df: pd.DataFrame) -> go.Figure | None:
    """HRV e FC de repouso com faixa da baseline de 28 dias."""
    has_hrv = df["hrv_rmssd"].notna().any()
    has_rhr = df["resting_hr"].notna().any()
    if not has_hrv and not has_rhr:
        return None

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.14,
        subplot_titles=("HRV Noturna — RMSSD (ms)", "Frequência Cardíaca de Repouso (bpm)"),
    )

    if has_hrv:
        hrv_df = df.dropna(subset=["hrv_rmssd"]).copy()
        dates_hrv = pd.to_datetime(hrv_df["sleep_date"])
        upper_hrv = hrv_df["hrv_mean_28d"] + hrv_df["hrv_std_28d"]
        lower_hrv = (hrv_df["hrv_mean_28d"] - hrv_df["hrv_std_28d"]).clip(lower=0)

        fig.add_trace(
            go.Scatter(x=dates_hrv, y=upper_hrv, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=dates_hrv,
                y=lower_hrv,
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor="rgba(45, 212, 191, 0.12)",
                name="Baseline HRV 28d",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=dates_hrv,
                y=hrv_df["hrv_rmssd"],
                mode="lines+markers",
                name="HRV (ms)",
                line=dict(color=PALETTE["teal"], width=2.2, shape="spline"),
                marker=dict(size=5),
            ),
            row=1,
            col=1,
        )

    if has_rhr:
        rhr_df = df.dropna(subset=["resting_hr"]).copy()
        dates_rhr = pd.to_datetime(rhr_df["sleep_date"])
        upper_rhr = rhr_df["rhr_mean_28d"] + rhr_df["rhr_std_28d"]
        lower_rhr = (rhr_df["rhr_mean_28d"] - rhr_df["rhr_std_28d"]).clip(lower=25)

        fig.add_trace(
            go.Scatter(x=dates_rhr, y=upper_rhr, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
            row=2,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=dates_rhr,
                y=lower_rhr,
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor="rgba(251, 113, 133, 0.11)",
                name="Baseline FC Repouso 28d",
            ),
            row=2,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=dates_rhr,
                y=rhr_df["resting_hr"],
                mode="lines+markers",
                name="FC Repouso (bpm)",
                line=dict(color=PALETTE["coral"], width=2.2, shape="spline"),
                marker=dict(size=5),
            ),
            row=2,
            col=1,
        )

    apply_plotly_theme(fig, height=470, title="Marcadores Autonômicos Noturnos")
    fig.update_yaxes(title_text="ms", row=1, col=1)
    fig.update_yaxes(title_text="bpm", row=2, col=1)
    return fig


def plot_steps_vs_sleep_timeline(rel_df: pd.DataFrame) -> go.Figure:
    """Série combinada: Passos no dia vs. Sono da noite seguinte."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    dates = pd.to_datetime(rel_df["date"])

    fig.add_trace(
        go.Bar(
            x=dates,
            y=rel_df["steps_count"],
            name="Passos no Dia",
            marker_color="rgba(56, 189, 248, 0.50)",
            marker_line_width=0,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=rel_df["next_sleep_hours"],
            name="Sono Noite Seguinte (h)",
            mode="lines+markers",
            line=dict(color=PALETTE["violet"], width=2.5, shape="spline"),
            connectgaps=False,
        ),
        secondary_y=True,
    )
    if rel_df["next_deep_minutes"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=(rel_df["next_deep_minutes"] / 60.0).round(2),
                name="Sono Profundo Seguinte (h)",
                mode="lines",
                line=dict(color=PALETTE["teal"], width=1.8, dash="dot"),
                connectgaps=False,
            ),
            secondary_y=True,
        )

    apply_plotly_theme(fig, height=360, title="Passos do Dia × Recuperação na Noite Seguinte")
    fig.update_yaxes(title_text="Passos", secondary_y=False, rangemode="tozero")
    fig.update_yaxes(title_text="Horas", secondary_y=True, rangemode="tozero")
    return fig


def plot_steps_sleep_scatter(rel_df: pd.DataFrame, y_metric: str) -> go.Figure | None:
    """Dispersão entre Passos do dia e métrica de sono da noite seguinte."""
    labels = {
        "next_sleep_hours": "Horas de Sono (Noite Seguinte)",
        "next_deep_minutes": "Sono Profundo (min — Noite Seguinte)",
        "next_hrv": "HRV RMSSD (ms — Noite Seguinte)",
    }
    valid = rel_df.dropna(subset=["steps_count", y_metric]).copy()
    if valid.empty:
        return None

    fig = go.Figure(
        data=go.Scatter(
            x=valid["steps_count"],
            y=valid[y_metric],
            mode="markers",
            text=valid["date"].astype(str),
            marker=dict(
                size=10,
                color=valid["next_sleep_score"].fillna(75.0),
                colorscale="Teal",
                showscale=True,
                colorbar=dict(title="Score"),
                line=dict(width=1, color="rgba(255,255,255,0.2)"),
            ),
        )
    )
    apply_plotly_theme(fig, height=330, title=f"Dispersão: Passos × {labels[y_metric]}")
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(title_text="Passos no Dia")
    fig.update_yaxes(title_text=labels[y_metric])
    return fig


def plot_weather_thermal(df: pd.DataFrame, compact: bool = False) -> go.Figure:
    """Temperatura, Ponto de Orvalho e Estresse Ambiental."""
    fig = make_subplots(specs=[[{"secondary_y": not compact}]])
    dates = pd.to_datetime(df["weather_date"])

    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["temp_mean_c"],
            name="Temp. Média (°C)",
            mode="lines+markers",
            line=dict(color=PALETTE["amber"], width=2.2, shape="spline"),
            marker=dict(size=4),
        ),
        secondary_y=False,
    )
    if not compact:
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=df["apparent_temp_mean_c"],
                name="Sensação Térmica (°C)",
                mode="lines",
                line=dict(color=PALETTE["coral"], width=1.8, dash="dot"),
            ),
            secondary_y=False,
        )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["dew_point_mean_c"],
            name="Ponto de Orvalho (°C)",
            mode="lines",
            line=dict(color=PALETTE["sky"], width=2.2, shape="spline"),
        ),
        secondary_y=False,
    )
    if not compact:
        fig.add_trace(
            go.Bar(
                x=dates,
                y=df["thermal_stress_score"],
                name="Estresse Ambiental (0–100)",
                marker_color="rgba(251, 113, 133, 0.22)",
                marker_line_width=0,
            ),
            secondary_y=True,
        )

    fig.add_hline(
        y=20.0,
        line_dash="dash",
        line_color="rgba(56, 189, 248, 0.35)",
        line_width=1,
        secondary_y=False,
    )
    apply_plotly_theme(
        fig,
        height=310 if compact else 370,
        title="Temperatura & Ponto de Orvalho" if compact else "Carga Térmica & Estresse Ambiental",
    )
    fig.update_yaxes(title_text="°C", secondary_y=False)
    if not compact:
        fig.update_yaxes(title_text="Estresse (0–100)", secondary_y=True, range=[0, 100])
    return fig


def plot_weather_barometric_aqi(df: pd.DataFrame) -> go.Figure:
    """Pressão barométrica, UV máximo e Qualidade do Ar."""
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.12,
        subplot_titles=("Pressão Barométrica (hPa)", "Índice UV Máximo", "Qualidade do Ar (US AQI & PM2.5)"),
    )
    dates = pd.to_datetime(df["weather_date"])

    fig.add_trace(
        go.Scatter(
            x=dates,
            y=df["surface_pressure_hpa"],
            name="Pressão (hPa)",
            mode="lines+markers",
            line=dict(color=PALETTE["indigo"], width=2.2, shape="spline"),
            marker=dict(size=4),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=dates,
            y=df["uv_index_max"],
            name="UV Máximo",
            marker_color="rgba(245, 158, 11, 0.72)",
            marker_line_width=0,
        ),
        row=2,
        col=1,
    )
    if df["us_aqi_max"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=df["us_aqi_max"],
                name="US AQI Máx",
                mode="lines+markers",
                line=dict(color=PALETTE["emerald"], width=2.2, shape="spline"),
                marker=dict(size=4),
            ),
            row=3,
            col=1,
        )
    if df["pm2_5_mean"].notna().any():
        fig.add_trace(
            go.Bar(
                x=dates,
                y=df["pm2_5_mean"],
                name="PM2.5 (µg/m³)",
                marker_color="rgba(148, 163, 184, 0.35)",
                marker_line_width=0,
            ),
            row=3,
            col=1,
        )

    apply_plotly_theme(fig, height=520, title="Atmosfera, Radiação Solar e Qualidade do Ar")
    fig.update_yaxes(title_text="hPa", row=1, col=1)
    fig.update_yaxes(title_text="UV", row=2, col=1, rangemode="tozero")
    fig.update_yaxes(title_text="AQI / µg/m³", row=3, col=1, rangemode="tozero")
    return fig


def plot_env_health_scatter(
    env_df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    x_label: str,
    y_label: str,
) -> go.Figure | None:
    """Dispersão entre variável climática e passos/sono."""
    valid = env_df.dropna(subset=[x_col, y_col]).copy()
    if valid.empty:
        return None
    fig = go.Figure(
        data=go.Scatter(
            x=valid[x_col],
            y=valid[y_col],
            mode="markers",
            text=valid["date"].astype(str),
            marker=dict(size=9, color=PALETTE["sky"], opacity=0.85),
        )
    )
    apply_plotly_theme(fig, height=320, title=title)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(title_text=x_label)
    fig.update_yaxes(title_text=y_label)
    return fig


# --- Sidebar Enxuta ---
with st.sidebar:
    st.markdown(
        f"""
        <div style="margin-bottom: 1.1rem;">
            <div style="font-size: 1.15rem; font-weight: 700; color: #F8FAFC; letter-spacing: -0.02em;">
                Monitor Fit
            </div>
            <div style="font-size: 0.78rem; color: #64748B; margin-top: 0.15rem;">
                {settings.DEFAULT_LOCATION_NAME} • {"SQLite Local" if settings.DATABASE_URL.startswith("sqlite") else "Supabase Postgres"}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    period_days = st.selectbox(
        "Período dos gráficos",
        options=[7, 14, 30, 90],
        index=2,
        format_func=lambda d: f"Últimos {d} dias",
    )

    with st.expander("Metas diárias", expanded=False):
        target_steps = st.slider(
            "Passos / dia",
            min_value=4000,
            max_value=25000,
            value=int(settings.STEPS_TARGET),
            step=500,
        )
        target_hours = st.slider(
            "Sono (horas)",
            min_value=6.0,
            max_value=10.0,
            value=float(settings.SLEEP_TARGET_HOURS),
            step=0.5,
        )

    (
        steps_df,
        steps_summary,
        sleep_df,
        readiness,
        relation,
        weather_df,
        weather_summary,
        env_relation,
    ) = load_all_analytics(
        target_steps=target_steps,
        target_hours=target_hours,
    )

    st.divider()
    c_sb1, c_sb2, c_sb3 = st.columns(3)
    c_sb1.metric("Passos", len(steps_df))
    c_sb2.metric("Sono", len(sleep_df))
    c_sb3.metric("Clima", len(weather_df))
    st.caption("Release v1.1.4")


# Recorte visual mantendo cálculos de baseline no histórico completo
steps_view = _slice_recent(steps_df, "step_date", period_days)
sleep_view = _slice_recent(sleep_df, "sleep_date", period_days)
weather_view = _slice_recent(weather_df, "weather_date", period_days)
today_local = datetime.now(ZoneInfo(settings.TIMEZONE)).date()

render_page_header(
    "Monitor de Saúde & Desempenho",
    f"{settings.DEFAULT_LOCATION_NAME} — Atividade, recuperação noturna e condições ambientais",
    badge="v1.1.4",
)

tab_overview, tab_activity, tab_weather, tab_data = st.tabs(
    ["Visão Geral", "Atividade & Sono", "Clima & Ambiente", "Dados & Conexões"]
)

# --- Aba 1: Visão Geral ---
with tab_overview:
    h1, h2, h3 = st.columns(3)

    with h1:
        if steps_summary["has_data"]:
            render_kpi_card(
                label=f"Passos • {steps_summary['latest_date']}",
                value=_fmt_int(steps_summary["last_steps"]),
                subtext=f"{steps_summary['goal_pct']:.0f}% da meta • {_fmt(steps_summary['last_distance_km'], ' km')} • ACWR {_fmt(steps_summary['steps_acwr'], decimals=2)}",
                status_color=steps_summary["status_color"],
                status_text=steps_summary["status_label"],
            )
        else:
            render_kpi_card(
                label="Passos Diários",
                value="—",
                subtext=f"Meta: {_fmt_int(target_steps)} passos/dia",
                status_color="gray",
                status_text="Aguardando dados do celular",
            )

    with h2:
        if readiness["has_data"]:
            render_kpi_card(
                label=f"Prontidão • {readiness['latest_date']}",
                value=f"{readiness['readiness_score']:.0f}/100",
                subtext=f"{readiness['last_duration_hours']:.1f}h dormidas • Dívida 7d: {readiness['sleep_debt_7d_hours']:.1f}h",
                status_color=readiness["status_color"],
                status_text=readiness["status_label"],
            )
        else:
            render_kpi_card(
                label="Sono & Prontidão",
                value="—",
                subtext=f"Meta: {target_hours:.1f}h/noite",
                status_color="gray",
                status_text="Pronto para dados reais de sono",
            )

    with h3:
        if weather_summary["has_data"]:
            render_kpi_card(
                label=f"Ambiente • {weather_summary['location_name']}",
                value=f"{weather_summary['thermal_stress_score']:.0f}/100",
                subtext=f"{_fmt(weather_summary['temp_mean_c'], '°C')} • Orvalho {_fmt(weather_summary['dew_point_mean_c'], '°C')} • AQI {_fmt(weather_summary['us_aqi_max'], '', 0)}",
                status_color=weather_summary["status_color"],
                status_text=weather_summary["status_label"],
            )
        else:
            render_kpi_card(
                label=f"Ambiente • {settings.DEFAULT_LOCATION_NAME}",
                value="—",
                subtext="Open-Meteo (Clima & Qualidade do Ar)",
                status_color="gray",
                status_text="Aguardando sincronização",
            )

    if steps_df.empty and sleep_df.empty and weather_df.empty:
        st.markdown(
            """
            <div class="mf-card">
                <div class="mf-section-title">Comece sincronizando seus primeiros dados</div>
                <div class="mf-card-sub">
                    Puxe o clima real da sua região agora, conecte o HC Webhook na aba Dados & Conexões
                    ou carregue 30 dias simulados para explorar os gráficos.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2, _ = st.columns([1.2, 1.4, 2])
        if b1.button("Sincronizar clima agora", type="primary"):
            with SessionLocal() as db:
                sync_weather_from_open_meteo(db, days=14)
            st.rerun()
        if b2.button("Carregar 30 dias de demonstração"):
            save_sample_datasets(days=30, include_sleep=True)
            st.rerun()
    else:
        c_left, c_right = st.columns(2)
        with c_left:
            if not steps_view.empty:
                st.plotly_chart(plot_steps_trend(steps_view, target_steps, compact=True), config=PLOTLY_CONFIG)
            else:
                st.caption("Nenhum registro de passos no período selecionado.")

        with c_right:
            if not sleep_view.empty:
                st.plotly_chart(plot_sleep_duration(sleep_view, target_hours, compact=True), config=PLOTLY_CONFIG)
            elif not weather_view.empty:
                st.plotly_chart(plot_weather_thermal(weather_view, compact=True), config=PLOTLY_CONFIG)
            else:
                st.caption("Sincronize o clima ou registre noites de sono para exibir o gráfico de recuperação.")

        combined_insights: list[str] = []
        if steps_summary["has_data"]:
            combined_insights.extend(steps_summary["insights"][:2])
        if readiness["has_data"]:
            combined_insights.extend(readiness["insights"][:2])
        if weather_summary["has_data"]:
            combined_insights.extend(weather_summary["insights"][:2])

        render_insight_list("Resumo do Dia", combined_insights, accent_color=PALETTE["sky"])

        if weather_df.empty:
            if st.button("Sincronizar clima de " + settings.DEFAULT_LOCATION_NAME):
                with SessionLocal() as db:
                    sync_weather_from_open_meteo(db, days=14)
                st.rerun()

# --- Aba 2: Atividade & Sono ---
with tab_activity:
    sub_steps, sub_sleep, sub_corr = st.tabs(["Passos & Carga (ACWR)", "Sono & Recuperação", "Correlações"])

    with sub_steps:
        if steps_df.empty:
            st.caption("Sem registros de passos ainda. Conecte o HC Webhook ou lance um registro na aba Dados & Conexões.")
        else:
            sc1, sc2, sc3, sc4 = st.columns(4)
            with sc1:
                render_kpi_card("Último dia", _fmt_int(steps_summary["last_steps"]), f"{steps_summary['goal_pct']:.1f}% da meta")
            with sc2:
                render_kpi_card("Média aguda (7d)", _fmt_int(steps_summary["steps_ewma_7d"]), "EWMA 7 dias")
            with sc3:
                render_kpi_card("Média crônica (28d)", _fmt_int(steps_summary["steps_ewma_28d"]), "EWMA 28 dias")
            with sc4:
                render_kpi_card(
                    "Acumulado 7d",
                    _fmt_int(steps_summary["rolling_steps_7d"]),
                    f"{steps_summary['rolling_km_7d']:.1f} km percorridos",
                )

            st.plotly_chart(plot_steps_trend(steps_view, target_steps), config=PLOTLY_CONFIG)
            st.plotly_chart(plot_steps_acwr(steps_view), config=PLOTLY_CONFIG)

            st.markdown('<div class="mf-section-title">Histórico recente de passos</div>', unsafe_allow_html=True)
            steps_table = steps_view.sort_values("step_date", ascending=False)[
                ["step_date", "steps_count", "goal_pct", "distance_km", "calories_kcal", "steps_acwr", "source"]
            ]
            st.dataframe(steps_table, hide_index=True)

    with sub_sleep:
        if sleep_df.empty:
            st.caption(
                "Nenhum registro de sono salvo ainda. Assim que o Samsung Health enviar sessões de sono via HC Webhook "
                "ou CSV, os gráficos de duração, estágios e FC de repouso aparecerão aqui."
            )
        else:
            sl1, sl2, sl3, sl4 = st.columns(4)
            with sl1:
                render_kpi_card(
                    "Readiness Score",
                    f"{readiness['readiness_score']:.0f}/100",
                    readiness["latest_date"],
                    status_color=readiness["status_color"],
                    status_text=readiness["status_label"],
                )
            with sl2:
                render_kpi_card("Última noite", f"{readiness['last_duration_hours']:.2f} h", f"Score {readiness['last_sleep_score']:.0f}/100")
            with sl3:
                render_kpi_card("Dívida 7d", f"{readiness['sleep_debt_7d_hours']:.2f} h", f"Consistência {readiness['sleep_consistency_ratio']:.2f}")
            with sl4:
                render_kpi_card("Autonômico", readiness["hrv_status"], readiness["rhr_status"])

            st.plotly_chart(plot_sleep_duration(sleep_view, target_hours), config=PLOTLY_CONFIG)

            arch_fig = plot_sleep_architecture(sleep_view)
            if arch_fig is not None:
                st.plotly_chart(arch_fig, config=PLOTLY_CONFIG)

            auto_fig = plot_autonomic_telemetry(sleep_view)
            if auto_fig is not None:
                st.plotly_chart(auto_fig, config=PLOTLY_CONFIG)

            st.markdown('<div class="mf-section-title">Histórico recente de sono</div>', unsafe_allow_html=True)
            sleep_table = sleep_view.sort_values("sleep_date", ascending=False)[
                [
                    "sleep_date",
                    "duration_hours",
                    "sleep_score",
                    "sleep_efficiency",
                    "deep_sleep_minutes",
                    "rem_sleep_minutes",
                    "resting_hr",
                    "hrv_rmssd",
                    "source",
                ]
            ]
            st.dataframe(sleep_table, hide_index=True)

    with sub_corr:
        cr1, cr2, cr3, cr4 = st.columns(4)
        with cr1:
            val = relation["corr_sleep_to_steps"]
            render_kpi_card("Sono Manhã → Passos", f"r = {val:+.2f}" if val is not None else "—", f"{relation['paired_morning_days']} dias pareados")
        with cr2:
            val = relation["corr_steps_to_next_deep"]
            render_kpi_card("Passos → Sono Profundo", f"r = {val:+.2f}" if val is not None else "—", f"{relation['paired_next_days']} noites seguintes")
        with cr3:
            val = relation["corr_steps_to_next_hrv"]
            render_kpi_card("Passos → HRV Seguinte", f"r = {val:+.2f}" if val is not None else "—", "Correlação de Pearson")
        with cr4:
            val = relation["corr_steps_to_next_rhr"]
            render_kpi_card("Passos → FC Repouso", f"r = {val:+.2f}" if val is not None else "—", "Correlação de Pearson")

        render_insight_list("Leitura Estatística (Passos × Sono)", relation["insights"], accent_color=PALETTE["violet"])

        if relation["has_steps"] and relation["has_sleep"]:
            rel_view = _slice_recent(relation["df"], "date", period_days)
            st.plotly_chart(plot_steps_vs_sleep_timeline(rel_view), config=PLOTLY_CONFIG)

            y_choice = st.selectbox(
                "Métrica da noite seguinte",
                options=["next_sleep_hours", "next_deep_minutes", "next_hrv"],
                format_func=lambda k: {
                    "next_sleep_hours": "Horas de Sono (Noite Seguinte)",
                    "next_deep_minutes": "Sono Profundo (min — Noite Seguinte)",
                    "next_hrv": "HRV RMSSD (ms — Noite Seguinte)",
                }[k],
            )
            scatter_fig = plot_steps_sleep_scatter(rel_view, y_choice)
            if scatter_fig is not None:
                st.plotly_chart(scatter_fig, config=PLOTLY_CONFIG)

# --- Aba 3: Clima & Ambiente ---
with tab_weather:
    with st.expander("Configurar localização e período de sincronização", expanded=False):
        wc1, wc2, wc3, wc4 = st.columns(4)
        sync_days = wc1.slider("Dias", min_value=7, max_value=60, value=14, step=1)
        loc_name_in = wc2.text_input("Localização", value=settings.DEFAULT_LOCATION_NAME)
        lat_in = wc3.number_input("Latitude", value=float(settings.DEFAULT_LAT), format="%.4f")
        lon_in = wc4.number_input("Longitude", value=float(settings.DEFAULT_LON), format="%.4f")

    if st.button("Sincronizar clima agora (Open-Meteo)", type="primary"):
        try:
            with SessionLocal() as db:
                synced_records = sync_weather_from_open_meteo(
                    db,
                    days=int(sync_days),
                    latitude=float(lat_in),
                    longitude=float(lon_in),
                    location_name=loc_name_in.strip() or settings.DEFAULT_LOCATION_NAME,
                )
            st.toast(f"{len(synced_records)} dias sincronizados para {loc_name_in}.")
            st.rerun()
        except Exception as exc:
            st.error(f"Erro ao consultar Open-Meteo: {exc}")

    if weather_df.empty:
        st.caption("Nenhum dado climático sincronizado ainda.")
    else:
        w1, w2, w3, w4 = st.columns(4)
        with w1:
            render_kpi_card(
                f"Estresse Ambiental • {weather_summary['latest_date']}",
                f"{weather_summary['thermal_stress_score']:.0f}/100",
                weather_summary["location_name"],
                status_color=weather_summary["status_color"],
                status_text=weather_summary["status_label"],
            )
        with w2:
            render_kpi_card(
                "Temperatura & Orvalho",
                f"{_fmt(weather_summary['temp_mean_c'], '°C')}",
                f"Máx {_fmt(weather_summary['temp_max_c'], '°C')} • Orvalho {_fmt(weather_summary['dew_point_mean_c'], '°C')} • Umidade {_fmt(weather_summary['humidity_mean_pct'], '%', 0)}",
            )
        with w3:
            p_delta = weather_summary["pressure_delta_24h"]
            delta_str = f"Δ 24h: {p_delta:+.1f} hPa" if p_delta is not None else "Δ 24h: —"
            render_kpi_card(
                "Pressão Barométrica",
                _fmt(weather_summary["surface_pressure_hpa"], " hPa", 0),
                f"{delta_str} • Vento máx {_fmt(weather_summary['wind_speed_max_kmh'], ' km/h', 0)}",
            )
        with w4:
            render_kpi_card(
                "Qualidade do Ar & UV",
                f"AQI {_fmt(weather_summary['us_aqi_max'], '', 0)}",
                f"PM2.5 {_fmt(weather_summary['pm2_5_mean'], ' µg/m³')} • UV Máx {_fmt(weather_summary['uv_index_max'])}",
            )

        accent = STATUS_DOT_COLORS.get(weather_summary["status_color"], PALETTE["sky"])
        render_insight_list("Leitura Ambiental", weather_summary["insights"], accent_color=accent)

        st.plotly_chart(plot_weather_thermal(weather_view), config=PLOTLY_CONFIG)
        st.plotly_chart(plot_weather_barometric_aqi(weather_view), config=PLOTLY_CONFIG)

        st.markdown('<div class="mf-section-title">Cruzamento Clima × Saúde</div>', unsafe_allow_html=True)
        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            val = env_relation["corr_thermal_to_steps"]
            render_kpi_card("Estresse Térmico → Passos", f"r = {val:+.2f}" if val is not None else "—", f"{env_relation['paired_steps_days']} dias pareados")
        with ec2:
            val = env_relation["corr_dewpoint_to_sleep"]
            render_kpi_card("Orvalho → Sono Seguinte", f"r = {val:+.2f}" if val is not None else "—", f"{env_relation['paired_sleep_days']} noites pareadas")
        with ec3:
            val = env_relation["corr_pressure_to_sleep"]
            render_kpi_card("Pressão → Sono Seguinte", f"r = {val:+.2f}" if val is not None else "—", "Correlação de Pearson")

        render_insight_list("Observações Ambientais", env_relation["insights"], accent_color=PALETTE["teal"])

        env_view = _slice_recent(env_relation["df"], "date", period_days)
        sc_col1, sc_col2 = st.columns(2)
        scatter_steps = plot_env_health_scatter(
            env_view,
            x_col="thermal_stress_score",
            y_col="steps_count",
            title="Estresse Ambiental × Passos",
            x_label="Estresse (0–100)",
            y_label="Passos",
        )
        scatter_sleep = plot_env_health_scatter(
            env_view,
            x_col="dew_point_mean_c",
            y_col="next_sleep_hours",
            title="Ponto de Orvalho × Sono Seguinte",
            x_label="Orvalho (°C)",
            y_label="Sono (h)",
        )
        if scatter_steps is not None:
            sc_col1.plotly_chart(scatter_steps, config=PLOTLY_CONFIG)
        if scatter_sleep is not None:
            sc_col2.plotly_chart(scatter_sleep, config=PLOTLY_CONFIG)

        st.markdown('<div class="mf-section-title">Histórico climático</div>', unsafe_allow_html=True)
        weather_table = weather_view.sort_values("weather_date", ascending=False)[
            [
                "weather_date",
                "temp_mean_c",
                "temp_max_c",
                "dew_point_mean_c",
                "humidity_mean_pct",
                "surface_pressure_hpa",
                "pressure_delta_24h",
                "uv_index_max",
                "us_aqi_max",
                "thermal_stress_score",
            ]
        ]
        st.dataframe(weather_table, hide_index=True)

# --- Aba 4: Dados & Conexões ---
with tab_data:
    sub_manual, sub_import, sub_webhook = st.tabs(["Registro Manual", "Importar Samsung Health", "HC Webhook & Logs"])

    with sub_manual:
        m_left, m_right = st.columns(2)

        with m_left:
            st.markdown('<div class="mf-section-title">Registrar Passos</div>', unsafe_allow_html=True)
            with st.form("quick_steps_form"):
                q_date = st.date_input("Data", value=today_local, key="q_step_date")
                q_steps = st.number_input("Passos do dia", min_value=1, max_value=250000, value=8500, step=100)
                q_dist = st.number_input("Distância (km) — opcional", min_value=0.0, max_value=300.0, value=None, step=0.1)
                q_active = st.number_input("Minutos ativos — opcional", min_value=0.0, max_value=1440.0, value=None, step=5.0)
                q_notes = st.text_input("Observação", placeholder="Opcional", key="step_notes")

                if st.form_submit_button("Salvar passos", type="primary"):
                    payload = StepsIn(
                        step_date=q_date,
                        steps_count=int(q_steps),
                        goal_steps=target_steps,
                        distance_km=q_dist,
                        active_minutes=q_active,
                        source="manual",
                        notes=q_notes or None,
                    )
                    with SessionLocal() as db:
                        saved = upsert_steps_log(db, payload, raw_json=payload.model_dump_json())
                    st.toast(f"Passos salvos: {saved.steps_count} em {saved.step_date}.")
                    st.rerun()

        with m_right:
            st.markdown('<div class="mf-section-title">Registrar Sono</div>', unsafe_allow_html=True)
            with st.form("manual_sleep_form"):
                sleep_date_val = st.date_input("Data ao acordar", value=today_local)
                t1, t2 = st.columns(2)
                bed_time_val = t1.time_input("Deitou", value=time(23, 0))
                wake_time_val = t2.time_input("Acordou", value=time(6, 45))

                s1, s2 = st.columns(2)
                duration_hours_override = s1.number_input("Duração (h) — opcional", min_value=0.0, max_value=24.0, value=None, step=0.25)
                sleep_score_val = s2.number_input("Score (0–100) — opcional", min_value=0.0, max_value=100.0, value=None, step=1.0)

                s3, s4, s5 = st.columns(3)
                deep_min = s3.number_input("Profundo (min)", min_value=0.0, max_value=720.0, value=None, step=5.0)
                rem_min = s4.number_input("REM (min)", min_value=0.0, max_value=720.0, value=None, step=5.0)
                light_min = s5.number_input("Leve (min)", min_value=0.0, max_value=900.0, value=None, step=5.0)

                s6, s7, s8 = st.columns(3)
                awake_min = s6.number_input("Acordado (min)", min_value=0.0, max_value=360.0, value=None, step=5.0)
                resting_hr_val = s7.number_input("FC Repouso", min_value=25.0, max_value=200.0, value=None, step=1.0)
                hrv_val = s8.number_input("HRV (ms)", min_value=1.0, max_value=300.0, value=None, step=1.0)

                feeling_val = st.slider("Percepção ao acordar (1 a 5)", 1, 5, 4)
                notes_val = st.text_input("Observações", placeholder="Opcional", key="sleep_notes")

                if st.form_submit_button("Salvar sono", type="primary"):
                    wake_dt = datetime.combine(sleep_date_val, wake_time_val)
                    bed_date = sleep_date_val - timedelta(days=1) if bed_time_val > wake_time_val else sleep_date_val
                    bed_dt = datetime.combine(bed_date, bed_time_val)
                    try:
                        payload = SleepIn(
                            sleep_date=sleep_date_val,
                            bedtime=bed_dt,
                            wake_time=wake_dt,
                            duration_hours=duration_hours_override if duration_hours_override and duration_hours_override > 0 else None,
                            deep_sleep_minutes=deep_min,
                            rem_sleep_minutes=rem_min,
                            light_sleep_minutes=light_min,
                            awake_minutes=awake_min,
                            sleep_score=sleep_score_val,
                            resting_hr=resting_hr_val,
                            hrv_rmssd=hrv_val,
                            subjective_feeling=feeling_val,
                            source="manual",
                            notes=notes_val or None,
                        )
                        with SessionLocal() as db:
                            saved = upsert_sleep_log(db, payload, raw_json=payload.model_dump_json())
                        st.toast(f"Sono de {saved.sleep_date} salvo.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(f"Erro ao validar: {exc}")

        if not steps_df.empty or not sleep_df.empty:
            st.divider()
            del_left, del_right = st.columns(2)
            with del_left:
                if not steps_df.empty:
                    step_dates = [str(d) for d in steps_df.sort_values("step_date", ascending=False)["step_date"].tolist()]
                    del_step_date = st.selectbox("Excluir passos da data", step_dates)
                    if st.button("Remover passos selecionados"):
                        with SessionLocal() as db:
                            if delete_steps_log_by_date(db, date.fromisoformat(del_step_date)):
                                st.rerun()
            with del_right:
                if not sleep_df.empty:
                    sleep_dates = [str(d) for d in sleep_df.sort_values("sleep_date", ascending=False)["sleep_date"].tolist()]
                    del_sleep_date = st.selectbox("Excluir sono da data", sleep_dates)
                    if st.button("Remover sono selecionado"):
                        with SessionLocal() as db:
                            if delete_sleep_log_by_date(db, date.fromisoformat(del_sleep_date)):
                                st.rerun()

    with sub_import:
        import_kind = st.radio(
            "Tipo de arquivo",
            options=["steps", "sleep"],
            format_func=lambda v: (
                "Passos Diários (step_daily_trend / pedometer_day_summary / CSV / JSON)"
                if v == "steps"
                else "Sono (shealth.sleep / CSV / JSON)"
            ),
            horizontal=True,
        )

        c_tmpl1, c_tmpl2, c_sample = st.columns(3)
        c_tmpl1.download_button(
            label="Template CSV (Passos)",
            data=generate_steps_csv_template(),
            file_name="template_passos.csv",
            mime="text/csv",
        )
        c_tmpl2.download_button(
            label="Template CSV (Sono)",
            data=generate_csv_template(),
            file_name="template_sono.csv",
            mime="text/csv",
        )
        if c_sample.button("Gerar 30 dias de exemplo"):
            n_steps, n_sleep = save_sample_datasets(days=30, include_sleep=True)
            st.toast(f"Salvos {n_steps} dias de passos e {n_sleep} noites de sono.")
            st.rerun()

        uploaded = st.file_uploader("Enviar arquivo (.csv ou .json)", type=["csv", "json"])
        if uploaded is not None:
            raw_bytes = uploaded.read()
            try:
                is_json = uploaded.name.lower().endswith(".json")
                if import_kind == "steps":
                    parsed_steps = parse_steps_json(raw_bytes) if is_json else parse_samsung_health_or_generic_steps_csv(raw_bytes)
                    if not parsed_steps:
                        st.warning("Nenhum registro válido de passos encontrado.")
                    else:
                        preview = [
                            {
                                "step_date": r.step_date,
                                "steps_count": r.steps_count,
                                "distance_km": r.distance_km,
                                "calories_kcal": r.calories_kcal,
                                "source": r.source,
                            }
                            for r in parsed_steps[:15]
                        ]
                        st.dataframe(pd.DataFrame(preview), hide_index=True)
                        if st.button(f"Importar {len(parsed_steps)} registro(s) de passos", type="primary"):
                            with SessionLocal() as db:
                                upsert_steps_batch(db, parsed_steps)
                            st.rerun()
                else:
                    parsed_sleep = parse_sleep_json(raw_bytes) if is_json else parse_samsung_health_or_generic_csv(raw_bytes)
                    if not parsed_sleep:
                        st.warning("Nenhum registro válido de sono encontrado.")
                    else:
                        preview = [
                            {
                                "sleep_date": r.sleep_date,
                                "duration_hours": round((r.duration_minutes or 0) / 60.0, 2),
                                "deep_min": r.deep_sleep_minutes,
                                "rem_min": r.rem_sleep_minutes,
                                "score": r.sleep_score,
                                "source": r.source,
                            }
                            for r in parsed_sleep[:15]
                        ]
                        st.dataframe(pd.DataFrame(preview), hide_index=True)
                        if st.button(f"Importar {len(parsed_sleep)} registro(s) de sono", type="primary"):
                            with SessionLocal() as db:
                                upsert_sleep_batch(db, parsed_sleep)
                            st.rerun()
            except Exception as exc:
                st.error(f"Falha ao processar arquivo: {exc}")

    with sub_webhook:
        is_cloud = bool(settings.PUBLIC_API_URL)
        if is_cloud:
            api_base = settings.PUBLIC_API_URL
        else:
            lan_ip = get_local_lan_ip()
            api_base = f"http://{lan_ip}:8000"

        key_suffix = f"?api_key={settings.WEBHOOK_API_KEY}" if settings.WEBHOOK_API_KEY else ""
        hc_webhook_url = f"{api_base}/api/v1/webhooks/hc-webhook{key_suffix}"

        st.markdown('<div class="mf-section-title">Endpoint para o aplicativo HC Webhook (Android)</div>', unsafe_allow_html=True)
        st.code(hc_webhook_url, language="text")

        if settings.WEBHOOK_API_KEY:
            st.caption("Autenticação ativa via `?api_key=` na URL (ou header `X-API-Key`).")
        else:
            st.caption("Modo aberto sem `WEBHOOK_API_KEY` configurada.")

        with st.expander("Instruções rápidas de configuração no Android", expanded=False):
            st.markdown(
                """
                1. **Samsung Health → Configurações → Health Connect:** permita leitura/gravação de Passos, Sono, Frequência Cardíaca, Distância e Calorias.
                2. **Android → Aplicativos → Samsung Health e HC Webhook → Bateria → Sem restrições.**
                3. **HC Webhook:** cole a URL acima, ative o envio agendado (ex: a cada 1h) e toque em **Sync Now** para testar.
                """
            )
            if not is_cloud:
                st.code(
                    "New-NetFirewallRule -DisplayName 'MonitorFit-API-8000' -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Any -Action Allow",
                    language="powershell",
                )

        sample_hc_payload = {
            "timestamp": f"{today_local}T09:00:00-03:00",
            "app_version": "1.9.33",
            "steps": [
                {
                    "start_time": f"{today_local}T00:00:00-03:00",
                    "end_time": f"{today_local}T09:00:00-03:00",
                    "count": 4850,
                }
            ],
            "distance": [
                {
                    "start_time": f"{today_local}T00:00:00-03:00",
                    "end_time": f"{today_local}T09:00:00-03:00",
                    "meters": 3680,
                }
            ],
            "resting_heart_rate": [{"time": f"{today_local}T06:25:00-03:00", "bpm": 51}],
        }

        b_sim, b_ref, _ = st.columns([1.2, 1.0, 2.5])
        if b_sim.button("Simular envio HC Webhook"):
            with SessionLocal() as db:
                result = process_hc_webhook_payload(db, sample_hc_payload)
            st.toast(f"Simulação salva: {result['summary']}")
            st.rerun()
        if b_ref.button("Atualizar logs"):
            st.rerun()

        st.markdown('<div class="mf-section-title">Últimos envios recebidos</div>', unsafe_allow_html=True)
        with SessionLocal() as db:
            webhook_events = list_webhook_events(db, limit=10)

        if not webhook_events:
            st.caption("Nenhum payload recebido pelo endpoint ainda.")
        else:
            events_rows = [
                {
                    "id": ev.id,
                    "recebido_utc": ev.received_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": ev.status,
                    "passos_dias": ev.steps_synced,
                    "sono_noites": ev.sleep_synced,
                    "resumo": ev.summary,
                }
                for ev in webhook_events
            ]
            st.dataframe(pd.DataFrame(events_rows), hide_index=True)

            latest_ev = webhook_events[0]
            if latest_ev.raw_payload:
                with st.expander("Payload JSON do último envio"):
                    try:
                        st.json(json.loads(latest_ev.raw_payload))
                    except ValueError:
                        st.code(latest_ev.raw_payload, language="text")
