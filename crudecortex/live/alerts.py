"""Rule-based market alerts shown in the header notification centre."""
from __future__ import annotations

from crudecortex.live.market import MarketSnapshot

#: (level, title, detail)
Alert = dict


def build_alerts(snap: MarketSnapshot | None) -> list[Alert]:
    out: list[Alert] = []
    if snap is None or snap.status == "OFFLINE":
        return [{"level": "warning", "title": "Live market feed unavailable",
                 "detail": "Showing bundled research data only. Nothing is fabricated while offline."}]
    if snap.status == "PARTIAL":
        missing = [q.label for q in snap.quotes.values() if not q.ok]
        out.append({"level": "info", "title": "Some instruments unavailable",
                    "detail": ", ".join(missing[:4]) + ("…" if len(missing) > 4 else "")})
    wti, brent, vix = snap.get("WTI"), snap.get("BRENT"), snap.get("VIX")
    if wti and wti.change_pct is not None:
        mv = wti.change_pct
        if abs(mv) >= 5:
            out.append({"level": "danger", "title": f"WTI moved {mv:+.1f}% in a session",
                        "detail": "Large single-day move — review position sizing and stops."})
        elif abs(mv) >= 3:
            out.append({"level": "warning", "title": f"WTI moved {mv:+.1f}% in a session",
                        "detail": "Above-normal daily move for crude futures."})
    if vix and vix.last is not None:
        if vix.last >= 35:
            out.append({"level": "danger", "title": f"VIX at {vix.last:.1f} — stress regime",
                        "detail": "Cross-asset risk aversion is very high."})
        elif vix.last >= 25:
            out.append({"level": "warning", "title": f"VIX at {vix.last:.1f} — elevated",
                        "detail": "Risk appetite is deteriorating; oil correlations tend to rise."})
    if wti and brent and wti.ok and brent.ok:
        spread = brent.last - wti.last
        if spread > 7 or spread < 0:
            out.append({"level": "info", "title": f"Brent–WTI spread ${spread:.2f}",
                        "detail": "Outside the usual $1–$7 band — check for logistics or quality dislocations."})
    if not out:
        out.append({"level": "success", "title": "No active alerts",
                    "detail": "Prices and volatility gauges are within normal ranges."})
    return out
