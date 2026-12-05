"""Self-contained HTML risk report for a simulation run."""
from __future__ import annotations

import datetime as dt
import html

from crudecortex.config import APP_NAME, VERSION

DISCLAIMER = ("This report is a statistical simulation under stated assumptions. It is not a "
              "forecast, trading signal or investment advice. Markets can and do break any model.")


def _row(k, v):
    return f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"


def _fmt_usd(x: float) -> str:
    return f"{'-' if x < 0 else ''}${abs(x):,.0f}"


def build_simulation_report(*, title: str, config: dict, position: dict, summary: dict,
                            params: dict, data_note: str, fan_rows: list[dict],
                            figures_html: list[str] | None = None,
                            warnings: list[str] | None = None) -> str:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    metrics = [
        ("Expected P&L", _fmt_usd(summary["expected_pnl"])),
        ("Median P&L", _fmt_usd(summary["median_pnl"])),
        ("Probability of profit", f"{summary['p_profit']:.1%}"),
        ("VaR 95%", _fmt_usd(summary["VaR95"])), ("Expected shortfall 95%", _fmt_usd(summary["ES95"])),
        ("VaR 99%", _fmt_usd(summary["VaR99"])), ("Expected shortfall 99%", _fmt_usd(summary["ES99"])),
        ("P(stop-loss hit)", f"{summary['p_stop']:.1%}"), ("P(take-profit hit)", f"{summary['p_target']:.1%}"),
        ("P(account wiped out)", f"{summary['p_ruin']:.2%}"),
        ("95th-pct max drawdown", _fmt_usd(summary["max_dd_p95"])),
    ]
    fan_head = "".join(f"<th>{html.escape(c)}</th>" for c in fan_rows[0]) if fan_rows else ""
    fan_body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r.values()) + "</tr>" for r in fan_rows)
    warn = "".join(f"<li>{html.escape(w)}</li>" for w in (warnings or []))
    figs = "".join(f"<div class='fig'>{f}</div>" for f in (figures_html or []))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;color:#1A2733;max-width:980px;margin:24px auto;padding:0 16px}}
h1{{color:#9A3F0C;margin-bottom:0}} h2{{border-bottom:2px solid #F0C896;padding-bottom:4px;margin-top:28px}}
table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #EAD9C3;padding:6px 10px;text-align:left}}
th{{background:#FDF3E7;width:34%}} .warn{{background:#FFF4E5;border-left:5px solid #B45309;padding:8px 14px}}
.fig{{margin:16px 0}} small{{color:#5B6470}}
</style></head><body>
<h1>{html.escape(title)}</h1>
<small>Generated {now} by {APP_NAME} v{VERSION}</small>
<div class="warn"><b>Disclaimer.</b> {html.escape(DISCLAIMER)}</div>
<h2>Data &amp; configuration</h2><table>{_row("Data", data_note)}{''.join(_row(k, v) for k, v in config.items())}</table>
<h2>Position</h2><table>{''.join(_row(k, v) for k, v in position.items())}</table>
<h2>Risk summary</h2><table>{''.join(_row(k, v) for k, v in metrics)}</table>
{f"<h2>Calibration warnings</h2><ul>{warn}</ul>" if warn else ""}
<h2>Calibrated model parameters</h2><table>{''.join(_row(k, f"{v:.4f}" if isinstance(v, float) else v) for k, v in params.items())}</table>
<h2>Price percentile fan</h2><table><tr>{fan_head}</tr>{fan_body}</table>
{f"<h2>Charts</h2>{figs}" if figs else ""}
</body></html>"""
