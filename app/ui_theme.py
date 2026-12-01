"""Design System v1.1.9 — Telemetria Industrial & Pontuações Objetivas."""

from __future__ import annotations

import html
import math
import re
from typing import Any, Mapping, Sequence

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PLOTLY_CONFIG: dict[str, Any] = {"displayModeBar": False}

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "name": "dark",
        "bg_canvas": "#0B0D0F",
        "bg_surface": "#13161A",
        "bg_elevated": "#1B2027",
        "border_subtle": "#232931",
        "border_strong": "#394652",
        "text_primary": "#F4F1EA",
        "text_secondary": "#969FA6",
        "text_muted": "#6E7B85",
        "brand_accent": "#E84D1C",
        "brand_accent_hover": "#F25F30",
        "brand_accent_soft": "rgba(232, 77, 28, 0.14)",
        "steps": "#E85022",
        "sleep": "#A78BFA",
        "alcohol": "#F43F5E",
        "climate": "#2E90D1",
        "nutrition": "#34D399",
        "weight": "#D6D2C9",
        "positive": "#22C55E",
        "negative": "#F43F5E",
        "neutral": "#6E7B85",
        "warning": "#F59E0B",
        "positive_rgb": "34, 197, 94",
        "negative_rgb": "244, 63, 94",
        "neutral_rgb": "110, 123, 133",
        "climate_rgb": "46, 144, 209",
        "sleep_rgb": "167, 139, 250",
        "hatch_line": "rgba(244, 241, 234, 0.08)",
        "surface_glass": "rgba(20, 25, 33, 0.82)",
        "border_highlight": "rgba(244, 241, 234, 0.09)",
        "bg_gradient": (
            "radial-gradient(ellipse 70% 55% at 12% 0%, rgba(46, 144, 209, 0.16) 0%, transparent 60%), "
            "radial-gradient(ellipse 55% 45% at 88% 8%, rgba(232, 77, 28, 0.11) 0%, transparent 58%), "
            "radial-gradient(ellipse 60% 50% at 50% 100%, rgba(167, 139, 250, 0.08) 0%, transparent 62%), "
            "linear-gradient(165deg, #131A24 0%, #0E131B 48%, #0A0D12 100%)"
        ),
        "shadow_card": "0 8px 24px rgba(0, 0, 0, 0.22)",
        "shadow_popover": "0 12px 32px rgba(0, 0, 0, 0.45)",
        "gradient_focus_aura": (
            "radial-gradient(ellipse 60% 80% at 92% 10%, rgba(232, 77, 28, 0.14) 0%, transparent 60%), "
            "radial-gradient(ellipse 50% 60% at 15% 100%, rgba(46, 144, 209, 0.07) 0%, transparent 55%), "
            "linear-gradient(135deg, #161A20 0%, #13161A 100%)"
        ),
        "grain_opacity": "0.035",
    },
    "light": {
        "name": "light",
        "bg_canvas": "#F4F2ED",
        "bg_surface": "#FDFCFA",
        "bg_elevated": "#EAE6DE",
        "border_subtle": "#DFDAD0",
        "border_strong": "#9BA8AB",
        "text_primary": "#111315",
        "text_secondary": "#525860",
        "text_muted": "#64748B",
        "brand_accent": "#C93B12",
        "brand_accent_hover": "#B2320E",
        "brand_accent_soft": "rgba(201, 59, 18, 0.10)",
        "steps": "#C93B12",
        "sleep": "#6D28D9",
        "alcohol": "#9F1239",
        "climate": "#0E5A8A",
        "nutrition": "#059669",
        "weight": "#334155",
        "positive": "#15803D",
        "negative": "#BE123C",
        "neutral": "#64748B",
        "warning": "#B45309",
        "positive_rgb": "21, 128, 61",
        "negative_rgb": "190, 18, 60",
        "neutral_rgb": "100, 116, 139",
        "climate_rgb": "14, 90, 138",
        "sleep_rgb": "109, 40, 217",
        "hatch_line": "rgba(17, 19, 21, 0.07)",
        "surface_glass": "rgba(253, 252, 250, 0.90)",
        "border_highlight": "rgba(17, 19, 21, 0.10)",
        "bg_gradient": (
            "radial-gradient(ellipse 70% 50% at 12% 0%, rgba(14, 90, 138, 0.08) 0%, transparent 60%), "
            "radial-gradient(ellipse 55% 45% at 88% 8%, rgba(201, 59, 18, 0.06) 0%, transparent 58%), "
            "linear-gradient(165deg, #F8F6F1 0%, #EEF1F4 55%, #F2EEE6 100%)"
        ),
        "shadow_card": "0 2px 8px rgba(17, 19, 21, 0.06)",
        "shadow_popover": "0 8px 24px rgba(17, 19, 21, 0.12)",
        "gradient_focus_aura": (
            "radial-gradient(ellipse 60% 80% at 92% 10%, rgba(201, 59, 18, 0.08) 0%, transparent 60%), "
            "radial-gradient(ellipse 50% 60% at 15% 100%, rgba(14, 90, 138, 0.06) 0%, transparent 55%), "
            "linear-gradient(135deg, #FDFCFA 0%, #F7F4EE 100%)"
        ),
        "grain_opacity": "0.025",
    },
}

