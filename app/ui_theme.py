"""Design system Dark Mode minimalista e helpers de UI/Plotly para o Dashboard."""

import html
import re
import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "bg": "#0B0F17",
    "surface": "#121824",
    "surface_alt": "#161E2E",
    "border": "#1E293B",
    "text": "#F1F5F9",
    "text_muted": "#94A3B8",
    "text_subtle": "#64748B",
    "sky": "#38BDF8",
    "teal": "#2DD4BF",
    "indigo": "#818CF8",
    "violet": "#A78BFA",
    "emerald": "#34D399",
    "amber": "#F59E0B",
    "coral": "#FB7185",
}

STATUS_DOT_COLORS = {
    "green": PALETTE["emerald"],
    "orange": PALETTE["amber"],
    "yellow": PALETTE["amber"],
    "red": PALETTE["coral"],
    "blue": PALETTE["sky"],
    "gray": PALETTE["text_subtle"],
}

PLOTLY_CONFIG = {"displayModeBar": False}

_LEADING_STATUS_EMOJI_RE = re.compile(r"^[\U0001F300-\U0001FAFF\u2600-\u27BF\s]+")


def clean_status_text(label: str | None) -> str:
    """Remove emojis iniciais de rótulos vindos dos serviços mantendo o texto limpo."""
    if not label:
        return "Sem dados"
    cleaned = _LEADING_STATUS_EMOJI_RE.sub("", str(label)).strip()
    return cleaned or str(label).strip()


