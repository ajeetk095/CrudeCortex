# CrudeCortex — User Guide

## 1. Run it
```bash
pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
```
Optional: `.streamlit/secrets.toml` for the contact form ([docs/CONTACT_SETUP.md](docs/CONTACT_SETUP.md)).

## 2. Finding your way
* **Sidebar** = navigation only, grouped: Overview · Analyse · Research · Resources.
* **Header** = logo, *Search pages* (type a page name), live status chip (WTI price or OFFLINE), 🔔 Alerts, 👤 Account.
* **Footer** = version, help, support, terms & privacy.
* Every page starts with a breadcrumb and title. Its own filters/parameters sit in a bordered panel at the top of
  the page — never in the sidebar.

## 3. Home (dashboard)
Monitor-only: live market pulse (auto-refreshing), research KPIs, last simulation of this session, shortcuts,
recent activity and generated insights. Run things from **Simulation**.

## 4. Simulation — step by step
1. **Choose data.** *Live market data* (Yahoo Finance) or the *bundled monthly dataset*; pick the instrument
   (WTI, Brent, XLE, NG) and look-back. The caption tells you whether you are on 🟢 LIVE or a 🟠 bundled snapshot.
   If the feed is down you get a warning and an automatic bundled fallback (start price = last bundled value).
2. **Monte-Carlo tab.** Pick a model (GARCH-t is the default), horizon, paths, drift and your futures position
   (side, contracts, capital, optional stop-loss / take-profit; 0 = off). Press **▶ Run simulation**.
3. **Read the results.** KPI rows (expected P&L, P(profit), VaR/ES 95 & 99, P(stop), P(wipe-out)), price fan,
   terminal-price and P&L histograms, 4-model comparison, calibrated parameters, plain-language summary.
   Download an HTML report or CSVs.
4. **PGM what-if tab.** Apply monthly % shocks to the WTI Markov-blanket factors (or the live USD move) and see the
   implied WTI scenario vs a no-shock baseline. Associations only — see the on-page reading guide.
5. **Model validation tab.** Re-fits each model on a rolling window and counts 1-day VaR breaches over the last
   120/250/500 days (Kupiec, independence, Basel zone). Prefer the model that passes.

**VaR** = loss not exceeded in X% of simulated outcomes. **ES** = average loss *beyond* VaR.

## 5. Other pages
| Page | Use |
|---|---|
| Forecasting & Insights | Holt vs linear scenario projections, walk-forward backtest, mechanical signals. Uses the bundled series (ends Dec 2024 — a banner says so) |
| Live Market | Oil-complex prices, freshness labels, history chart |
| Research pages | The GWP1 journey: problem → data → cleaning → EDA → stylized facts → PGM → causality (EDA has its own date-range filter) |
| Reports & Downloads | Datasets, latest simulation outputs, PDFs (filter by category / search) |
| Settings & Status | Auto-refresh interval, integration health, clear caches |
| Contact | Sends mail to the developer's Gmail; falls back to a mail link if not configured |

## 6. Accessibility
Keyboard-navigable widgets with visible focus rings, WCAG-AA contrast, breadcrumb landmarks, text alternatives
via captions, reduced-motion support, responsive layout from phone to desktop.

## 7. Limitations (please read)
* Models extrapolate history; they cannot foresee wars, OPEC decisions or supply shocks.
* Log-return simulation cannot produce negative prices.
* Yahoo quotes are delayed and are **proxies** (CL=F ≠ FRED WTISPLC; DX-Y.NYB ≠ DTWEXBGS).
* Stops/targets fill at the trigger price (no gap slippage).
* Not investment advice.

## 8. Troubleshooting
| Problem | Fix |
|---|---|
| "Live data unavailable" | Check internet/proxy; press ↻ Refresh; Settings → Integration status |
| Contact form disabled | Add `GMAIL_USER` / `GMAIL_APP_PASSWORD` secrets |
| Slow first load | Research dataset and models are cached after the first run |