VARIABLES_META: dict[str, dict[str, str]] = {
    "PAS": {
        "code": "PAS",
        "label": "Passos",
        "unit": "passos",
        "color_key": "steps",
        "col": "steps_count",
        "source": "auto",
    },
    "SON": {
        "code": "SON",
        "label": "Sono",
        "unit": "h",
        "color_key": "sleep",
        "col": "sleep_hours",
        "source": "auto",
    },
    "CLI": {
        "code": "CLI",
        "label": "Clima",
        "unit": "pts",
        "color_key": "climate",
        "col": "thermal_stress_score",
        "source": "auto",
    },
    "ALC": {
        "code": "ALC",
        "label": "Álcool",
        "unit": "doses",
        "color_key": "alcohol",
        "col": "alcohol_doses",
        "source": "manual",
    },
    "ALI": {
        "code": "ALI",
        "label": "Alimentação",
        "unit": "pts",
        "color_key": "nutrition",
        "col": "nutrition_score",
        "source": "manual",
    },
    "PES": {
        "code": "PES",
        "label": "Peso",
        "unit": "kg",
        "color_key": "weight",
        "col": "weight_kg",
        "source": "manual",
    },
}

VARIABLE_ORDER: list[str] = ["PAS", "SON", "ALC", "CLI", "ALI", "PES"]

_NOISE_PATTERN = re.compile(r"[^\w\sÀ-ÿ°/%+\-.,:()·↗↘→]+", re.UNICODE)


def get_theme(theme_name: str | None = None) -> dict[str, str]:
    """Return palette dictionary for the active theme ('dark' or 'light')."""
    if theme_name == "light":
        return THEMES["light"]
    return THEMES["dark"]


def clean_status_text(text: str | None) -> str:
    """Strip emoji or non-editorial symbols while preserving Portuguese characters."""
    if not text:
        return ""
    cleaned = _NOISE_PATTERN.sub(" ", str(text))
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        fval = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(fval) or math.isinf(fval):
        return None
    return fval


