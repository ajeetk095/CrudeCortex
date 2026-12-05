"""Cached data loaders shared by every view (one definition, one cache)."""
from __future__ import annotations

import streamlit as st

from crudecortex.live.market import (MarketDataError, MarketSnapshot, fetch_close,
                                     fetch_fred_series, fetch_snapshot)
from crudecortex.research.analytics import ResearchData, get_all


@st.cache_data(show_spinner="Loading research dataset…")
def get_research() -> ResearchData:
    """The bundled, deterministic GWP1 dataset (cleaned + analysed once)."""
    return get_all()


@st.cache_data(ttl=30, show_spinner=False)
def get_snapshot() -> MarketSnapshot:
    """Latest quotes for the header / dashboard (30-second cache)."""
    return fetch_snapshot()


@st.cache_data(ttl=120, show_spinner=False)
def get_history(ticker: str, period: str = "2y", interval: str = "1d"):
    """Close-price history. Exceptions are NOT cached, so outages self-heal."""
    return fetch_close(ticker, period=period, interval=interval)


@st.cache_data(ttl=3600, show_spinner=False)
def get_fred(series_id: str):
    return fetch_fred_series(series_id)


def try_history(ticker: str, period: str = "2y", interval: str = "1d"):
    """(series | None, error | None) — never raises."""
    try:
        return get_history(ticker, period, interval), None
    except MarketDataError as exc:
        return None, str(exc)
    except Exception as exc:                              # noqa: BLE001
        return None, type(exc).__name__


def clear_live_caches() -> None:
    get_snapshot.clear()
    get_history.clear()
    get_fred.clear()


@st.cache_data(show_spinner=False)
def get_forecast_brief() -> dict | None:
    """Compact forecast summary for the dashboard (None if the model can't run)."""
    try:
        from crudecortex.research.forecasting import (HORIZONS, fit_forecasts,
                                                      investment_signals, prepare_series)
        s = prepare_series(get_research().sterilized)
        fr = fit_forecasts(s)
        book = investment_signals(s, fr)
        return {"stance": book.composite_stance, "score": book.composite_score,
                "last": float(s.iloc[-1]), "base_12m": float(fr.base[HORIZONS.index(12)]),
                "as_of": str(s.index[-1].date())}
    except Exception:                                     # noqa: BLE001
        return None
