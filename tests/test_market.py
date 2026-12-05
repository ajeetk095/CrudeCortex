"""Market-data parsing & degradation (no network)."""
import pandas as pd
import pytest
from unittest import mock

from crudecortex.live import market as M
from crudecortex.live.alerts import build_alerts

PAYLOAD = {"chart": {"result": [{"meta": {"exchangeTimezoneName": "America/New_York"},
           "timestamp": [1700000000, 1700086400, 1700172800, 1700259200],
           "indicators": {"quote": [{"close": [75.1, None, 76.2, 74.9]}]}}], "error": None}}


def test_parse_yahoo_drops_nans_and_sorts():
    s = M.parse_yahoo_chart(PAYLOAD)
    assert list(s.values) == [75.1, 76.2, 74.9] and s.index.is_monotonic_increasing


def test_parse_rejects_garbage():
    with pytest.raises(M.MarketDataError):
        M.parse_yahoo_chart({"chart": {"result": None, "error": {"code": "Not Found"}}})


def test_log_returns_and_frequency():
    s = pd.Series([100, 110, 99], index=pd.to_datetime(["2024-01-01", "2024-02-01", "2024-03-01"]))
    assert len(M.log_returns(s)) == 2 and M.periods_per_year(s.index) == 12
    assert M.periods_per_year(pd.bdate_range("2024-01-01", periods=10)) == 252


def test_offline_snapshot_is_explicit_and_fast():
    with mock.patch.object(M, "fetch_close", side_effect=M.MarketDataError("down")):
        snap = M.fetch_snapshot()
    assert snap.status == "OFFLINE" and all(not q.ok for q in snap.quotes.values())
    assert build_alerts(snap)[0]["title"].startswith("Live market feed unavailable")


def test_alert_rules():
    s = pd.Series([70.0, 75.0])
    with mock.patch.object(M, "fetch_close", side_effect=lambda t, **k: pd.Series([70.0, 75.0] if t == "CL=F" else [40.0, 40.0],
                                                                              index=pd.to_datetime(["2024-01-01", "2024-01-02"]))):
        snap = M.fetch_snapshot(["WTI", "VIX"])
    titles = " ".join(a["title"] for a in build_alerts(snap))
    assert "WTI moved +7.1%" in titles and "VIX" in titles