def build_design_system_style_block(theme_name: str = "dark") -> str:
    """Build a compact <style> block with zero blank lines for CommonMark HTML safety."""
    t = get_theme(theme_name)
    grain_svg = (
        "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E"
        "%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/%3E"
        "%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E\")"
    )

    raw_css = f"""
:root {{
    --bg-canvas: {t['bg_canvas']};
    --bg-surface: {t['bg_surface']};
    --bg-elevated: {t['bg_elevated']};
    --surface-glass: {t['surface_glass']};
    --border-subtle: {t['border_subtle']};
    --border-strong: {t['border_strong']};
    --border-highlight: {t['border_highlight']};
    --text-primary: {t['text_primary']};
    --text-secondary: {t['text_secondary']};
    --text-muted: {t['text_muted']};
    --brand-accent: {t['brand_accent']};
    --brand-accent-hover: {t['brand_accent_hover']};
    --brand-accent-soft: {t['brand_accent_soft']};
    --color-steps: {t['steps']};
    --color-sleep: {t['sleep']};
    --color-alcohol: {t['alcohol']};
    --color-climate: {t['climate']};
    --color-nutrition: {t['nutrition']};
    --color-weight: {t['weight']};
    --status-positive: {t['positive']};
    --status-negative: {t['negative']};
    --status-neutral: {t['neutral']};
    --status-warning: {t['warning']};
    --shadow-card: {t['shadow_card']};
    --shadow-popover: {t['shadow_popover']};
    --gradient-focus-aura: {t['gradient_focus_aura']};
    --font-display: 'Barlow Condensed', sans-serif;
    --font-ui: 'Barlow', -apple-system, BlinkMacSystemFont, sans-serif;
    --font-mono: 'IBM Plex Mono', monospace;
}}

html, body, .stApp, [data-testid="stAppViewContainer"] {{
    background-color: var(--bg-canvas) !important;
    background: {t['bg_gradient']} !important;
    background-attachment: fixed !important;
    color: var(--text-primary) !important;
    font-family: var(--font-ui) !important;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
}}

[data-testid="stToolbar"] {{
    opacity: 0.45;
}}

[data-testid="stAppViewContainer"] > .main .block-container {{
    max-width: 1440px;
    padding-top: 1.15rem !important;
    padding-bottom: 3rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
}}

.tabular-nums {{
    font-variant-numeric: tabular-nums lining-nums !important;
    font-feature-settings: "tnum" 1, "lnum" 1 !important;
}}

.pattern-hatch {{
    background-image: repeating-linear-gradient(
        -45deg,
        transparent,
        transparent 5px,
        {t['hatch_line']} 5px,
        {t['hatch_line']} 6px
    );
}}

/* Streamlit structural theme alignment */
h1, h2, h3, h4 {{
    color: var(--text-primary) !important;
    font-family: var(--font-display) !important;
    letter-spacing: -0.015em;
}}

.stApp p,
.stApp span,
.stApp label,
.stApp div,
.stMarkdown p,
[data-testid="stWidgetLabel"] p,
[data-baseweb="select"] * {{
    font-family: var(--font-ui) !important;
}}

[data-testid="stTabs"] [role="tablist"] {{
    gap: 0.35rem;
    border-bottom: 1px solid var(--border-subtle);
    padding-bottom: 0.35rem;
    margin-bottom: 0.9rem;
}}

[data-testid="stTabs"] button[role="tab"] {{
    background: transparent !important;
    color: var(--text-secondary) !important;
    border: 1px solid transparent !important;
    border-radius: 6px !important;
    padding: 0.42rem 0.9rem !important;
    font-family: var(--font-mono) !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}}

[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
    background: var(--bg-surface) !important;
    color: var(--text-primary) !important;
    border-color: var(--border-strong) !important;
    box-shadow: var(--shadow-card);
}}

[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
    background-color: var(--brand-accent) !important;
    height: 2px !important;
}}

/* Primary & Secondary Buttons */
.stButton > button {{
    border-radius: 8px !important;
    font-family: var(--font-ui) !important;
    font-weight: 600 !important;
    font-size: 0.84rem !important;
    border: 1px solid var(--border-subtle) !important;
    background-color: var(--bg-surface) !important;
    color: var(--text-primary) !important;
    transition: border-color 140ms ease, background-color 140ms ease;
}}

.stButton > button:hover {{
    border-color: var(--border-strong) !important;
    background-color: var(--bg-elevated) !important;
}}

.stButton > button[kind="primary"] {{
    background-color: var(--brand-accent) !important;
    border-color: var(--brand-accent) !important;
    color: #FDFCFA !important;
}}

.stButton > button[kind="primary"]:hover {{
    background-color: var(--brand-accent-hover) !important;
    border-color: var(--brand-accent-hover) !important;
}}

/* Inputs, Selectboxes, Segmented Controls */
[data-baseweb="select"] > div,
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input,
[data-testid="stDateInput"] input {{
    background-color: var(--bg-surface) !important;
    color: var(--text-primary) !important;
    border-color: var(--border-subtle) !important;
    border-radius: 8px !important;
    font-variant-numeric: tabular-nums lining-nums;
}}

[data-testid="stSegmentedControl"] {{
    background: var(--surface-glass);
    backdrop-filter: blur(8px);
    border: 1px solid var(--border-highlight);
    border-radius: 10px;
    padding: 4px;
    gap: 4px;
}}

[data-testid="stSegmentedControl"] button {{
    font-family: var(--font-mono) !important;
    font-size: 0.76rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    border-radius: 7px !important;
    padding: 0.42rem 0.9rem !important;
}}

[data-testid="stSegmentedControl"] button[aria-checked="true"],
[data-testid="stSegmentedControl"] button[aria-pressed="true"] {{
    background: var(--brand-accent) !important;
    color: #FDFCFA !important;
}}

/* Dataframes & Expanders */
[data-testid="stDataFrame"],
[data-testid="stExpander"] {{
    background: var(--surface-glass) !important;
    backdrop-filter: blur(10px);
    border: 1px solid var(--border-highlight) !important;
    border-radius: 12px !important;
    box-shadow: var(--shadow-card);
}}

[data-testid="stDataFrame"] * {{
    font-family: var(--font-mono) !important;
    font-variant-numeric: tabular-nums lining-nums !important;
}}

/* Dialog / QuickLogDrawer */
[data-testid="stDialog"] [role="dialog"] {{
    background-color: var(--bg-surface) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border-strong) !important;
    border-radius: 12px !important;
    box-shadow: var(--shadow-popover) !important;
}}

/* Custom Components */
.ds-topbar {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 0 0.85rem 0;
    border-bottom: 1px solid var(--border-subtle);
    margin-bottom: 0.85rem;
}}

.ds-brand-title {{
    font-family: var(--font-display);
    font-weight: 800;
    font-size: 1.55rem;
    line-height: 1;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    color: var(--text-primary);
}}

.ds-brand-sub {{
    font-family: var(--font-mono);
    font-size: 0.68rem;
    font-weight: 500;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-muted);
}}

.ds-sync-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.3rem 0.65rem;
    border-radius: 9999px;
    border: 1px solid var(--border-subtle);
    background: var(--bg-surface);
    font-family: var(--font-mono);
    font-size: 0.68rem;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--text-secondary);
}}

.ds-hero-card {{
    position: relative;
    overflow: hidden;
    background: var(--gradient-focus-aura);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 1.35rem 1.5rem;
    margin-bottom: 1rem;
    box-shadow: var(--shadow-card);
}}

.ds-hero-grain {{
    position: absolute;
    inset: 0;
    background-image: {grain_svg};
    opacity: {t['grain_opacity']};
    pointer-events: none;
}}

.ds-hero-grid {{
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 1.25rem;
    align-items: center;
}}

@media (max-width: 780px) {{
    .ds-hero-grid {{
        grid-template-columns: 1fr;
    }}
}}

.ds-eyebrow {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--brand-accent);
    margin-bottom: 0.45rem;
}}

.ds-hero-headline {{
    font-family: var(--font-ui);
    font-weight: 600;
    font-size: clamp(1.35rem, 2.2vw, 1.9rem);
    line-height: 1.18;
    letter-spacing: -0.02em;
    color: var(--text-primary);
    margin: 0 0 0.5rem 0;
}}

.ds-hero-headline em {{
    font-family: var(--font-editorial);
    font-style: italic;
    font-weight: 400;
    font-size: clamp(1.65rem, 2.8vw, 2.35rem);
    color: var(--text-primary);
}}

.ds-hero-sub {{
    font-family: var(--font-ui);
    font-size: 0.9rem;
    line-height: 1.5;
    color: var(--text-secondary);
    max-width: 68ch;
    margin: 0;
}}

.ds-hero-stat {{
    text-align: right;
    min-width: 170px;
    padding: 0.85rem 1rem;
    border-radius: 10px;
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
}}

.ds-card {{
    background: var(--surface-glass);
    backdrop-filter: blur(10px);
    border: 1px solid var(--border-highlight);
    border-radius: 12px;
    padding: 1.1rem 1.2rem;
    box-shadow: var(--shadow-card);
    height: 100%;
}}

.ds-page-header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 0.75rem;
    padding-bottom: 0.75rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--border-highlight);
}}

.ds-page-kicker {{
    font-family: var(--font-mono) !important;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    color: var(--brand-accent);
    margin-bottom: 0.2rem;
}}

.ds-page-title {{
    font-family: var(--font-display) !important;
    font-weight: 800;
    font-size: 1.95rem;
    line-height: 1;
    letter-spacing: 0.015em;
    text-transform: uppercase;
    color: var(--text-primary);
    margin: 0;
}}

.ds-summary-strip {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
    margin-bottom: 1rem;
}}

@media (max-width: 900px) {{
    .ds-summary-strip {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
}}

.ds-summary-cell {{
    background: var(--surface-glass);
    backdrop-filter: blur(10px);
    border: 1px solid var(--border-highlight);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    box-shadow: var(--shadow-card);
}}

.ds-summary-val-row {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
    margin-top: 0.35rem;
}}

.ds-card-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.65rem;
}}

.ds-label-tech {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    font-family: var(--font-mono);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-secondary);
}}

.ds-dot {{
    width: 8px;
    height: 8px;
    border-radius: 9999px;
    display: inline-block;
    flex-shrink: 0;
}}

.ds-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.18rem 0.52rem;
    border-radius: 9999px;
    font-family: var(--font-mono);
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    font-variant-numeric: tabular-nums lining-nums;
}}

.ds-kpi-row {{
    display: flex;
    align-items: baseline;
    gap: 0.4rem;
    margin: 0.15rem 0 0.55rem 0;
}}

.ds-kpi-lg {{
    font-family: var(--font-display);
    font-weight: 700;
    font-size: clamp(2rem, 3.2vw, 2.75rem);
    line-height: 0.96;
    letter-spacing: -0.02em;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums lining-nums;
}}

.ds-kpi-unit {{
    font-family: var(--font-mono);
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--text-muted);
    text-transform: uppercase;
}}

.ds-raia-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: var(--font-mono);
    font-size: 0.72rem;
    margin-bottom: 0.32rem;
    font-variant-numeric: tabular-nums lining-nums;
}}

.ds-raia-track {{
    position: relative;
    width: 100%;
    height: 6px;
    border-radius: 9999px;
    background: var(--bg-elevated);
    overflow: visible;
    margin-bottom: 0.65rem;
}}

.ds-raia-fill {{
    height: 100%;
    border-radius: 9999px;
    transition: width 200ms ease;
}}

.ds-raia-baseline {{
    position: absolute;
    left: 50%;
    top: -3px;
    width: 2px;
    height: 12px;
    background: var(--border-strong);
    border-radius: 1px;
}}

.ds-card-foot {{
    font-family: var(--font-ui);
    font-size: 0.78rem;
    color: var(--text-muted);
    margin-top: 0.45rem;
    font-variant-numeric: tabular-nums lining-nums;
}}

.ds-section-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
    margin: 0.2rem 0 0.65rem 0;
}}

.ds-section-title {{
    font-family: var(--font-display);
    font-weight: 700;
    font-size: 1.28rem;
    letter-spacing: 0.01em;
    text-transform: uppercase;
    color: var(--text-primary);
}}

.ds-section-note {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
}}

.ds-matrix-grid {{
    display: grid;
    grid-template-columns: 36px repeat(6, minmax(0, 1fr));
    gap: 4px;
    align-items: center;
}}

.ds-matrix-hdr {{
    font-family: var(--font-mono);
    font-size: 0.68rem;
    font-weight: 700;
    text-align: center;
    letter-spacing: 0.05em;
    color: var(--text-secondary);
    padding: 0.25rem 0;
}}

.ds-matrix-rowhdr {{
    font-family: var(--font-mono);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: var(--text-secondary);
    text-align: right;
    padding-right: 0.35rem;
}}

.ds-matrix-cell {{
    height: 44px;
    border-radius: 4px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    font-family: var(--font-mono);
    font-size: 0.7rem;
    line-height: 1.1;
    font-variant-numeric: tabular-nums lining-nums;
    border: 1px solid var(--border-subtle);
}}

.ds-empty {{
    border: 1px dashed var(--border-strong);
    border-radius: 12px;
    padding: 2rem 1.5rem;
    background: var(--bg-surface);
    text-align: center;
    margin: 0.75rem 0;
}}
"""
    compact_css = "\n".join(line.strip() for line in raw_css.splitlines() if line.strip())
    return f"<style>\n{compact_css}\n</style>"


