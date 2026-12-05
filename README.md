# 🧠🛢️ CrudeCortex

> **The brain behind the barrel.** Crude-oil research, **live-data simulation** and risk analytics, powered by probabilistic graphical models.

**MScFE 660 Risk Management — GWP1 (Group 14660) · WorldQuant University**
*Research: Application of Probabilistic Graphical Models in Forecasting Crude Oil Prices* (after Alvi, 2018 — [arXiv:1804.10869](https://arxiv.org/abs/1804.10869))

CrudeCortex 2.0 takes the GWP1 research platform and turns it into an operational workspace: monitor live
markets, **run your models on live data**, measure position risk (VaR / Expected Shortfall), validate the
models out-of-sample, and get in touch via a Gmail-integrated contact form.

> **Scope.** The research pages cover GWP1 (problem, data, stylized facts, inferred causality). GWP2/GWP3 are
> never claimed complete. Nothing here is investment advice.

---

## ✨ What's new in 2.0

| Area | Change |
|---|---|
| **Simulation (new)** | Monte-Carlo on **live Yahoo Finance data** with four models (GBM, Student-t, GARCH-t, filtered historical simulation), futures-position P&L with stop/target, VaR/ES, 4-model comparison, HTML/CSV export |
| **PGM what-if (new)** | Your inferred-causality Markov blanket (CPI_Energy, NonOPEC_Prod, USD_DXY) as a factor-shock scenario engine, anchored on live WTI |
| **Model validation (new)** | Rolling out-of-sample VaR back-test with Kupiec + Christoffersen tests and Basel traffic-light zones |
| **Contact → Gmail (new)** | Real SMTP delivery with validation, rate-limiting, header-injection protection, `Reply-To` — see [docs/CONTACT_SETUP.md](docs/CONTACT_SETUP.md) |
| **Home** | Rebuilt as a dashboard: hero, live market pulse, KPIs, feature cards, activity, dynamic insights. No controls |
| **Chrome** | Clean navigation-only sidebar (grouped), global header (search · status · alerts · account), full footer |
| **Design system** | One theme module: WCAG-AA colours, shared spacing/radius/shadow, visible keyboard focus, responsive grid |
| **Architecture** | Streamlit-free `crudecortex/` package + `ui/` + `views/`; one cached loader instead of 8 copies |
| **Resources** | Reports & Downloads, Settings & Status (integration health), Terms & Privacy |
| **Fixes** | Mangled page filenames (app wouldn't start); forecast live-anchor corrupted the monthly series; SciPy-1.17 Anderson–Darling break; inaccurate VIX note on the cleaning page; low-contrast palette; deprecated Streamlit args |

## 🧭 Navigation

| Section | Pages |
|---|---|
| Overview | 🏠 Home |
| Analyse | 🎲 Simulation · 🔮 Forecasting & Insights · 🛰️ Live Market |
| Research | 📖 Problem & Literature · 🗂️ Data Dictionary · 🧹 Data Cleaning · 📈 Exploratory Analysis · 📊 Stylized Facts & Risk · 🕸️ PGM Learning Centre · 🔗 Causality Explorer |
| Resources | 📑 Reports & Downloads · 🧪 Methodology & About · ✉️ Contact · ⚖️ Terms & Privacy · ⚙️ Settings & Status |

Every page follows the same pattern: **breadcrumb → title → page-level filters/parameters → content → results**.
Filters live on their page, never in the sidebar or header.

## 🚀 Quick start

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Open <http://localhost:8501>. Live data needs outbound HTTPS; **offline, the app says so and falls back to the
bundled monthly dataset — it never fabricates prices.**

Enable the contact form: [docs/CONTACT_SETUP.md](docs/CONTACT_SETUP.md). Terminal simulation:
`python scripts/simulate_live.py --ticker CL=F --model garch_t --days 21`.

## 🎲 Simulation models

| Model | Captures | Use it for |
|---|---|---|
| GBM (Gaussian) | nothing beyond mean/σ | benchmark — understates tails |
| Student-t i.i.d. | fat tails (kurtosis 13.4 in the GWP1 data) | quick realistic extremes |
| **GARCH(1,1)-t** | fat tails + volatility clustering | default; closest to the stylized facts |
| GARCH + FHS | clustering, empirical shocks | assumption-light cross-check |

Calibration is by maximum likelihood (variance targeting, SciPy SLSQP; verified to recover known parameters).
Drift defaults to **zero** (conservative for oil). Position P&L is path-dependent (stop/target fill at the trigger
level — no gap slippage, a stated simplification). **Known limitation:** log-return models cannot print negative
prices (WTI, April 2020).

## 🗂️ Repository layout

```text
CrudeCortex/
├── app.py                     # entry: page config, st.navigation, header/footer
├── crudecortex/               # Streamlit-free business logic (also used by notebooks & scripts)
│   ├── research/              #   analytics.py (cleaning, stats, PGM) · forecasting.py
│   ├── live/                  #   market.py (Yahoo/FRED) · alerts.py
│   ├── simulation/            #   models · engine · risk · backtest · pgm_scenario · datasets
│   ├── services/mailer.py     #   Gmail SMTP contact delivery
│   ├── config.py · reports.py
├── ui/                        # theme (design tokens), components, layout, charts, cached data, navigation
├── views/                     # the 16 pages
├── notebooks/                 # CrudeCortex_Research_Notebook.ipynb (refactored) + original
├── scripts/                   # collect_data · sterilize_data · reproduce_notebook · simulate_live
├── tests/                     # reproduction, simulation, mailer, market, pages (AppTest)
├── data/ · documents/ · assets/ · docs/ · .github/workflows/ci.yml
```

## 📊 Research ground truth (reproduced by `scripts/reproduce_notebook.py`)

180 monthly observations (2010-01 → 2024-12), 15 columns, 13 usable (NonOECD_Demand & US_Ref_Cap never retrieved — never imputed).
Mean monthly return +0.505% · σ 10.714% (37.1% annualised) · skew 1.0796 · excess kurtosis 13.379 · JB 1289.786 ·
VaR95/CVaR95 −12.99% / −22.86% · VaR99/CVaR99 −26.27% / −42.77% · Sharpe 0.1633 · max drawdown −84.96% ·
inferred-causality skeleton: 7 edges, WTI blanket {CPI_Energy, NonOPEC_Prod, USD_DXY}.

> **Data vintage.** The bundled research dataset ends **Dec 2024**. Live pages use current prices; research and
> Forecasting pages use the bundle and say so. Roll it forward with `scripts/collect_data.py` (needs FRED/EIA keys).

## 🔐 Configuration

| Variable | Purpose | Required |
|---|---|---|
| `GMAIL_USER`, `GMAIL_APP_PASSWORD` | Contact form delivery | for Contact page |
| `CONTACT_RECIPIENT` | Inbox that receives messages | optional (default = `GMAIL_USER`) |
| `CONTACT_SEND_ACK` | Auto-reply to visitors (off by default) | optional |
| `FRED_API_KEY`, `EIA_API_KEY` | `scripts/collect_data.py` only | optional |

Read from environment variables or `.streamlit/secrets.toml`. See `.env.example`.

## 🧪 Tests & quality

```bash
pip install -r requirements-dev.txt
python scripts/reproduce_notebook.py      # 15 research baselines
python -m pytest -q                       # reproduction · simulation · mailer · market · every page (AppTest)
ruff check . && bandit -q -r crudecortex ui views -ll
```
CI: `.github/workflows/ci.yml`. Docker: `make docker` (non-root, healthcheck, secrets via `--env-file`).

## 👨‍💻 Developer

**Ajeet Kumar** — Quantitative Finance & AI · [LinkedIn](https://www.linkedin.com/in/ajeek095/) · [GitHub](https://github.com/ajeetk095)

## 📄 License & credits

MIT (see `LICENSE`). Data: FRED, EIA, Yahoo Finance under their terms. Method after Alvi (2018).
