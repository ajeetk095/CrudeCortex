"""Home — overview dashboard: monitor, orient, navigate. (No controls live here.)"""
from __future__ import annotations

import streamlit as st

from crudecortex.live.alerts import build_alerts
from crudecortex.research.analytics import correlations_with_wti, descriptive_statistics
from ui.components import (empty_state, feature_card, insight_card, insight_panel, kpi_row,
                           recent_activity, section, usd)
from ui.data import get_forecast_brief, get_research, get_snapshot
from ui.live import live_strip

rd = get_research()
desc = descriptive_statistics(rd.returns)
corr = correlations_with_wti(rd.sterilized)
snap = get_snapshot()
brief = get_forecast_brief()
usable = sum(1 for v in rd.raw.columns if rd.raw[v].notna().any())

# ------------------------------------------------------------------ hero
wti = snap.get("WTI")
if wti and wti.ok:
    pulse = f"WTI ${wti.last:,.2f}" + (f" ({wti.change_pct:+.2f}% today)" if wti.change_pct is not None else "")
else:
    pulse = f"WTI ${rd.sterilized['WTI_Futures'].iloc[-1]:,.2f} (last bundled month — live feed offline)"
st.markdown(
    "<div class='cc-hero'><h1>🧠🛢️ CrudeCortex</h1>"
    "<p><b>The brain behind the barrel.</b> Simulate crude-oil price risk on live market data, "
    "explain it with probabilistic graphical models, and validate it out-of-sample — "
    "one workspace from raw data to risk numbers.</p>"
    f"<p style='margin:0'><b>Right now:</b> {pulse} · {usable} market & macro variables · "
    f"15 years of monthly history · annualised WTI volatility {desc['ann_vol_pct']:.0f}%</p></div>",
    unsafe_allow_html=True)
c1, c2, _ = st.columns([1.3, 1.3, 4])
if c1.button("▶ Run a simulation", type="primary"):
    st.switch_page("views/simulation.py")
if c2.button("📖 Explore the research"):
    st.switch_page("views/problem_literature.py")

# ------------------------------------------------------------------ live pulse
section("Market pulse", "Live prices refresh automatically (interval is set on the Settings page).")
live_strip(("WTI", "BRENT", "VIX", "USD", "SPX"))

# ------------------------------------------------------------------ overview cards
section("Quick overview")
last_sim = st.session_state.get("sim")
left, right = st.columns([3, 2])
with left:
    kpi_row([("Monthly observations", f"{len(rd.raw)}", "2010-01 → 2024-12"),
             ("Usable variables", f"{usable} / {len(rd.raw.columns)}", "2 never imputed"),
             ("Mean monthly return", f"{desc['mean_pct']:+.2f}%"),
             ("Excess kurtosis", f"{desc['excess_kurtosis']:.1f}", "fat tails")])
with right:
    with st.container(border=True):
        st.markdown("**Latest simulation (this session)**")
        if last_sim:
            s = last_sim["summary"]
            st.markdown(f"{last_sim['label']} · {last_sim['ticker']}  \n"
                        f"Expected P&L **{usd(s['expected_pnl'])}** · VaR95 **{usd(s['VaR95'])}** · "
                        f"P(profit) **{s['p_profit']:.0%}**")
            st.page_link("views/simulation.py", label="Open results →")
        else:
            st.caption("Nothing run yet.")
            st.page_link("views/simulation.py", label="Run your first simulation →")