def inject_design_system_css(theme_name: str = "dark") -> None:
    """Inject Google Fonts <link> and <style> CSS separately so CommonMark never leaks CSS text."""
    fonts_link = (
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800'
        '&family=Barlow:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">'
    )
    st.markdown(fonts_link, unsafe_allow_html=True)
    st.markdown(build_design_system_style_block(theme_name), unsafe_allow_html=True)


def build_sparkline_svg(
    values: Sequence[Any],
    line_color: str,
    gap_color: str,
    width: int = 240,
    height: int = 42,
) -> str:
    """Build inline SVG sparkline that breaks across NaN gaps with dashed gap markers."""
    pts = [_safe_float(v) for v in values]
    valid = [v for v in pts if v is not None]
    if len(valid) < 2:
        return (
            f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
            f'aria-hidden="true">'
            f'<line x1="2" y1="{height // 2}" x2="{width - 2}" y2="{height // 2}" '
            f'stroke="{gap_color}" stroke-width="1.2" stroke-dasharray="3 3" opacity="0.65"/>'
            f"</svg>"
        )

    vmin = min(valid)
    vmax = max(valid)
    pad_x = 4.0
    pad_y = 5.0
    span_x = max(1.0, width - 2 * pad_x)
    span_y = max(1.0, height - 2 * pad_y)
    denom = vmax - vmin if (vmax - vmin) > 1e-9 else 1.0
    n = max(1, len(pts) - 1)

    coords: list[tuple[float, float] | None] = []
    for idx, v in enumerate(pts):
        if v is None:
            coords.append(None)
        else:
            x = pad_x + (idx / n) * span_x
            y = pad_y + (1.0 - (v - vmin) / denom) * span_y
            coords.append((round(x, 2), round(y, 2)))

    segments: list[list[tuple[float, float]]] = []
    curr: list[tuple[float, float]] = []
    for c in coords:
        if c is None:
            if curr:
                segments.append(curr)
                curr = []
        else:
            curr.append(c)
    if curr:
        segments.append(curr)

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" aria-hidden="true">'
    ]

    # Dashed bridges where days are missing
    for i in range(len(segments) - 1):
        p_end = segments[i][-1]
        p_next = segments[i + 1][0]
        parts.append(
            f'<line x1="{p_end[0]}" y1="{p_end[1]}" x2="{p_next[0]}" y2="{p_next[1]}" '
            f'stroke="{gap_color}" stroke-width="1.2" stroke-dasharray="3 3" opacity="0.75"/>'
        )

    for seg in segments:
        if len(seg) >= 2:
            points_attr = " ".join(f"{x},{y}" for x, y in seg)
            parts.append(
                f'<polyline fill="none" stroke="{line_color}" stroke-width="2" '
                f'stroke-linecap="round" stroke-linejoin="round" points="{points_attr}"/>'
            )
        elif len(seg) == 1:
            x, y = seg[0]
            parts.append(f'<circle cx="{x}" cy="{y}" r="2.2" fill="{line_color}"/>')

    # Highlight last valid observation
    last_pt = next((c for c in reversed(coords) if c is not None), None)
    if last_pt is not None:
        parts.append(
            f'<circle cx="{last_pt[0]}" cy="{last_pt[1]}" r="3" fill="{line_color}"/>'
        )

    parts.append("</svg>")
    return "".join(parts)


