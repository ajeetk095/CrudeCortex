"""Live market-data access (Yahoo Finance chart API, yfinance fallback, FRED CSV).

Design rules
------------
* Pure functions, no Streamlit — caching is applied in ``ui/data.py``.
* Short timeouts + retries; every failure degrades gracefully.
* **No fabricated data.** If a provider is unreachable the caller receives an
  explicit ``status="OFFLINE"`` object and decides what to show.
* Live tickers are *proxies* (CL=F ≠ FRED WTISPLC) and are labelled as such.
"""
from __future__ import annotations

import datetime as dt
import io
import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import requests

log = logging.getLogger(__name__)

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
HEADERS = {"User-Agent": "Mozilla/5.0 (CrudeCortex research app)"}
TIMEOUT = 5

#: key -> (label, ticker, role)
INSTRUMENTS: dict[str, tuple[str, str, str]] = {
    "WTI": ("WTI crude futures", "CL=F", "Proxy for WTI_Spot"),
    "BRENT": ("Brent crude futures", "BZ=F", "Global benchmark"),
    "VIX": ("CBOE VIX", "^VIX", "Equity-vol risk gauge"),
    "SPX": ("S&P 500", "^GSPC", "Risk appetite"),
    "USD": ("US dollar index (ICE)", "DX-Y.NYB", "Proxy for USD_DXY"),
    "NG": ("US natural gas futures", "NG=F", "Energy complex"),
    "XLE": ("Energy Select Sector SPDR", "XLE", "Energy equities"),
}
SIMULATION_TICKERS = {"WTI crude (CL=F)": "CL=F", "Brent crude (BZ=F)": "BZ=F",
                      "Energy equities (XLE)": "XLE", "Natural gas (NG=F)": "NG=F"}
CONTRACT_BARRELS = {"CL=F": 1000, "BZ=F": 1000}   # NYMEX/ICE standard contract size


class MarketDataError(RuntimeError):
    """Raised when a provider returns nothing usable."""


# ---------------------------------------------------------------- parsing
def parse_yahoo_chart(payload: dict) -> pd.Series:
    """Parse a Yahoo ``v8/finance/chart`` JSON payload into a close-price Series."""
    try:
        res = payload["chart"]["result"][0]
        ts = res["timestamp"]
        close = res["indicators"]["quote"][0]["close"]
    except (KeyError, IndexError, TypeError) as exc:
        err = (payload.get("chart") or {}).get("error") if isinstance(payload, dict) else None
        raise MarketDataError(f"unexpected Yahoo payload: {err or exc}") from exc
    tz = (res.get("meta") or {}).get("exchangeTimezoneName")
    idx = pd.to_datetime(pd.Series(ts), unit="s", utc=True)
    if tz:
        try:
            idx = idx.dt.tz_convert(tz)
        except Exception:
            pass
    s = pd.Series(close, index=pd.DatetimeIndex(idx.dt.tz_localize(None)), dtype="float64")
    s = s.dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if s.empty:
        raise MarketDataError("provider returned no price rows")
    return s


