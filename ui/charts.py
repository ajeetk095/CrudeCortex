"""Plotly chart factories for the simulation views (kept out of the pages)."""
from __future__ import annotations

import plotly.graph_objects as go

from ui.theme import ACCENT, BLUE, GREEN, NAVY, PURPLE, RED, GRAY


def _base(fig: go.Figure, title: str, xt: str, yt: str, h: int = 440) -> go.Figure:
    fig.update_layout(
        title=title, xaxis_title=xt, yaxis_title=yt, height=h, template="plotly_white",
        margin=dict(l=10, r=10, t=55, b=10), legend=dict(orientation="h", y=-0.2),
        hovermode="x unified", font=dict(color=NAVY))
    return fig


def fan_chart(fan, sample_paths, s0, x_label="Trading days ahead", y_label="Price (USD)",
              stop_level=None, target_level=None, title="Simulated price fan") -> go.Figure:
    x = list(range(len(fan)))
    fig = go.Figure()
    for p in sample_paths:
        fig.add_trace(go.Scatter(x=x, y=p, mode="lines", line=dict(width=0.6, color="rgba(31,111,178,.18)"),
                                 hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=fan["p95"], line=dict(width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=fan["p5"], fill="tonexty", fillcolor="rgba(232,132,44,.16)",
                             line=dict(width=0), name="5–95% band"))
    fig.add_trace(go.Scatter(x=x, y=fan["p75"], line=dict(width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=fan["p25"], fill="tonexty", fillcolor="rgba(232,132,44,.30)",
                             line=dict(width=0), name="25–75% band"))
    fig.add_trace(go.Scatter(x=x, y=fan["p50"], name="Median", line=dict(color=ACCENT, width=3)))
    fig.add_hline(y=s0, line_dash="dot", line_color=GRAY, annotation_text="start")
    if stop_level is not None:
        fig.add_hline(y=stop_level, line_dash="dash", line_color=RED, annotation_text="stop-loss")
    if target_level is not None:
        fig.add_hline(y=target_level, line_dash="dash", line_color=GREEN, annotation_text="take-profit")
    return _base(fig, title, x_label, y_label)


def histogram(values, title, x_label, vlines=None, bins=60, color=BLUE) -> go.Figure:
    fig = go.Figure(go.Histogram(x=values, nbinsx=bins, marker_color=color, opacity=0.85,
                                 hovertemplate="%{x:,.2f}: %{y} paths<extra></extra>"))
    for x, label, col in (vlines or []):
        fig.add_vline(x=x, line_dash="dash", line_color=col, annotation_text=label,
                      annotation_position="top")
    fig = _base(fig, title, x_label, "Number of paths", h=360)
    fig.update_layout(hovermode="closest", showlegend=False, bargap=0.02)
    return fig


def bar_compare(names, values, title, y_label, color=ACCENT) -> go.Figure:
    fig = go.Figure(go.Bar(x=names, y=values, marker_color=color,
                           text=[f"{v:,.0f}" for v in values], textposition="outside"))
    fig = _base(fig, title, "", y_label, h=340)
    fig.update_layout(hovermode="closest", showlegend=False)
    return fig


def contribution_bar(labels, values, title) -> go.Figure:
    colors = [GREEN if v >= 0 else RED for v in values]
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=colors,
                           text=[f"{v:+.2f}%" for v in values], textposition="outside"))
    fig = _base(fig, title, "Contribution to expected monthly WTI move (%)", "", h=300)
    fig.update_layout(hovermode="closest", showlegend=False)
    return fig


def var_backtest_chart(frame, label, alpha) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frame.index, y=frame["return"] * 100, mode="lines",
                             name="Daily return (%)", line=dict(color=BLUE, width=1.2)))
    fig.add_trace(go.Scatter(x=frame.index, y=frame["var_quantile"] * 100, mode="lines",
                             name=f"{(1 - alpha):.0%} VaR forecast (%)", line=dict(color=ACCENT, width=2)))
    hits = frame[frame["hit"]]
    fig.add_trace(go.Scatter(x=hits.index, y=hits["return"] * 100, mode="markers", name="Exceedance",
                             marker=dict(color=RED, size=9, symbol="x")))
    return _base(fig, f"VaR back-test — {label}", "Date", "Return (%)", h=420)


def price_lines(series_dict, title, y_label="Price / index level") -> go.Figure:
    fig = go.Figure()
    palette = [ACCENT, BLUE, GREEN, PURPLE, RED]
    for i, (name, s) in enumerate(series_dict.items()):
        fig.add_trace(go.Scatter(x=s.index, y=s.values, name=name, mode="lines",
                                 line=dict(width=2, color=palette[i % len(palette)])))
    return _base(fig, title, "Date", y_label)