def render_brand_header(
    theme_name: str,
    sync_label: str = "SYNC // PASSOS · SONO · CLIMA",
) -> None:
    """Render compact industrial wordmark and live sync badge."""
    t = get_theme(theme_name)
    html_block = (
        '<div class="ds-topbar">'
        '<div>'
        '<div class="ds-brand-sub">TELEMETRIA BIOMÉTRICA // PONTUAÇÕES &amp; SÉRIES</div>'
        '<div class="ds-brand-title">MONITOR <span style="color:var(--brand-accent);">BIOMÉTRICO</span></div>'
        '</div>'
        f'<div class="ds-sync-pill"><span class="ds-dot" style="background:{t["positive"]};"></span>{html.escape(sync_label)}</div>'
        '</div>'
    )
    st.markdown(html_block, unsafe_allow_html=True)


def render_page_header(kicker: str, title: str, right_note: str = "") -> None:
    """Render distinct per-page header with mono kicker and Barlow Condensed display title."""
    note_html = (
        f'<div class="ds-section-note tabular-nums">{html.escape(right_note)}</div>'
        if right_note
        else ""
    )
    block = (
        '<div class="ds-page-header">'
        '<div>'
        f'<div class="ds-page-kicker">{html.escape(kicker)}</div>'
        f'<h1 class="ds-page-title">{html.escape(title)}</h1>'
        '</div>'
        f'{note_html}'
        '</div>'
    )
    st.markdown(block, unsafe_allow_html=True)


