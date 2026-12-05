"""Turn raw prices (live or bundled) into calibration-ready return series."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from crudecortex.live.market import log_returns, periods_per_year

#: live ticker -> column in the bundled monthly research dataset
BUNDLED_MAP = {"CL=F": "WTI_Futures", "BZ=F": "Brent"}
PERIODS = {"6 months": "6mo", "1 year": "1y", "2 years": "2y", "5 years": "5y"}


@dataclass
class SimData:
    ticker: str
    prices: pd.Series
    returns: pd.Series
    ppy: int
    live: bool
    note: str

    @property
    def last_price(self) -> float:
        return float(self.prices.iloc[-1])

    @property
    def last_date(self) -> str:
        return str(self.prices.index[-1].date())

    @property
    def step_name(self) -> str:
        return {252: "trading days", 52: "weeks", 12: "months"}.get(self.ppy, "periods")


def from_prices(ticker: str, prices: pd.Series, live: bool, note: str) -> SimData:
    prices = prices[prices > 0].dropna()
    return SimData(ticker, prices, log_returns(prices), periods_per_year(prices.index), live, note)


def from_bundled(sterilized: pd.DataFrame, ticker: str) -> SimData | None:
    col = BUNDLED_MAP.get(ticker)
    if col is None or col not in sterilized.columns:
        return None
    s = sterilized[col].dropna()
    s.index = pd.to_datetime(s.index)
    return from_prices(ticker, s, live=False,
                       note=f"Bundled monthly research series '{col}' (2010-01 → 2024-12). "
                            "Start price is the LAST BUNDLED value, not a live quote.")


def resolve(ticker: str, live_prices: pd.Series | None, live_error: str | None,
            sterilized: pd.DataFrame, prefer_live: bool = True) -> tuple[SimData | None, str | None]:
    """Pick live data when available, else the bundled fallback. Returns
    (SimData | None, warning | None). Never fabricates data."""
    if prefer_live and live_prices is not None and len(live_prices) >= 100:
        return from_prices(ticker, live_prices, True,
                           f"Live daily closes from Yahoo Finance ({ticker}), "
                           f"{len(live_prices)} observations to {live_prices.index[-1].date()}."), None
    warning = None
    if prefer_live:
        why = live_error or "too few live observations"
        warning = (f"Live data for {ticker} is unavailable ({why}). Falling back to the bundled "
                   "monthly research dataset — results are NOT based on current prices.")
    return from_bundled(sterilized, ticker), warning
