"""Simulation — run your models on live market data.

Page flow (same on every page):  header → configuration → run → results.

Tabs
----
1. Monte-Carlo (live)   calibrate a return model on live prices, simulate paths,
                         evaluate a futures position (VaR / ES / stop / target).
2. PGM what-if          the GWP1 Markov-blanket factor model, anchored on live WTI.
3. Model validation     rolling out-of-sample VaR back-test (Kupiec / Christoffersen).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from crudecortex.live.market import CONTRACT_BARRELS, SIMULATION_TICKERS, log_returns
from crudecortex.reports import build_simulation_report
from crudecortex.simulation import (MODEL_LABELS, Position, SimulationConfig, apply_position,
                                    run_simulation, summarise, validate_config)
from crudecortex.simulation.backtest import rolling_var_backtest
from crudecortex.simulation.datasets import PERIODS, resolve
from crudecortex.simulation.pgm_scenario import blanket_factors, fit_factor_model, simulate_scenario
from crudecortex.simulation.risk import validate_position
from ui import charts
from ui.components import (disclaimer, empty_state, filter_panel, kpi_row, log_activity,
                           page_header, section, show_chart, show_table, usd)
from ui.data import clear_live_caches, get_research, try_history, get_snapshot
from ui.live import live_strip
from ui.theme import ACCENT, GREEN, RED

page_header("Simulation",
            "Calibrate your models on live market data, simulate thousands of price paths and "
            "measure the risk of a position — then validate the model out-of-sample.",
            section="Analyse", icon="🎲")
disclaimer("Simulations show what a calibrated model implies, not what will happen. Log-return "
           "models cannot produce negative prices (WTI printed −$37.63 in April 2020).")
live_strip(("WTI", "BRENT", "VIX", "USD"))

rd = get_research()
tab_mc, tab_pgm, tab_val = st.tabs(["🎲 Monte-Carlo (live data)", "🕸️ PGM what-if (your model)",
                                    "✅ Model validation"])


# ====================================================================== helpers
def _data_picker(prefix: str, allow_bundled: bool = True):
    """Source / instrument / look-back controls (outside any form so labels adapt)."""
    c1, c2, c3, c4 = st.columns([2.2, 2.2, 1.4, 1.2], vertical_alignment="bottom")
    sources = ["Live market data (Yahoo Finance)"] + (["Bundled research dataset (monthly)"]
                                                      if allow_bundled else [])
    source = c1.selectbox("Data source", sources, key=f"{prefix}_source")
    name = c2.selectbox("Instrument", list(SIMULATION_TICKERS), key=f"{prefix}_ticker")
    lookback = c3.selectbox("Look-back", list(PERIODS), index=2, key=f"{prefix}_period",
                            help="History used to calibrate the model.")
    if c4.button("↻ Refresh", key=f"{prefix}_refresh", help="Clear caches and re-download."):
        clear_live_caches()
        st.rerun()
    ticker = SIMULATION_TICKERS[name]
    prefer_live = source.startswith("Live")
    live_s, err = (try_history(ticker, PERIODS[lookback]) if prefer_live else (None, None))
    data, warn = resolve(ticker, live_s, err, rd.sterilized, prefer_live)
    if warn:
        st.warning(warn, icon="📡")
    if data is None:
        empty_state(f"No data available for {name}.",
                    hint="Live data is required for this instrument — check your connection and retry.")
        return None
    badge = "🟢 LIVE" if data.live else "🟠 BUNDLED SNAPSHOT"
    st.caption(f"**{badge}** · {data.note} · last observation {data.last_date}")
    return data


# ====================================================================== TAB 1
with tab_mc:
    section("1 · Data & model", "Choose what to calibrate on. Live data re-downloads every two minutes.")
    data = _data_picker("mc")

    if data is not None:
        ppy_note = data.step_name
        with st.form("mc_form"):
            with filter_panel("Model & scenario"):
                m1, m2, m3, m4 = st.columns(4)
                model_key = m1.selectbox("Return model", list(MODEL_LABELS),
                                         format_func=MODEL_LABELS.get, index=2,
                                         help="GARCH-t captures volatility clustering and fat tails "
                                              "(the GWP1 stylized facts).")
                n_steps = m2.number_input(f"Horizon ({ppy_note})", 1, 504,
                                          value=21 if data.ppy == 252 else 6, step=1)
                n_paths = m3.select_slider("Simulated paths", [1000, 2000, 5000, 10000, 20000], value=5000)
                drift_mode = m4.selectbox("Drift assumption", ["Zero drift (martingale)",
                                                               "Historical mean", "Custom annual drift"],
                                          help="Zero drift is the conservative default for oil.")
                d1, d2, d3 = st.columns(3)
                custom_drift = d1.number_input("Custom annual drift (%)", -80.0, 80.0, 0.0, 1.0,
                                               help="Only used with 'Custom annual drift'.") / 100
                s0 = d2.number_input("Start price (USD)", min_value=0.01,
                                     value=round(data.last_price, 2), step=0.5,
                                     key=f"s0_{data.ticker}_{data.last_date}",
                                     help="Defaults to the latest close of the selected series.")
                seed = d3.number_input("Random seed", 0, 2**31 - 1, 42, help="Same seed → same paths.")

            with filter_panel("Position & risk controls", "💼"):
                p1, p2, p3, p4 = st.columns(4)
                side = p1.radio("Side", ["Long", "Short"], horizontal=True)
                contracts = p2.number_input("Contracts", 1, 10_000, 1,
                                            help="1 contract = 1,000 barrels (CL / BZ).")
                capital = p3.number_input("Capital allocated (USD)", 1_000, 100_000_000, 20_000, 1_000)
                commission = p4.number_input("Commission / contract (USD, round-trip)", 0.0, 100.0, 4.0, 0.5)
                q1, q2, q3 = st.columns(3)
                sl_pct = q1.number_input("Stop-loss (% adverse move, 0 = none)", 0.0, 99.0, 0.0, 1.0) / 100
                tp_pct = q2.number_input("Take-profit (% favourable move, 0 = none)", 0.0, 500.0, 0.0, 1.0) / 100
                compare_all = q3.checkbox("Compare all four models", value=True,
                                          help="Runs every model on the same data and seed.")
            submitted = st.form_submit_button("▶ Run simulation", type="primary")

        if submitted:
            annual_drift = {"Zero drift (martingale)": 0.0, "Historical mean": None,
                            "Custom annual drift": custom_drift}[drift_mode]
            cfg = SimulationConfig(model=model_key, s0=float(s0), n_steps=int(n_steps),
                                   n_paths=int(n_paths), annual_drift=annual_drift,
                                   seed=int(seed), ppy=data.ppy)
            pos = Position(side=1 if side == "Long" else -1, contracts=int(contracts),
                           contract_size=float(CONTRACT_BARRELS.get(data.ticker, 1000)),
                           capital=float(capital),
                           stop_loss_pct=sl_pct or None, take_profit_pct=tp_pct or None,
                           commission_per_contract=float(commission))
            errors = validate_config(cfg, len(data.returns)) + validate_position(pos, cfg.s0)
            if errors:
                st.error("Please fix the following before running:\n\n" + "\n".join(f"- {e}" for e in errors))
            else:
                try:
                    with st.status("Running simulation…", expanded=True) as status:
                        st.write("① Calibrating the model on the selected series")
                        bar = st.progress(0.0, text="Simulating paths")
                        res = run_simulation(data.returns, cfg, progress=lambda f: bar.progress(min(f, 1.0)))
                        st.write("② Evaluating the position on every path")
                        ex = apply_position(res.paths, pos)
                        sm = summarise(ex["pnl"], ex, pos.capital)
                        comparison = None
                        if compare_all:
                            st.write("③ Running the other models for comparison")
                            rows = []
                            for k in MODEL_LABELS:
                                r_k = res if k == model_key else run_simulation(
                                    data.returns, SimulationConfig(**{**cfg.__dict__, "model": k,
                                                                      "n_paths": min(cfg.n_paths, 5000)}))
                                e_k = apply_position(r_k.paths, pos)
                                s_k = summarise(e_k["pnl"], e_k, pos.capital)
                                rows.append({"Model": MODEL_LABELS[k], "Expected P&L": s_k["expected_pnl"],
                                             "VaR 95%": s_k["VaR95"], "ES 95%": s_k["ES95"],
                                             "VaR 99%": s_k["VaR99"], "P(profit)": s_k["p_profit"],
                                             "5th-pct terminal": float(np.percentile(r_k.terminal, 5)),
                                             "95th-pct terminal": float(np.percentile(r_k.terminal, 95))})
                            comparison = pd.DataFrame(rows)
                        status.update(label="Simulation complete ✔", state="complete", expanded=False)
                    rng = np.random.default_rng(cfg.seed)
                    pick = rng.choice(res.paths.shape[0], size=min(40, res.paths.shape[0]), replace=False)
                    st.session_state["sim"] = {
                        "cfg": cfg, "pos": pos, "data_note": data.note, "ticker": data.ticker,
                        "step_name": data.step_name, "live": data.live, "label": res.model_label,
                        "params": res.params, "warnings": res.warnings, "n_obs": res.n_obs_calibration,
                        "fan": res.percentile_fan(), "sample": res.paths[pick], "terminal": res.terminal,
                        "pnl": ex["pnl"], "summary": sm, "comparison": comparison,
                    }
                    log_activity("simulation", f"{res.model_label} · {data.ticker} · {cfg.n_steps} "
                                               f"{data.step_name} · {cfg.n_paths:,} paths")
                except Exception as exc:                          # noqa: BLE001
                    st.error(f"The simulation could not be completed: {exc}")

    # ------------------------------------------------------------------ results
    section("2 · Results")
    sim = st.session_state.get("sim")
    if not sim:
        empty_state("No simulation has been run in this session yet.", "🎲",
                    "Set your parameters above and press “Run simulation”.")
    else:
        cfg, pos, sm = sim["cfg"], sim["pos"], sim["summary"]
        notional = pos.barrels * cfg.s0
        st.caption(f"**{sim['label']}** · {sim['ticker']} · {cfg.n_paths:,} paths × {cfg.n_steps} "
                   f"{sim['step_name']} · {'live' if sim['live'] else 'bundled snapshot'} calibration on "
                   f"{sim['n_obs']:,} returns · {'Long' if pos.side == 1 else 'Short'} {pos.contracts} "
                   f"contract(s) ≈ {usd(notional)} notional")
        for w in sim["warnings"]:
            st.warning(w)
        kpi_row([("Expected P&L", usd(sm["expected_pnl"]), f"{sm['return_on_capital']:+.1%} of capital"),
                 ("Probability of profit", f"{sm['p_profit']:.1%}", None),
                 ("VaR 95%", usd(sm["VaR95"]), f"{sm['VaR95_pct_capital']:.0%} of capital",
                  "Loss not exceeded in 95% of paths."),
                 ("Expected shortfall 95%", usd(sm["ES95"]), None, "Average loss in the worst 5% of paths."),
                 ("95th-pct max drawdown", usd(sm["max_dd_p95"]), None)])
        kpi_row([("VaR 99%", usd(sm["VaR99"])), ("ES 99%", usd(sm["ES99"])),
                 ("P(stop hit)", f"{sm['p_stop']:.1%}"), ("P(target hit)", f"{sm['p_target']:.1%}"),
                 ("P(account wiped out)", f"{sm['p_ruin']:.2%}", None, "Equity ≤ 0 at any time.")])

        sl_lvl = cfg.s0 * (1 - pos.side * pos.stop_loss_pct) if pos.stop_loss_pct else None
        tp_lvl = cfg.s0 * (1 + pos.side * pos.take_profit_pct) if pos.take_profit_pct else None
        fig_fan = charts.fan_chart(sim["fan"], sim["sample"], cfg.s0,
                                   x_label=f"{sim['step_name'].capitalize()} ahead",
                                   stop_level=sl_lvl, target_level=tp_lvl,
                                   title=f"{sim['ticker']} simulated price fan — {sim['label']}")
        show_chart(fig_fan)
        col_a, col_b = st.columns(2)
        pct = np.percentile(sim["terminal"], [5, 50, 95])
        fig_term = charts.histogram(sim["terminal"], "Terminal price distribution", "Price (USD)",
                                    [(cfg.s0, "start", "#5B6470"), (pct[0], "5th pct", RED),
                                     (pct[2], "95th pct", GREEN)])
        fig_pnl = charts.histogram(sim["pnl"], "Position P&L distribution", "P&L (USD)",
                                   [(0, "break-even", "#5B6470"), (-sm["VaR95"], "−VaR95", RED),
                                    (-sm["ES95"], "−ES95", "#7B1FA2")], color=ACCENT)
        with col_a:
            show_chart(fig_term)
        with col_b:
            show_chart(fig_pnl)

        if sim.get("comparison") is not None:
            st.markdown("### Model comparison (same data, same position)")
            comp = sim["comparison"]
            show_table(comp.style.format({
                "Expected P&L": "${:,.0f}", "VaR 95%": "${:,.0f}", "ES 95%": "${:,.0f}",
                "VaR 99%": "${:,.0f}", "P(profit)": "{:.1%}",
                "5th-pct terminal": "${:,.2f}", "95th-pct terminal": "${:,.2f}"}), hide_index=True)
            st.caption("If the models disagree materially on VaR, model risk is high — "
                       "prefer the model that passes the validation tab.")
        with st.expander("🔧 Calibrated parameters"):
            prm = pd.DataFrame({"Parameter": list(sim["params"]),
                                "Value": [f"{v:.4f}" if isinstance(v, float) else v
                                          for v in sim["params"].values()]})
            show_table(prm, hide_index=True)

        # ---- plain-language reading (dynamic)
        direction = "gain" if sm["expected_pnl"] > 0 else "lose"
        st.info(f"**In plain words.** Across {cfg.n_paths:,} simulated futures, this "
                f"{'long' if pos.side == 1 else 'short'} position would on average {direction} "
                f"{usd(abs(sm['expected_pnl']))} over {cfg.n_steps} {sim['step_name']} and finish in profit "
                f"{sm['p_profit']:.0%} of the time. In the worst 5% of cases the loss is at least "
                f"{usd(sm['VaR95'])}, and averages {usd(sm['ES95'])} once you're in that tail.")

        # ---- downloads
        fan_rows = [{"step": i, **{c: f"{v:,.2f}" for c, v in row.items()}}
                    for i, row in enumerate(sim["fan"].to_dict("records"))]
        report = build_simulation_report(
            title=f"{sim['ticker']} simulation — {sim['label']}",
            config={"Model": sim["label"], "Start price": f"{cfg.s0:,.2f}", "Horizon": f"{cfg.n_steps} {sim['step_name']}",
                    "Paths": f"{cfg.n_paths:,}", "Seed": cfg.seed,
                    "Drift (annual)": "historical mean" if cfg.annual_drift is None else f"{cfg.annual_drift:.1%}"},
            position={"Side": "Long" if pos.side == 1 else "Short", "Contracts": pos.contracts,
                      "Notional": usd(notional), "Capital": usd(pos.capital),
                      "Stop-loss": f"{pos.stop_loss_pct:.0%}" if pos.stop_loss_pct else "none",
                      "Take-profit": f"{pos.take_profit_pct:.0%}" if pos.take_profit_pct else "none"},
            summary=sm, params=sim["params"], data_note=sim["data_note"], fan_rows=fan_rows[::max(1, len(fan_rows) // 12)],
            figures_html=[fig_fan.to_html(full_html=False, include_plotlyjs="cdn"),
                          fig_pnl.to_html(full_html=False, include_plotlyjs=False)],
            warnings=sim["warnings"])
        st.session_state["last_report_html"] = report
        d1, d2, d3 = st.columns(3)
        d1.download_button("⬇️ Report (HTML)", report.encode("utf-8"), "crudecortex_simulation_report.html",
                           "text/html", type="primary")
        d2.download_button("⬇️ Price fan (CSV)", sim["fan"].to_csv(index_label="step").encode(),
                           "simulation_fan.csv", "text/csv")
        d3.download_button("⬇️ Risk summary (CSV)",
                           pd.Series(sm, name="value").to_csv(index_label="metric").encode(),
                           "simulation_summary.csv", "text/csv")


# ====================================================================== TAB 2
with tab_pgm:
    section("PGM factor what-if",
            "Your GWP1 inferred-causality result, turned into a scenario engine: the Markov blanket of WTI "
            "(statistically conditioning set) drives expected monthly returns; residuals are bootstrapped.")
    st.warning("**Reading guide.** These are statistical associations on monthly data, not proven causation. "
               "`CPI_Energy` partly *reflects* oil prices (gasoline is in the index), so treat its shock as "
               "an output of the energy market, not an independent lever.", icon="🧭")

    @st.cache_data(show_spinner="Fitting the factor model…")
    def _fit():
        fac = blanket_factors(rd.sterilized)
        return fac, fit_factor_model(rd.sterilized, fac)

    try:
        factors, fm = _fit()
    except Exception as exc:                                      # noqa: BLE001
        st.error(f"Could not fit the factor model: {exc}")
        fm = None

    if fm is not None:
        m1, m2, m3 = st.columns(3)
        m1.metric("Factors (Markov blanket)", ", ".join(fm.factors))
        m2.metric("R² / adj. R²", f"{fm.r2:.2f} / {fm.adj_r2:.2f}",
                  help="Share of monthly WTI return variance explained by the blanket.")
        m3.metric("Residual σ (monthly)", f"{fm.resid_sigma:.1%}")
        with st.expander("Factor loadings (OLS)"):
            tbl = fm.table()
            show_table(tbl.style.format({"β (elasticity)": "{:.3f}", "Std error": "{:.3f}", "t-stat": "{:.2f}",
                                         "p-value": "{:.4f}", "1σ monthly move": "{:.2%}"}), hide_index=True)

        snap = get_snapshot()
        wti_q, usd_q = snap.get("WTI"), snap.get("USD")
        live_ok = bool(wti_q and wti_q.ok)
        anchor_default = float(wti_q.last) if live_ok else float(rd.sterilized["WTI_Spot"].iloc[-1])
        anchor_note = (f"Live CL=F close {anchor_default:,.2f} ({wti_q.obs_time}) — a *proxy* for spot."
                       if live_ok else f"Last bundled WTI_Spot value {anchor_default:,.2f} (live feed offline).")
        st.caption("Anchor: " + anchor_note)

        with st.form("pgm_form"):
            with filter_panel("Scenario"):
                a1, a2, a3, a4 = st.columns(4)
                s0_p = a1.number_input("Anchor price (USD)", 1.0, 500.0, round(anchor_default, 2), 0.5,
                                       key=f"pgm_s0_{round(anchor_default, 2)}")
                months = a2.slider("Horizon (months)", 1, 24, 6)
                paths_p = a3.select_slider("Paths", [1000, 2000, 5000, 10000], value=5000)
                use_intercept = a4.checkbox("Include unexplained drift (intercept)", value=False,
                                            help="Off = a zero-shock scenario is neutral.")
                st.markdown("**Monthly % shock applied to each factor** (held constant each month)")
                sc = st.columns(len(fm.factors))
                shocks = {}
                for c, f in zip(sc, fm.factors):
                    one_sigma = fm.factor_sigma[f] * 100
                    shocks[f] = c.slider(f"{f} (1σ ≈ {one_sigma:.1f}%)", -10.0, 10.0, 0.0, 0.25,
                                         format="%+.2f%%")
                use_live_usd = False
                if "USD_DXY" in fm.factors:
                    use_live_usd = st.checkbox("Use the live 1-month US-dollar move (DX-Y.NYB proxy) as the "
                                               "USD_DXY shock", value=False, disabled=not (usd_q and usd_q.ok))
            go_pgm = st.form_submit_button("▶ Run what-if", type="primary")

        if go_pgm:
            if use_live_usd and usd_q and usd_q.ok:
                hist = snap.history.get("USD")
                if hist is not None and len(hist) > 5:
                    shocks["USD_DXY"] = float((hist.iloc[-1] / hist.iloc[0] - 1) * 100)
                    st.info(f"USD_DXY shock set to the live {len(hist)}-session DX-Y.NYB move: "
                            f"{shocks['USD_DXY']:+.2f}% per month (proxy — different definition from "
                            "FRED DTWEXBGS).")
            try:
                with st.spinner("Simulating scenario paths…"):
                    out = simulate_scenario(fm, float(s0_p), shocks, months, int(paths_p), seed=42,
                                            include_intercept=use_intercept)
                st.session_state["pgm"] = {"out": out, "s0": float(s0_p), "months": months,
                                           "shocks": shocks, "fm_factors": fm.factors}
                log_activity("what-if", f"PGM what-if · {months} months · shocks "
                                        + ", ".join(f"{k} {v:+.1f}%" for k, v in shocks.items() if v))
            except Exception as exc:                              # noqa: BLE001
                st.error(f"Scenario failed: {exc}")

        section("Results")
        pg = st.session_state.get("pgm")
        if not pg:
            empty_state("Set factor shocks above and press “Run what-if”.", "🕸️")
        else:
            out, s0_r = pg["out"], pg["s0"]
            term, base = out["paths"][:, -1], out["base_paths"][:, -1]
            kpi_row([("Implied monthly WTI move", f"{out['monthly_expected_pct']:+.2f}%"),
                     ("Scenario median", usd(float(np.median(term)), 2),
                      f"{(np.median(term) / s0_r - 1):+.1%} vs anchor"),
                     ("Baseline median", usd(float(np.median(base)), 2), "no factor shock"),
                     ("P(price > anchor)", f"{(term > s0_r).mean():.1%}", f"baseline {(base > s0_r).mean():.1%}")])
            fan_s = pd.DataFrame(np.percentile(out["paths"], [5, 25, 50, 75, 95], axis=0).T,
                                 columns=["p5", "p25", "p50", "p75", "p95"])
            fig = charts.fan_chart(fan_s, out["paths"][:30], s0_r, x_label="Months ahead",
                                   title="WTI under the factor-shock scenario")
            show_chart(fig)
            contrib = [out["contributions"][f] * 100 for f in pg["fm_factors"]]
            show_chart(charts.contribution_bar(pg["fm_factors"], [float(np.expm1(c / 100) * 100) for c in contrib],
                                               "What drives the scenario"))
            st.caption("Bars show each factor's share of the expected monthly move. The model's "
                       "residual σ is unchanged, so uncertainty stays wide — factors shift the centre, "
                       "not the width.")
            st.download_button("⬇️ Scenario fan (CSV)", fan_s.to_csv(index_label="month").encode(),
                               "pgm_whatif_fan.csv", "text/csv")


# ====================================================================== TAB 3
with tab_val:
    section("Out-of-sample VaR validation",
            "Would the model have warned you? Re-fit on a rolling window, forecast the next day's VaR, "
            "and count how often reality breached it.")
    c1, c2, c3 = st.columns([2.5, 1.5, 1.5])
    v_name = c1.selectbox("Instrument", list(SIMULATION_TICKERS), key="val_ticker")
    v_ticker = SIMULATION_TICKERS[v_name]
    conf = c2.selectbox("Confidence level", ["99%", "95%"])
    alpha = 0.01 if conf == "99%" else 0.05
    test_obs = c3.select_slider("Test days", [120, 250, 500], value=250)
    v_models = st.multiselect("Models to validate", list(MODEL_LABELS), default=list(MODEL_LABELS),
                              format_func=MODEL_LABELS.get)
    run_val = st.button("▶ Run validation", type="primary")

    if run_val:
        series, err = try_history(v_ticker, "5y")
        if series is None or len(series) < 500 + test_obs:
            st.error("This test needs live **daily** data "
                     f"(≥ {500 + test_obs} observations). " + (f"Provider error: {err}" if err else
                                                                  "Not enough history was returned."))
        elif not v_models:
            st.error("Pick at least one model.")
        else:
            rets = log_returns(series)
            results = []
            with st.status("Back-testing…", expanded=True) as status:
                bar = st.progress(0.0)
                for i, k in enumerate(v_models):
                    st.write(f"Validating {MODEL_LABELS[k]}")
                    results.append(rolling_var_backtest(
                        rets, k, alpha=alpha, train_window=500, test_obs=int(test_obs),
                        refit_every=10, progress=None))
                    bar.progress((i + 1) / len(v_models))
                status.update(label="Validation complete ✔", state="complete", expanded=False)
            st.session_state["val"] = {"results": results, "alpha": alpha, "ticker": v_ticker,
                                       "end": str(rets.index[-1].date())}
            log_activity("validation", f"VaR back-test · {v_ticker} · {conf} · {len(results)} models")

    val = st.session_state.get("val")
    if not val:
        empty_state("Run the validation to see how each model's VaR held up on recent live data.", "✅")
    else:
        res = val["results"]
        st.caption(f"{val['ticker']} · data to {val['end']} · expected exceedance rate {val['alpha']:.0%}")
        tbl = pd.DataFrame([{
            "Model": r["label"], "Test days": r["n_obs"], "Expected breaches": round(r["expected_exceed"], 1),
            "Actual breaches": r["n_exceed"], "Breach rate": r["exceed_rate"],
            "Kupiec p": r["kupiec_p"], "Independence p": r["christoffersen_p"],
            "Basel zone": r["zone"], "Verdict": "✅ adequate" if r["pass"] else "❌ mis-calibrated"} for r in res])
        show_table(tbl.style.format({"Breach rate": "{:.1%}", "Kupiec p": "{:.3f}", "Independence p": "{:.3f}"}),
                   hide_index=True)
        best = min(res, key=lambda r: abs(r["n_exceed"] - r["expected_exceed"]))
        st.success(f"Closest to the expected breach count: **{best['label']}** "
                   f"({best['n_exceed']} vs {best['expected_exceed']:.1f} expected).")
        pick = st.selectbox("Inspect model", [r["label"] for r in res])
        chosen = next(r for r in res if r["label"] == pick)
        show_chart(charts.var_backtest_chart(chosen["frame"], pick, val["alpha"]))
        st.caption("Kupiec tests whether the breach *rate* matches the target; the independence test checks "
                   "that breaches don't cluster. p < 0.05 means the model is statistically mis-calibrated. "
                   "Basel zones apply to 99% VaR over ~250 days.")