def render_summary_strip(items: Sequence[Mapping[str, Any]], theme_name: str = "dark") -> None:
    """Render compact 4-cell telemetry summary strip with zero prose clutter."""
    t = get_theme(theme_name)
    cells: list[str] = ['<div class="ds-summary-strip">']
    for item in items:
        label = str(item.get("label", ""))
        value = str(item.get("value", "—"))
        unit = str(item.get("unit", ""))
        tag = str(item.get("tag", ""))
        status_kind = str(item.get("status_kind", "neutral"))
        dot_color = str(item.get("dot_color") or t.get(status_kind, t["neutral"]))
        sc = t.get(status_kind, t["neutral"])
        tag_html = (
            f'<span class="ds-badge" style="color:{sc};background:rgba(128,128,128,0.10);'
            f'border:1px solid {sc};">{html.escape(clean_status_text(tag))}</span>'
            if tag
            else ""
        )
        unit_html = f'<span class="ds-kpi-unit">{html.escape(unit)}</span>' if unit else ""
        cells.append(
            '<div class="ds-summary-cell">'
            f'<div class="ds-label-tech"><span class="ds-dot" style="background:{dot_color};"></span>{html.escape(label)}</div>'
            '<div class="ds-summary-val-row">'
            f'<div style="display:flex;align-items:baseline;gap:0.35rem;"><span class="ds-kpi-lg" style="font-size:2rem;">{html.escape(value)}</span>{unit_html}</div>'
            f'{tag_html}'
            '</div>'
            '</div>'
        )
    cells.append('</div>')
    st.markdown("".join(cells), unsafe_allow_html=True)


def render_hero_insight_card(
    eyebrow: str,
    headline_plain: str,
    headline_emphasis: str,
    subtitle: str,
    metric_label: str,
    metric_value: str,
    status_label: str,
    status_kind: str = "neutral",
    paired_days: int = 0,
    theme_name: str = "dark",
) -> None:
    """Render the HeroInsightCard with focus aura and calibration state when n < 7."""
    t = get_theme(theme_name)
    calibrating = paired_days < 7

    if calibrating:
        pct = min(100, max(5, int(round((paired_days / 7) * 100))))
        right_panel = (
            '<div class="ds-hero-stat">'
            f'<div class="ds-label-tech" style="justify-content:flex-end;margin-bottom:0.35rem;">'
            f'<span class="ds-dot" style="background:{t["warning"]};"></span>CALIBRANDO BASELINE</div>'
            f'<div class="ds-kpi-lg" style="font-size:2rem;">{paired_days}/7 <span class="ds-kpi-unit">DIAS</span></div>'
            '<div class="ds-raia-track" style="margin:0.45rem 0 0.3rem 0;">'
            f'<div class="ds-raia-fill" style="width:{pct}%;background:{t["warning"]};"></div>'
            '</div>'
            '<div class="ds-card-foot" style="margin:0;">Correções r requerem n ≥ 7</div>'
            '</div>'
        )
    else:
        status_color = t.get(status_kind, t["neutral"])
        if status_kind in ("positive", "warning", "negative", "steps", "sleep", "climate", "nutrition"):
            badge_style = f"color:{status_color};background:rgba(128,128,128,0.12);border:1px solid {status_color};"
        else:
            badge_style = "color:var(--text-primary);background:var(--bg-elevated);border:1px solid var(--border-strong);"
        right_panel = (
            '<div class="ds-hero-stat">'
            f'<div class="ds-label-tech" style="justify-content:flex-end;margin-bottom:0.3rem;">{html.escape(metric_label)}</div>'
            f'<div class="ds-kpi-lg" style="font-size:2.1rem;">{html.escape(metric_value)}</div>'
            f'<div style="margin-top:0.45rem;"><span class="ds-badge" style="{badge_style}">{html.escape(clean_status_text(status_label))}</span></div>'
            '</div>'
        )

    card_html = (
        '<section class="ds-hero-card">'
        '<div class="ds-hero-grain"></div>'
        '<div class="ds-hero-grid">'
        '<div>'
        f'<div class="ds-eyebrow">{html.escape(eyebrow)}</div>'
        f'<h2 class="ds-hero-headline">{html.escape(headline_plain)} <em>{html.escape(headline_emphasis)}</em></h2>'
        f'<p class="ds-hero-sub">{html.escape(subtitle)}</p>'
        '</div>'
        f'{right_panel}'
        '</div>'
        '</section>'
    )
    st.markdown(card_html, unsafe_allow_html=True)


