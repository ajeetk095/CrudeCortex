"""Live Market — oil-complex monitor with freshness labels (monitoring only)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from crudecortex.live.market import INSTRUMENTS
from ui import charts
from ui.components import (disclaimer, empty_state, filter_panel, insight_panel, page_header,
                           section, show_chart, show_table)
from ui.data import clear_live_caches, get_snapshot, try_history
from ui.live import live_strip
from ui.theme import freshness_badge

page_header("Live Market", "Latest prices for the oil complex, labelled by source and freshness.",
            section="Analyse", icon="🛰️")
st.error("**Identifier discipline.** Live tickers are *proxies*, not the academic series: `WTI_Spot` "
         "(FRED WTISPLC, monthly average) ≠ `CL=F` (front-month futures); `USD_DXY` (FRED DTWEXBGS) ≠ "
         "`DX-Y.NYB` (ICE dollar index). Never mix them in research calculations.", icon="🧭")

with filter_panel("View options"):
    c1, c2, c3 = st.columns([3, 1.5, 1.2], vertical_alignment="bottom")
    chosen = c1.multiselect("Instruments to chart", [INSTRUMENTS[k][0] for k in INSTRUMENTS],
                            default=[INSTRUMENTS["WTI"][0], INSTRUMENTS["BRENT"][0]])
    rng = c2.selectbox("Range", ["1 month", "3 months", "1 year"], index=0)
    if c3.button("↻ Refresh now"):
        clear_live_caches()
        st.rerun()

section("Latest observations")
live_strip(tuple(INSTRUMENTS))
snap = get_snapshot()
rows = []
for q in snap.quotes.values():
    rows.append({"Indicator": q.label, "Ticker": q.ticker, "Latest": q.last,
                 "1-day %": q.change_pct, "Observed": q.obs_time or "—", "Role": q.role,
                 "Freshness": "DELAYED" if q.ok else "UNAVAILABLE"})
df = pd.DataFrame(rows)
show_table(df.style.format({"Latest": "{:,.2f}", "1-day %": "{:+.2f}%"}, na_rep="—"), hide_index=True)
st.markdown(" ".join(freshness_badge(k) for k in ("DELAYED", "UNAVAILABLE")) +
            " &nbsp; Yahoo quotes are typically ~15 minutes delayed; unavailable feeds are shown as such, never guessed.",
            unsafe_allow_html=True)

section("Price history")
period = {"1 month": "1mo", "3 months": "3mo", "1 year": "1y"}[rng]
series, shown = {}, []
for k, (label, tkr, _) in INSTRUMENTS.items():
    if label in chosen:
        s, err = try_history(tkr, period)
        if s is not None:
            series[f"{label} ({tkr})"] = s
        else:
            shown.append(f"{label}: {err}")
if series:
    show_chart(charts.price_lines(series, "Daily closes — scales differ per asset; compare direction, not level"))
else:
    empty_state("No price history could be loaded.", "📡", "Check your connection and press Refresh.")
for m in shown:
    st.caption(f"⚠️ {m}")
disclaimer("Monitoring and research context only — no forecasts, signals or advice.")

insight_panel(
    "Live Market",
    [("Instruments monitored", str(len(INSTRUMENTS)), "WTI & Brent futures, VIX, S&P 500, dollar index, gas, energy ETF"),
     ("Quotes retrieved", str(sum(q.ok for q in snap.quotes.values())), "the rest are shown as unavailable")],
    ["Futures ≠ spot and the ICE dollar index ≠ the Fed broad index: proxies must be labelled.",
     "In April 2020 intraday feeds printed −$37.63 while the monthly series never went negative."],
    "Think of this as an airport departure board for oil-related markets. If a feed is down, the board says so.",
    "Yahoo Finance chart API (yfinance fallback for histories), 30–120 s caches, per-ticker isolation so one "
    "failure never blanks the board, UTC retrieval timestamps.")
