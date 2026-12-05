"""Single registry of pages: drives the sidebar, global search, home cards and footer."""
from __future__ import annotations

from dataclasses import dataclass

import streamlit as st


@dataclass(frozen=True)
class PageDef:
    key: str
    path: str
    title: str
    icon: str
    section: str
    url: str
    desc: str = ""
    default: bool = False


PAGES: list[PageDef] = [
    PageDef("home", "views/home.py", "Home", "🏠", "Overview", "home",
            "Dashboard: live pulse, key metrics, insights and quick access.", True),
    PageDef("simulation", "views/simulation.py", "Simulation", "🎲", "Analyse", "simulation",
            "Run Monte-Carlo and PGM what-if simulations on live market data."),
    PageDef("forecasting", "views/forecasting.py", "Forecasting & Insights", "🔮", "Analyse",
            "forecasting-insights", "Scenario projections, backtests and mechanical signals."),
    PageDef("live", "views/live_market.py", "Live Market", "🛰️", "Analyse", "live-market",
            "Real-time-ish prices for the oil complex with freshness labels."),
    PageDef("problem", "views/problem_literature.py", "Problem & Literature", "📖", "Research",
            "problem-literature", "Research question and literature review."),
    PageDef("dictionary", "views/data_dictionary.py", "Data Dictionary", "🗂️", "Research",
            "data-dictionary", "Every variable, source, unit and availability status."),
    PageDef("cleaning", "views/data_cleaning.py", "Data Cleaning", "🧹", "Research",
            "data-cleaning", "Outliers, bad data and missing-value treatment."),
    PageDef("eda", "views/eda.py", "Exploratory Analysis", "📈", "Research",
            "exploratory-analysis", "Distributions, time series and multivariate structure."),
    PageDef("stylized", "views/stylized_facts.py", "Stylized Facts & Risk", "📊", "Research",
            "stylized-facts-risk", "Fat tails, volatility clustering, VaR / CVaR."),
    PageDef("pgm", "views/pgm_learning.py", "PGM Learning Centre", "🕸️", "Research",
            "pgm-learning", "Probabilistic graphical model theory."),
    PageDef("causality", "views/causality.py", "Causality Explorer", "🔗", "Research",
            "causality-explorer", "Inferred-causality graph, Markov blankets, pseudocode."),
    PageDef("reports", "views/reports.py", "Reports & Downloads", "📑", "Resources", "reports",
            "Datasets, model outputs and project documents."),
    PageDef("methodology", "views/methodology.py", "Methodology & About", "🧪", "Resources",
            "methodology-about", "Method, limitations, security and the developer."),
    PageDef("contact", "views/contact.py", "Contact", "✉️", "Resources", "contact",
            "Send a message — delivered straight to the developer's Gmail."),
    PageDef("legal", "views/legal.py", "Terms & Privacy", "⚖️", "Resources", "terms-privacy",
            "Terms of use, privacy and disclaimers."),
    PageDef("settings", "views/settings.py", "Settings & Status", "⚙️", "Resources", "settings",
            "Integration health, refresh preferences, cache controls."),
]
BY_KEY = {p.key: p for p in PAGES}


def build_navigation() -> tuple[dict, dict]:
    """Return (sectioned st.Page dict for st.navigation, key -> st.Page)."""
    objs, grouped = {}, {}
    for p in PAGES:
        pg = st.Page(p.path, title=p.title, icon=p.icon, url_path=p.url, default=p.default)
        objs[p.key] = pg
        grouped.setdefault(p.section, []).append(pg)
    return grouped, objs
