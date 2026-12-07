"""
Medical-technology UI styling, badges, headers, and compliance banners for LIFELINK.
"""

import html
import streamlit as st

from config import APP_NAME, APP_TAGLINE, COLORS, DEMO_DATA_NOTICE, MEDICAL_DISCLAIMER


def inject_global_css() -> None:
    """Apply LIFELINK custom CSS palette and responsive card styling."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {COLORS["background"]};
            color: {COLORS["text"]};
        }}
        section[data-testid="stSidebar"] {{
            background-color: #FFFFFF;
            border-right: 1px solid {COLORS["border"]};
        }}
        .ll-hero {{
            background: linear-gradient(135deg, {COLORS["primary"]} 0%, {COLORS["primary_dark"]} 100%);
            color: #FFFFFF;
            padding: 26px 30px;
            border-radius: 14px;
            box-shadow: 0 6px 20px rgba(198, 40, 40, 0.16);
            margin-bottom: 18px;
        }}
        .ll-hero h1 {{
            margin: 0;
            font-size: 2.1rem;
            font-weight: 800;
            letter-spacing: 0.5px;
            color: #FFFFFF;
        }}
        .ll-hero p {{
            margin: 6px 0 0 0;
            font-size: 1.05rem;
            color: #FFEBEE;
        }}
        .ll-card {{
            background: #FFFFFF;
            border: 1px solid {COLORS["border"]};
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
            margin-bottom: 14px;
        }}
        .ll-card-accent {{
            border-left: 5px solid {COLORS["primary"]};
        }}
        .ll-metric-card {{
            background: #FFFFFF;
            border: 1px solid {COLORS["border"]};
            border-top: 4px solid {COLORS["primary"]};
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
            text-align: left;
        }}
        .ll-metric-label {{
            font-size: 0.82rem;
            color: {COLORS["muted"]};
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.4px;
        }}
        .ll-metric-value {{
            font-size: 1.65rem;
            font-weight: 800;
            color: {COLORS["text"]};
            margin-top: 4px;
        }}
        .ll-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            margin-right: 6px;
        }}
        .ll-badge-red {{ background: {COLORS["primary_light"]}; color: {COLORS["primary"]}; }}
        .ll-badge-green {{ background: {COLORS["success_bg"]}; color: {COLORS["success"]}; }}
        .ll-badge-amber {{ background: {COLORS["warning_bg"]}; color: {COLORS["warning"]}; }}
        .ll-badge-blue {{ background: {COLORS["info_bg"]}; color: {COLORS["info"]}; }}
        .ll-badge-gray {{ background: #EEEEEE; color: #424242; }}
        .ll-disclaimer {{
            background: #FFF8E1;
            border: 1px solid #FFE082;
            border-left: 4px solid {COLORS["warning"]};
            border-radius: 10px;
            padding: 12px 16px;
            font-size: 0.88rem;
            color: #4E342E;
            margin: 10px 0 14px 0;
        }}
        .ll-demo-banner {{
            background: #E3F2FD;
            border: 1px solid #BBDEFB;
            border-left: 4px solid #1565C0;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 0.85rem;
            color: #0D47A1;
            margin: 8px 0 14px 0;
        }}
        div.stButton > button[kind="primary"] {{
            background-color: {COLORS["primary"]};
            border-color: {COLORS["primary"]};
            color: #FFFFFF;
            font-weight: 600;
            border-radius: 8px;
        }}
        div.stButton > button[kind="primary"]:hover {{
            background-color: {COLORS["primary_dark"]};
            border-color: {COLORS["primary_dark"]};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str = "") -> None:
    """Render a consistent clean page header."""
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle or APP_TAGLINE)
    st.markdown(
        f"""
        <div class="ll-hero">
            <div style="font-size:0.85rem;font-weight:700;letter-spacing:1.2px;opacity:0.9;">{APP_NAME}</div>
            <h1>{safe_title}</h1>
            <p>{safe_sub}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, subtext: str = "") -> None:
    """Render a styled metric card."""
    st.markdown(
        f"""
        <div class="ll-metric-card">
            <div class="ll-metric-label">{html.escape(label)}</div>
            <div class="ll-metric-value">{html.escape(str(value))}</div>
            <div style="font-size:0.8rem;color:#616161;margin-top:2px;">{html.escape(subtext)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_medical_disclaimer() -> None:
    """Render preliminary compatibility medical disclaimer."""
    st.markdown(f'<div class="ll-disclaimer">⚕️ <b>Medical Safety Notice:</b> {html.escape(MEDICAL_DISCLAIMER)}</div>', unsafe_allow_html=True)


def render_demo_notice() -> None:
    """Render clear simulated/demo data notice."""
    st.markdown(f'<div class="ll-demo-banner">🧪 {html.escape(DEMO_DATA_NOTICE)}</div>', unsafe_allow_html=True)


def status_badge_html(status: str) -> str:
    """Return an HTML badge matching a request or verification status."""
    mapping = {
        "Open": "ll-badge-blue",
        "Searching": "ll-badge-amber",
        "Responses Received": "ll-badge-blue",
        "Donor Coordination": "ll-badge-amber",
        "Fulfilled": "ll-badge-green",
        "Closed": "ll-badge-gray",
        "Verified": "ll-badge-green",
        "Pending Verification": "ll-badge-amber",
        "Interested": "ll-badge-green",
        "Declined": "ll-badge-gray",
    }
    cls = mapping.get(status, "ll-badge-gray")
    return f'<span class="ll-badge {cls}">{html.escape(status)}</span>'
