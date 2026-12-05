"""Auto-refreshing live-market widgets (Streamlit fragments)."""
from __future__ import annotations

import streamlit as st

from crudecortex.live.market import INSTRUMENTS
from ui.components import chip
from ui.data import get_snapshot

REFRESH_CHOICES = {"Off": 0, "15 s": 15, "30 s": 30, "60 s": 60, "5 min": 300}


def refresh_seconds() -> int:
    """User preference (Settings page) – default 30 s."""
    return int(st.session_state.get("refresh_s", 30))


def status_chip_html(snap) -> str:
    if snap.status == "OFFLINE":
        return chip("● OFFLINE · bundled data", "off")
    wti = snap.get("WTI")
    if wti and wti.ok:
        ch = wti.change_pct
        tail = f" ({ch:+.2f}%)" if ch is not None else ""
        kind = "live" if snap.status == "DELAYED" else "warn"
        return chip(f"● WTI ${wti.last:,.2f}{tail}", kind)
    return chip("● partial data", "warn")


def live_strip(keys=("WTI", "BRENT", "VIX", "USD", "SPX"), key: str = "live_strip") -> None:
    """Row of live metrics that refreshes itself without reloading the page."""
    secs = refresh_seconds()

    @st.fragment(run_every=f"{secs}s" if secs else None)
    def _strip():
        snap = get_snapshot()
        cols = st.columns(len(keys))
        for c, k in zip(cols, keys):
            q = snap.get(k)
            label = INSTRUMENTS[k][0]
            if q and q.ok:
                ch = q.change_pct
                c.metric(label, f"{q.last:,.2f}", f"{ch:+.2f}%" if ch is not None else None,
                         help=f"{q.ticker} · {q.role} · obs {q.obs_time}")
            else:
                c.metric(label, "—", "unavailable", delta_color="off",
                         help=(q.error if q else "not requested"))
        refreshed = f"auto-refresh {secs}s" if secs else "auto-refresh off"
        st.caption(f"Status **{snap.status}** · retrieved {snap.retrieved_at} · {refreshed} · "
                   "Yahoo Finance quotes are delayed and are proxies, not the academic series.")

    _strip()