def render_metric_card(
    color_key: str,
    label: str,
    value_str: str,
    unit_str: str,
    bar_pct: float | None,
    scale_left_label: str,
    reference_label: str,
    ref_marker_pct: float | None = None,
    spark_values: Sequence[Any] = (),
    subtitle: str = "",
    score_badge: str = "",
    status_label: str = "",
    status_kind: str = "neutral",
    theme_name: str = "dark",
) -> None:
    """Render objective Garmin-style MetricCard with categorical dot, semantic score track, and gap-safe sparkline."""
    t = get_theme(theme_name)
    cat_color = t.get(color_key, t["brand_accent"])
    fill_color = t[status_kind] if status_kind in ("positive", "warning", "negative") else cat_color

    fill_pct = 0.0 if bar_pct is None or math.isnan(bar_pct) else max(0.0, min(100.0, float(bar_pct)))

    badge_parts: list[str] = []
    if score_badge:
        badge_parts.append(
            '<span class="ds-badge" style="color:var(--text-primary);background:var(--bg-elevated);'
            f'border:1px solid var(--border-strong);">{html.escape(clean_status_text(score_badge))}</span>'
        )
    if status_label:
        sc = t.get(status_kind, t["neutral"])
        badge_parts.append(
            f'<span class="ds-badge" style="color:{sc};background:rgba(128,128,128,0.10);'
            f'border:1px solid {sc};">{html.escape(clean_status_text(status_label))}</span>'
        )
    badge_html = f'<span style="display:inline-flex;gap:0.35rem;flex-wrap:wrap;justify-content:flex-end;">{"".join(badge_parts)}</span>'

    marker_html = ""
    if ref_marker_pct is not None and not math.isnan(ref_marker_pct):
        clamped_ref = max(1.0, min(99.0, float(ref_marker_pct)))
        marker_html = f'<div class="ds-raia-baseline" style="left:{clamped_ref:.1f}%;" title="Média de referência"></div>'

    spark_svg = build_sparkline_svg(spark_values, line_color=cat_color, gap_color=t["border_strong"])

    html_block = (
        '<div class="ds-card">'
        '<div class="ds-card-header">'
        f'<span class="ds-label-tech"><span class="ds-dot" style="background:{cat_color};"></span>{html.escape(label)}</span>'
        f'{badge_html}'
        '</div>'
        '<div class="ds-kpi-row">'
        f'<span class="ds-kpi-lg">{html.escape(value_str)}</span>'
        f'<span class="ds-kpi-unit">{html.escape(unit_str)}</span>'
        '</div>'
        '<div class="ds-raia-meta">'
        f'<span style="color:var(--text-secondary);font-weight:600;">{html.escape(scale_left_label)}</span>'
        f'<span style="color:var(--text-muted);">{html.escape(reference_label)}</span>'
        '</div>'
        '<div class="ds-raia-track">'
        f'<div class="ds-raia-fill" style="width:{fill_pct:.1f}%;background:{fill_color};"></div>'
        f'{marker_html}'
        '</div>'
        f'{spark_svg}'
        f'<div class="ds-card-foot">{html.escape(subtitle)}</div>'
        '</div>'
    )
    st.markdown(html_block, unsafe_allow_html=True)


def compute_pairwise_correlation_matrix(
    unified_df: pd.DataFrame,
) -> tuple[dict[tuple[str, str], float | None], dict[tuple[str, str], int]]:
    """Compute pairwise Pearson r and sample size n for all 6 canonical variables."""
    corr_map: dict[tuple[str, str], float | None] = {}
    n_map: dict[tuple[str, str], int] = {}

    for row_code in VARIABLE_ORDER:
        col_a = VARIABLES_META[row_code]["col"]
        for col_code in VARIABLE_ORDER:
            col_b = VARIABLES_META[col_code]["col"]
            if row_code == col_code:
                valid_n = int(unified_df[col_a].dropna().shape[0]) if col_a in unified_df else 0
                corr_map[(row_code, col_code)] = 1.0
                n_map[(row_code, col_code)] = valid_n
                continue
            if col_a not in unified_df or col_b not in unified_df:
                corr_map[(row_code, col_code)] = None
                n_map[(row_code, col_code)] = 0
                continue
            sub = unified_df[[col_a, col_b]].dropna()
            n_val = int(len(sub))
            n_map[(row_code, col_code)] = n_val
            if n_val < 7 or sub[col_a].std() <= 1e-9 or sub[col_b].std() <= 1e-9:
                corr_map[(row_code, col_code)] = None
            else:
                r_val = float(sub[col_a].corr(sub[col_b]))
                corr_map[(row_code, col_code)] = None if math.isnan(r_val) else round(r_val, 3)

    return corr_map, n_map