def inject_custom_css() -> None:
    """Injeta tipografia Inter e estilos Dark Mode refinados no Streamlit."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"], .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: #E6EDF3;
        }

        .stApp {
            background-color: #0B0F17;
        }

        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: rgba(11, 15, 23, 0.72);
            backdrop-filter: blur(8px);
        }

        .block-container {
            padding-top: 1.8rem;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }

        section[data-testid="stSidebar"] {
            background-color: #0F1520;
            border-right: 1px solid #1E293B;
        }

        /* Abas estilo underline minimalista */
        div[data-baseweb="tab-list"] {
            gap: 1.5rem;
            border-bottom: 1px solid #1E293B;
            margin-bottom: 1.25rem;
        }
        button[data-baseweb="tab"] {
            background: transparent !important;
            border: none !important;
            padding: 0.6rem 0.15rem !important;
            color: #94A3B8 !important;
            font-weight: 500 !important;
            font-size: 0.92rem !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #F8FAFC !important;
            font-weight: 600 !important;
        }
        div[data-baseweb="tab-highlight"] {
            background-color: #38BDF8 !important;
            height: 2px !important;
        }

        /* Cards e superfícies */
        .mf-header {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 1rem;
            margin-bottom: 1.25rem;
            padding-bottom: 0.85rem;
            border-bottom: 1px solid #1E293B;
        }
        .mf-title {
            font-size: 1.55rem;
            font-weight: 700;
            letter-spacing: -0.025em;
            color: #F8FAFC;
            margin: 0;
            line-height: 1.2;
        }
        .mf-subtitle {
            font-size: 0.88rem;
            color: #94A3B8;
            margin-top: 0.25rem;
        }
        .mf-badge {
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #38BDF8;
            background: rgba(56, 189, 248, 0.10);
            border: 1px solid rgba(56, 189, 248, 0.24);
            padding: 0.28rem 0.65rem;
            border-radius: 999px;
            white-space: nowrap;
        }

        .mf-card {
            background: #121824;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 1.05rem 1.2rem;
            margin-bottom: 0.9rem;
            transition: border-color 0.15s ease;
        }
        .mf-card:hover {
            border-color: #2B3B52;
        }
        .mf-card-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 0.45rem;
        }
        .mf-card-value {
            font-size: 1.85rem;
            font-weight: 700;
            letter-spacing: -0.03em;
            color: #F8FAFC;
            font-variant-numeric: tabular-nums;
            line-height: 1.15;
        }
        .mf-card-sub {
            font-size: 0.82rem;
            color: #94A3B8;
            margin-top: 0.35rem;
            font-variant-numeric: tabular-nums;
        }
        .mf-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            margin-top: 0.65rem;
            padding: 0.22rem 0.6rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 500;
            color: #E2E8F0;
            background: rgba(148, 163, 184, 0.08);
            border: 1px solid rgba(148, 163, 184, 0.16);
        }
        .mf-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }

        .mf-insight-box {
            background: #121824;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 1rem 1.2rem;
            margin-top: 0.5rem;
            margin-bottom: 1rem;
        }
        .mf-insight-title {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 0.6rem;
        }
        .mf-insight-list {
            margin: 0;
            padding-left: 1.1rem;
            color: #CBD5E1;
            font-size: 0.88rem;
            line-height: 1.6;
        }
        .mf-insight-list li {
            margin-bottom: 0.25rem;
        }

        .mf-section-title {
            font-size: 0.95rem;
            font-weight: 600;
            color: #E2E8F0;
            margin: 0.6rem 0 0.4rem 0;
            letter-spacing: -0.01em;
        }

        /* Botões, expanders e tabelas mais refinados */
        .stButton > button {
            border-radius: 8px !important;
            font-weight: 500 !important;
            border: 1px solid #263347 !important;
            transition: all 0.15s ease !important;
        }
        .stButton > button[kind="primary"] {
            background-color: #0EA5E9 !important;
            border-color: #0EA5E9 !important;
            color: #08101A !important;
            font-weight: 600 !important;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #38BDF8 !important;
            border-color: #38BDF8 !important;
        }
        div[data-testid="stExpander"] {
            background-color: #121824;
            border: 1px solid #1E293B;
            border-radius: 10px;
        }
        div[data-testid="stDataFrame"] {
            border: 1px solid #1E293B;
            border-radius: 10px;
            overflow: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str = "", badge: str = "") -> None:
    """Renderiza cabeçalho editorial limpo."""
    badge_html = f'<span class="mf-badge">{html.escape(badge)}</span>' if badge else ""
    sub_html = f'<div class="mf-subtitle">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="mf-header">
            <div>
                <h1 class="mf-title">{html.escape(title)}</h1>
                {sub_html}
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    status_color: str | None = None,
    status_text: str | None = None,
) -> None:
    """Renderiza card de métrica com tipografia tabular e status pill discreta."""
    sub_html = f'<div class="mf-card-sub">{html.escape(subtext)}</div>' if subtext else ""
    pill_html = ""
    if status_text:
        dot_color = STATUS_DOT_COLORS.get(status_color or "gray", PALETTE["text_subtle"])
        pill_html = (
            f'<div class="mf-pill">'
            f'<span class="mf-dot" style="background:{dot_color};"></span>'
            f'<span>{html.escape(clean_status_text(status_text))}</span>'
            f"</div>"
        )

    st.markdown(
        f"""
        <div class="mf-card">
            <div class="mf-card-label">{html.escape(label)}</div>
            <div class="mf-card-value">{html.escape(value)}</div>
            {sub_html}
            {pill_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_list(
    title: str,
    items: list[str],
    accent_color: str = PALETTE["sky"],
) -> None:
    """Renderiza lista de observações em card único com borda lateral sutil."""
    if not items:
        return
    lis = "".join(f"<li>{html.escape(clean_status_text(item))}</li>" for item in items)
    st.markdown(
        f"""
        <div class="mf-insight-box" style="border-left: 3px solid {accent_color};">
            <div class="mf-insight-title">{html.escape(title)}</div>
            <ul class="mf-insight-list">{lis}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig: go.Figure, height: int = 340, title: str = "") -> go.Figure:
    """Aplica tema Dark Mode limpo e consistente aos gráficos Plotly."""
    title_cfg = (
        dict(
            text=title,
            font=dict(size=14, color=PALETTE["text"], family="Inter, sans-serif"),
            x=0,
            xanchor="left",
        )
        if title
        else None
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=PALETTE["text_muted"], size=12),
        title=title_cfg,
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#334155",
            font=dict(color="#F8FAFC", size=12, family="Inter, sans-serif"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=PALETTE["text_muted"]),
        ),
        margin=dict(l=12, r=12, t=54 if title else 36, b=16),
        height=height,
        bargap=0.28,
    )
    fig.update_xaxes(
        showgrid=False,
        showline=False,
        zeroline=False,
        tickfont=dict(color=PALETTE["text_subtle"], size=11),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148, 163, 184, 0.08)",
        showline=False,
        zeroline=False,
        tickfont=dict(color=PALETTE["text_subtle"], size=11),
        title_font=dict(color=PALETTE["text_muted"], size=11),
    )
    return fig
