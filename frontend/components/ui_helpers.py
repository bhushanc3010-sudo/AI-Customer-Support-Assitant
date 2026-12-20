"""Reusable UI styling helpers and badge components for Streamlit."""

from pathlib import Path
import html
import streamlit as st

CSS_PATH = Path(__file__).resolve().parents[1] / "assets" / "styles.css"


def inject_custom_css() -> None:
    """Inject the custom SaaS CSS stylesheet into the Streamlit page."""
    if CSS_PATH.exists():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_hero(title: str, subtitle: str, badge: str | None = None) -> None:
    """Render a polished gradient hero header."""
    badge_html = f'<div class="hero-badge">{html.escape(badge)}</div>' if badge else ""
    st.markdown(
        f"""
        <div class="hero-banner">
            {badge_html}
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str | int | float, icon: str = "") -> None:
    """Render a styled KPI card."""
    prefix = f"{icon} " if icon else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{prefix}{html.escape(str(label))}</div>
            <div class="kpi-value">{html.escape(str(value))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(status: str) -> str:
    """Return an HTML status pill badge."""
    cls = f"pill-{status.lower()}"
    return f'<span class="pill {cls}">{html.escape(status)}</span>'


def priority_pill(priority: str) -> str:
    """Return an HTML priority pill badge."""
    cls = f"pill-{priority.lower()}"
    return f'<span class="pill {cls}">{html.escape(priority)}</span>'