def render_correlation_matrix(
    corr_map: Mapping[tuple[str, str], float | None],
    n_map: Mapping[tuple[str, str], int],
    active_pair: tuple[str, str] = ("PAS", "SON"),
    theme_name: str = "dark",
) -> None:
    """Render compact 6x6 correlation matrix with hatch diagonal and n < 7 guards."""
    t = get_theme(theme_name)
    pair_set = {active_pair, (active_pair[1], active_pair[0])}

    parts: list[str] = [
        '<div class="ds-card">',
        '<div class="ds-card-header">',
        '<span class="ds-label-tech">MATRIZ DE CORRELAÇÕES 6×6</span>',
        '<span class="ds-section-note">PEARSON r · n ≥ 7</span>',
        '</div>',
        '<div class="ds-matrix-grid">',
        '<div></div>',
    ]

    for code in VARIABLE_ORDER:
        meta = VARIABLES_META[code]
        c = t[meta["color_key"]]
        parts.append(f'<div class="ds-matrix-hdr" style="color:{c};">{code}</div>')

    for r_code in VARIABLE_ORDER:
        r_meta = VARIABLES_META[r_code]
        parts.append(f'<div class="ds-matrix-rowhdr" style="color:{t[r_meta["color_key"]]};">{r_code}</div>')
        for c_code in VARIABLE_ORDER:
            r_val = corr_map.get((r_code, c_code))
            n_val = n_map.get((r_code, c_code), 0)
            is_active = (r_code, c_code) in pair_set and r_code != c_code
            border_style = f"1.5px solid {t['brand_accent']}" if is_active else f"1px solid {t['border_subtle']}"

            if r_code == c_code:
                parts.append(
                    f'<div class="ds-matrix-cell pattern-hatch" style="border:{border_style};color:{t["text_muted"]};">'
                    '<span>1.00</span>'
                    '</div>'
                )
            elif r_val is None:
                label_txt = "n<7" if n_val > 0 else "—"
                parts.append(
                    f'<div class="ds-matrix-cell" style="border:1px dashed {t["border_strong"]};color:{t["text_muted"]};">'
                    f'<span>{label_txt}</span>'
                    f'<span style="font-size:0.58rem;opacity:0.75;">n={n_val}</span>'
                    '</div>'
                )
            else:
                alpha = round(0.10 + min(0.45, abs(r_val) * 0.45), 2)
                rgb = t["positive_rgb"] if r_val >= 0 else t["negative_rgb"]
                arrow = "+" if r_val >= 0 else ""
                parts.append(
                    f'<div class="ds-matrix-cell" style="background:rgba({rgb},{alpha});border:{border_style};color:{t["text_primary"]};" '
                    f'title="{r_code} vs {c_code}: r={r_val:+.2f} (n={n_val})">'
                    f'<span style="font-weight:700;">{arrow}{r_val:.2f}</span>'
                    f'<span style="font-size:0.56rem;color:{t["text_secondary"]};">n={n_val}</span>'
                    '</div>'
                )

    parts.append('</div>')
    parts.append(
        '<div class="ds-card-foot" style="margin-top:0.65rem;">'
        'r (+) direta · r (-) inversa · n ≥ 7'
        '</div>'
    )
    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_empty_state(title: str, subtitle: str = "") -> None:
    """Render clean industrial empty state frame."""
    sub_html = (
        f'<div class="ds-card-foot" style="margin-top:0.35rem;">{html.escape(subtitle)}</div>'
        if subtitle
        else ""
    )
    block = (
        '<div class="ds-empty">'
        f'<div class="ds-section-title" style="margin-bottom:0.2rem;">{html.escape(title)}</div>'
        f'{sub_html}'
        '</div>'
    )
    st.markdown(block, unsafe_allow_html=True)


def apply_telemetry_plotly_theme(
    fig: go.Figure,
    theme_name: str = "dark",
    height: int = 340,
    title: str | None = None,
    show_legend: bool = True,
) -> go.Figure:
    """Apply Telemetria Industrial styling to any Plotly figure."""
    t = get_theme(theme_name)
    layout_kwargs: dict[str, Any] = {
        "height": height,
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {
            "family": "IBM Plex Mono, Barlow, sans-serif",
            "color": t["text_secondary"],
            "size": 11,
        },
        "margin": {"l": 44, "r": 20, "t": 44 if title else 24, "b": 38},
        "hovermode": "x unified",
        "hoverlabel": {
            "bgcolor": t["bg_elevated"],
            "bordercolor": t["border_strong"],
            "font": {"color": t["text_primary"], "family": "IBM Plex Mono, monospace", "size": 11},
        },
        "showlegend": show_legend,
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
            "font": {"color": t["text_secondary"], "size": 11},
            "bgcolor": "rgba(0,0,0,0)",
        },
        "xaxis": {
            "gridcolor": t["border_subtle"],
            "linecolor": t["border_subtle"],
            "zerolinecolor": t["border_subtle"],
            "tickfont": {"color": t["text_muted"], "size": 10},
        },
        "yaxis": {
            "gridcolor": t["border_subtle"],
            "linecolor": t["border_subtle"],
            "zerolinecolor": t["border_subtle"],
            "tickfont": {"color": t["text_muted"], "size": 10},
        },
    }
    if title:
        layout_kwargs["title"] = {
            "text": title,
            "x": 0.0,
            "font": {
                "family": "Barlow Condensed, sans-serif",
                "size": 18,
                "color": t["text_primary"],
            },
        }
    fig.update_layout(**layout_kwargs)
    return fig