def _yahoo_direct(ticker: str, period: str, interval: str) -> pd.Series:
    r = requests.get(YAHOO_CHART.format(ticker=requests.utils.quote(ticker, safe="")),
                     params={"range": period, "interval": interval, "includePrePost": "false"},
                     headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return parse_yahoo_chart(r.json())


def _yahoo_yfinance(ticker: str, period: str, interval: str) -> pd.Series:
    import yfinance as yf   # optional dependency
    h = yf.download(ticker, period=period, interval=interval, progress=False,
                    auto_adjust=True, timeout=TIMEOUT)
    if h is None or h.empty:
        raise MarketDataError("yfinance returned no rows")
    close = h["Close"]
    if isinstance(close, pd.DataFrame):      # multi-index columns in newer yfinance
        close = close.iloc[:, 0]
    close = close.dropna().astype("float64")
    close.index = pd.DatetimeIndex(pd.to_datetime(close.index)).tz_localize(None)
    if close.empty:
        raise MarketDataError("yfinance returned only NaNs")
    return close


def fetch_close(ticker: str, period: str = "2y", interval: str = "1d",
                fast: bool = False) -> pd.Series:
    """Close-price history. Tries the Yahoo chart API, then yfinance
    (``fast=True`` skips the fallback so UI chrome never stalls on outages)."""
    errors = []
    for fn in ((_yahoo_direct,) if fast else (_yahoo_direct, _yahoo_yfinance)):
        try:
            s = fn(ticker, period, interval)
            if interval in ("1d", "5d", "1wk", "1mo"):      # bars stamped at open → date
                s.index = s.index.normalize()
                s = s[~s.index.duplicated(keep="last")]
            return s
        except Exception as exc:                   # noqa: BLE001 - provider chain
            errors.append(f"{fn.__name__}: {type(exc).__name__}")
            log.info("market fetch %s failed via %s: %s", ticker, fn.__name__, exc)
    raise MarketDataError(f"{ticker}: all providers failed ({'; '.join(errors)})")


def fetch_fred_series(series_id: str) -> pd.Series:
    """Key-less FRED CSV download (``fredgraph.csv``) — monthly/daily macro."""
    r = requests.get(FRED_CSV, params={"id": series_id}, headers=HEADERS, timeout=TIMEOUT * 2)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    s = pd.to_numeric(df["value"], errors="coerce").set_axis(df["date"]).dropna()
    if s.empty:
        raise MarketDataError(f"FRED {series_id}: empty")
    return s.astype("float64")


# ---------------------------------------------------------------- snapshot
@dataclass
class Quote:
    key: str
    label: str
    ticker: str
    role: str
    last: float | None = None
    prev: float | None = None
    obs_time: str | None = None
    error: str | None = None

    @property
    def change_pct(self) -> float | None:
        if self.last is None or not self.prev:
            return None
        return (self.last / self.prev - 1) * 100

    @property
    def ok(self) -> bool:
        return self.last is not None


@dataclass
class MarketSnapshot:
    quotes: dict[str, Quote]
    retrieved_at: str
    history: dict[str, pd.Series] = field(default_factory=dict)

    @property
    def status(self) -> str:
        n_ok = sum(q.ok for q in self.quotes.values())
        if n_ok == 0:
            return "OFFLINE"
        return "DELAYED" if n_ok == len(self.quotes) else "PARTIAL"

    def get(self, key: str) -> Quote | None:
        return self.quotes.get(key)


def utc_now_str() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def fetch_snapshot(keys: list[str] | None = None) -> MarketSnapshot:
    """Latest close + previous close for each instrument; per-ticker isolation."""
    keys = keys or list(INSTRUMENTS)
    quotes: dict[str, Quote] = {}
    history: dict[str, pd.Series] = {}
    consecutive_fail = 0
    for k in keys:
        label, tkr, role = INSTRUMENTS[k]
        q = Quote(k, label, tkr, role)
        if consecutive_fail >= 2:           # provider is down — don't stall the UI
            q.error = "skipped (provider unreachable)"
        else:
            try:
                s = fetch_close(tkr, period="1mo", interval="1d", fast=True)
                q.last = float(s.iloc[-1])
                q.prev = float(s.iloc[-2]) if len(s) > 1 else None
                q.obs_time = str(s.index[-1].date())
                history[k] = s
                consecutive_fail = 0
            except Exception as exc:                # noqa: BLE001
                q.error = type(exc).__name__
                consecutive_fail += 1
        quotes[k] = q
    return MarketSnapshot(quotes, utc_now_str(), history)


# ---------------------------------------------------------------- returns
def log_returns(prices: pd.Series) -> pd.Series:
    """Daily/monthly log returns; drops non-positive prices (cannot be logged)."""
    p = prices[prices > 0].astype("float64")
    return np.log(p).diff().dropna()


def periods_per_year(index: pd.DatetimeIndex) -> int:
    """Infer 252 (daily) / 52 (weekly) / 12 (monthly) from median spacing."""
    if len(index) < 3:
        return 252
    days = float(np.median(np.diff(index.values).astype("timedelta64[D]").astype(float)))
    return 252 if days < 4 else (52 if days < 12 else 12)
