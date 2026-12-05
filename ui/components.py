"""Reusable UI building blocks — every page is assembled from these."""
from __future__ import annotations

import datetime as dt
import html
import inspect
from contextlib import contextmanager

import streamlit as st

from ui.theme import CSS, PRIMARY_DARK


# ------------------------------------------------------------------ global
def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ width helpers
def show_chart(fig, **kw):
    """Full-width Plotly chart across Streamlit versions."""
    if "width" in inspect.signature(st.plotly_chart).parameters:
        return st.plotly_chart(fig, width="stretch", **kw)
    return st.plotly_chart(fig, use_container_width=True, **kw)


def show_table(data, **kw):
    """Full-width dataframe across Streamlit versions."""
    try:
        return st.dataframe(data, width="stretch", **kw)
    except Exception:                                    # older Streamlit
        return st.dataframe(data, use_container_width=True, **kw)


# ------------------------------------------------------------------ page chrome
def page_header(title: str, subtitle: str | None = None, section: str | None = None,
                icon: str = "") -> None:
    """Breadcrumb → H1 title → one-line purpose. Used by every page."""
    crumbs = "CrudeCortex"
    if section:
        crumbs += f" › {html.escape(section)}"
    crumbs += f" › <b>{html.escape(title)}</b>"
    st.markdown(f"<nav class='cc-crumbs' aria-label='Breadcrumb'>{crumbs}</nav>",
                unsafe_allow_html=True)
    st.title(f"{icon} {title}".strip())
    if subtitle:
        st.markdown(f"<div class='cc-sub'>{html.escape(subtitle)}</div>", unsafe_allow_html=True)


def section(title: str, caption: str | None = None) -> None:
    st.markdown(f"## {title}")
    if caption:
        st.caption(caption)


@contextmanager
def filter_panel(title: str = "Filters & parameters", icon: str = "🎛️"):
    """Bordered container for a page's own controls (never the sidebar)."""
    with st.container(border=True):
        st.markdown(f"**{icon} {title}**")
        yield


def disclaimer(text: str | None = None) -> None:
    text = text or ("Statistical analysis under stated assumptions — not a forecast, trading "
                    "signal or investment advice.")
    st.markdown(f"<div class='cc-disclaimer' role='note'>⚠️ {html.escape(text)}</div>",
                unsafe_allow_html=True)


def empty_state(message: str, icon: str = "🗒️", hint: str | None = None) -> None:
    extra = f"<br><small>{html.escape(hint)}</small>" if hint else ""
    st.markdown(f"<div class='cc-empty'><div style='font-size:2rem'>{icon}</div>"
                f"{html.escape(message)}{extra}</div>", unsafe_allow_html=True)


def chip(text: str, kind: str = "off") -> str:
    return f"<span class='cc-chip {kind}'>{html.escape(text)}</span>"


# ------------------------------------------------------------------ cards
def feature_card(icon: str, title: str, text: str, page: str, cta: str = "Open") -> None:
    st.markdown(f"<div class='cc-card'><div class='ico' aria-hidden='true'>{icon}</div>"
                f"<h4>{html.escape(title)}</h4><p>{html.escape(text)}</p></div>",
                unsafe_allow_html=True)
    st.page_link(page, label=f"{cta} →")


def insight_card(title: str, text: str, level: str = "warning") -> None:
    st.markdown(f"<div class='cc-card cc-insight {level}'><h4>{html.escape(title)}</h4>"
                f"<p>{html.escape(text)}</p></div>", unsafe_allow_html=True)


def kpi_row(items) -> None:
    """items: list of (label, value, delta|None, help|None)."""
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        label, value = it[0], it[1]
        delta = it[2] if len(it) > 2 else None
        help_txt = it[3] if len(it) > 3 else None
        c.metric(label=label, value=value, delta=delta,
                 delta_color="off" if delta and str(delta).startswith(("≈", " ", "~")) else "normal",
                 help=help_txt)


def insight_panel(page, numbers, insights, plain, technical) -> None:
    """Bottom-of-page explainer used on every analytical page (values are dynamic)."""
    st.divider()
    st.markdown("### 🧭 Understand this page — " + page)
    st.caption("Every key number explained: what it is, what it means, and why it matters.")
    st.markdown("**📏 The numbers & what they mean**")
    for label, value, meaning in numbers:
        st.markdown(
            f"<div class='insight-num'><b>{label}:</b> <span style='color:{PRIMARY_DARK};"
            f"font-weight:700'>{value}</span> &nbsp;—&nbsp; {meaning}</div>",
            unsafe_allow_html=True)
    st.markdown("**💡 Key insights**")
    for i in insights:
        st.markdown(f"- {i}")
    st.markdown("<div class='insight-plain'>🟢 <b>For non-technical readers:</b><br>"
                + plain + "</div>", unsafe_allow_html=True)
    with st.expander("🔬 Technical detail — how these numbers were produced"):
        st.caption(technical)


# ------------------------------------------------------------------ session activity
def log_activity(kind: str, text: str) -> None:
    log = st.session_state.setdefault("activity", [])
    log.insert(0, {"time": dt.datetime.now().strftime("%H:%M:%S"), "kind": kind, "text": text})
    del log[20:]


def recent_activity(n: int = 6) -> list[dict]:
    return st.session_state.get("activity", [])[:n]


# ------------------------------------------------------------------ formatting
def usd(x: float, dec: int = 0) -> str:
    return f"{'-' if x < 0 else ''}${abs(x):,.{dec}f}"
