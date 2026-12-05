"""Global chrome: header (logo · search · status · alerts · profile) and footer."""
from __future__ import annotations

import datetime as dt

import streamlit as st

from crudecortex.config import (APP_NAME, APP_TAGLINE, AUTHOR, COPYRIGHT_YEAR, LINKEDIN_URL,
                                REPO_URL, VERSION)
from crudecortex.live.alerts import build_alerts
from ui.data import clear_live_caches, get_snapshot
from ui.live import status_chip_html
from ui.navigation import BY_KEY, PAGES

_LEVEL_ICON = {"danger": "🔴", "warning": "🟠", "info": "🔵", "success": "🟢"}


def _on_search() -> None:
    choice = st.session_state.get("global_search")
    if choice:
        st.session_state["_nav_target"] = choice
        st.session_state["global_search"] = None


def render_header(page_objs: dict) -> None:
    """Lightweight, global header — no page-specific controls."""
    target = st.session_state.pop("_nav_target", None)
    if target:
        key = next((p.key for p in PAGES if f"{p.icon} {p.title}" == target), None)
        if key:
            st.switch_page(page_objs[key])

    snap = get_snapshot()
    alerts = build_alerts(snap)
    n_alerts = sum(1 for a in alerts if a["level"] in ("danger", "warning"))

    with st.container(key="app_header"):
        c_brand, c_search, c_status, c_alert, c_user = st.columns(
            [3.2, 3.4, 2.6, 1.5, 1.5], vertical_alignment="center")
        c_brand.markdown(
            f"<div class='cc-brand'><span class='mark' aria-hidden='true'>🧠🛢️</span>"
            f"<div><div class='name'>{APP_NAME.upper()}</div>"
            f"<div class='tag'>{APP_TAGLINE}</div></div></div>", unsafe_allow_html=True)
        c_search.selectbox(
            "Search pages", [f"{p.icon} {p.title}" for p in PAGES], index=None,
            placeholder="🔍 Search pages…", label_visibility="collapsed",
            key="global_search", on_change=_on_search)
        c_status.markdown(status_chip_html(snap), unsafe_allow_html=True)
        with c_alert.popover(f"🔔 Alerts ({n_alerts})" if n_alerts else "🔔 Alerts"):
            st.markdown("**Notifications**")
            for a in alerts:
                st.markdown(f"{_LEVEL_ICON.get(a['level'], '•')} **{a['title']}**  \n{a['detail']}")
            st.caption(f"Based on data retrieved {snap.retrieved_at}.")
            if st.button("↻ Refresh data", key="hdr_refresh"):
                clear_live_caches()
                st.rerun()
        with c_user.popover("👤 Account"):
            st.markdown(f"**{AUTHOR}**  \nQuantitative Finance & AI")
            st.page_link(BY_KEY["methodology"].path, label="About & methodology", icon="🧪")
            st.page_link(BY_KEY["contact"].path, label="Contact", icon="✉️")
            st.page_link(BY_KEY["settings"].path, label="Settings & status", icon="⚙️")
            st.link_button("LinkedIn", LINKEDIN_URL)
            st.link_button("GitHub", REPO_URL)


def render_footer() -> None:
    year = max(COPYRIGHT_YEAR, dt.date.today().year)
    with st.container(key="app_footer"):
        c1, c2, c3 = st.columns([3, 2, 2])
        c1.markdown(f"**{APP_NAME}** · v{VERSION}  \n© {year} {AUTHOR}. MIT licensed. Research data © "
                    "FRED, EIA, Yahoo Finance under their terms.  \nStatistical analysis only — "
                    "not investment advice.")
        with c2:
            st.markdown("**Help**")
            st.page_link(BY_KEY["methodology"].path, label="Methodology & About")
            st.page_link(BY_KEY["reports"].path, label="Reports & Downloads")
        with c3:
            st.markdown("**Support**")
            st.page_link(BY_KEY["contact"].path, label="Contact support")
            st.page_link(BY_KEY["legal"].path, label="Terms & Privacy")
            st.page_link(BY_KEY["settings"].path, label="System status")