# ------------------------------------------------------------------ feature access
section("Where to go next")
cards = [
    ("🎲", "Simulation", "Monte-Carlo, PGM what-ifs and VaR validation on live data.", "views/simulation.py", "Open simulation"),
    ("🔮", "Forecasting & Insights", "Scenario projections with confidence bands and mechanical signals.", "views/forecasting.py", "Open forecasts"),
    ("🛰️", "Live Market", "Oil complex prices with freshness labels and intraday view.", "views/live_market.py", "Open live market"),
    ("📈", "Analytics", "Exploratory analysis, stylized facts and the causality graph.", "views/eda.py", "Open analytics"),
    ("📑", "Reports & Downloads", "Datasets, model outputs and project documents.", "views/reports.py", "Open reports"),
    ("⚙️", "Settings & Status", "Refresh interval, integration health and cache controls.", "views/settings.py", "Open settings"),
]
for row in (cards[:3], cards[3:]):
    cols = st.columns(3)
    for col, (ico, title, text, page, cta) in zip(cols, row):
        with col:
            feature_card(ico, title, text, page, cta)

# ------------------------------------------------------------------ activity + insights
section("Activity & insights")
a_col, i_col = st.columns([2, 3])
with a_col:
    st.markdown("**Recent activity (this session)**")
    acts = recent_activity(6)
    if not acts:
        empty_state("No activity yet.", "🕘", "Simulations and what-ifs you run will appear here.")
    for a in acts:
        st.markdown(f"- `{a['time']}` **{a['kind']}** — {a['text']}")
with i_col:
    st.markdown("**Insights**")
    top = corr.index[0]
    insight_card(f"{top} is oil's strongest macro companion",
                 f"Correlation with WTI is {corr.iloc[0]:+.2f}; the US dollar index sits at "
                 f"{corr['USD_DXY']:+.2f}. Association, not causation.", "info")
    if brief:
        lvl = {"Accumulate / bullish tilt": "success", "Hold / neutral": "warning"}.get(brief["stance"], "danger")
        insight_card(f"Model stance: {brief['stance']}",
                     f"Damped-trend projection {brief['base_12m']:.0f} USD in 12 months vs "
                     f"{brief['last']:.0f} at {brief['as_of']}. Mechanical rule, not advice.", lvl)
    top_alert = build_alerts(snap)[0]
    insight_card(top_alert["title"], top_alert["detail"], top_alert["level"])

st.caption("⚠️ CrudeCortex provides statistical analysis. It is not a forecast, trading signal or investment advice.")

with st.expander("About the research behind the platform"):
    st.markdown(
        "Built on **MScFE 660 Risk Management — GWP1 (Group 14660)**: *Application of Probabilistic "
        "Graphical Models in Forecasting Crude Oil Prices* (after Alvi, 2018). Variables are collected "
        "from FRED, EIA and Yahoo Finance, cleaned (3×IQR winsorisation, no deletions, unavailable "
        "series never imputed), analysed for stylized facts and structured with an inferred-causality "
        "graph. GWP2 (Bayesian-network development) and GWP3 (interpretation) are future stages.")
    st.page_link("views/methodology.py", label="Methodology, limitations & documents →")

insight_panel(
    "Home",
    [("Mean monthly return", f"{desc['mean_pct']:+.2f}%", "oil rose about half a percent in a typical month"),
     ("Annualised volatility", f"{desc['ann_vol_pct']:.1f}%", "a typical year swings by about a third — 2–3× a stock index"),
     ("Excess kurtosis", f"{desc['excess_kurtosis']:.1f}", "far more extreme months than a bell curve allows")],
    ["Oil history is a story of regimes: the 2014–16 glut, the 2020 collapse, the 2022 energy crisis.",
     f"The US dollar is oil's strongest inverse companion ({corr['USD_DXY']:+.2f}).",
     "The simulation page turns these stylized facts (fat tails, volatility clustering) into model choices."],
    "This dashboard shows what is happening in oil markets right now and links to tools that estimate how "
    "risky an oil position could be. It explains uncertainty — it does not predict tomorrow's price.",
    "Research figures: core analytics on the sterilized monthly panel (3×IQR winsorisation + time "
    "interpolation). Live prices: Yahoo Finance chart API, 30-second cache; tickers are proxies for the "
    "academic series. Insight cards are generated from live computations, never hard-coded.")
