"""Position P&L, tail-risk metrics and VaR back-test statistics."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


# ------------------------------------------------------------------ position
@dataclass
class Position:
    side: int = 1                      # +1 long, -1 short
    contracts: int = 1
    contract_size: float = 1000.0      # barrels per contract (CL=F / BZ=F)
    capital: float = 20_000.0          # account equity allocated to the trade (USD)
    stop_loss_pct: float | None = None  # adverse move from entry, e.g. 0.10
    take_profit_pct: float | None = None
    commission_per_contract: float = 4.0   # round-trip, USD

    @property
    def barrels(self) -> float:
        return self.contracts * self.contract_size


def validate_position(pos: Position, s0: float) -> list[str]:
    errs = []
    if pos.side not in (-1, 1):
        errs.append("Side must be long or short.")
    if pos.contracts < 1 or pos.contracts > 10_000:
        errs.append("Contracts must be between 1 and 10,000.")
    if pos.capital <= 0:
        errs.append("Capital must be positive.")
    if pos.stop_loss_pct is not None and not (0 < pos.stop_loss_pct < 1):
        errs.append("Stop-loss must be between 0% and 100% (exclusive).")
    if pos.take_profit_pct is not None and pos.take_profit_pct <= 0:
        errs.append("Take-profit must be positive.")
    if pos.commission_per_contract < 0:
        errs.append("Commission cannot be negative.")
    return errs


def position_notional(pos: Position, s0: float) -> float:
    return pos.barrels * s0


def apply_position(paths: np.ndarray, pos: Position) -> dict:
    """Evaluate a position on simulated price paths (column 0 = entry price).

    Stops / targets are assumed to fill at the trigger level (no gap slippage —
    a stated simplification; real oil gaps can fill far worse).
    Returns per-path arrays: ``pnl`` (USD, after commission), ``max_dd`` (USD),
    ``stopped`` / ``target`` (bool), ``ruin`` (equity <= 0 at any time).
    """
    s0 = paths[:, [0]]
    n, m = paths.shape
    sgn = pos.side
    entry = float(paths[0, 0])
    big = m  # sentinel "never"

    # trigger levels in price space
    sl_lvl = tp_lvl = None
    if pos.stop_loss_pct is not None:
        sl_lvl = entry * (1 - sgn * pos.stop_loss_pct)
    if pos.take_profit_pct is not None:
        tp_lvl = entry * (1 + sgn * pos.take_profit_pct)

    def first_hit(mask):
        any_hit = mask.any(axis=1)
        idx = np.where(any_hit, mask.argmax(axis=1), big)
        return idx

    sl_idx = first_hit(paths <= sl_lvl if sgn == 1 else paths >= sl_lvl) if sl_lvl is not None \
        else np.full(n, big)
    tp_idx = first_hit(paths >= tp_lvl if sgn == 1 else paths <= tp_lvl) if tp_lvl is not None \
        else np.full(n, big)
    stopped = (sl_idx < tp_idx) & (sl_idx < big)
    target = (tp_idx <= sl_idx) & (tp_idx < big)
    exit_idx = np.minimum(sl_idx, tp_idx)

    eff = paths.copy()
    if sl_lvl is not None or tp_lvl is not None:
        cols = np.arange(m)[None, :]
        after = cols >= exit_idx[:, None]            # from the trigger step onward
        exit_price = np.where(stopped, sl_lvl if sl_lvl is not None else entry,
                              tp_lvl if tp_lvl is not None else entry)
        eff = np.where(after & (stopped | target)[:, None], exit_price[:, None], eff)

    commission = pos.commission_per_contract * pos.contracts
    equity_pnl = sgn * pos.barrels * (eff - entry) - commission
    pnl = equity_pnl[:, -1]
    equity = pos.capital + equity_pnl
    run_max = np.maximum.accumulate(equity, axis=1)
    max_dd = (run_max - equity).max(axis=1)
    ruin = (equity <= 0).any(axis=1)
    return {"pnl": pnl, "max_dd": max_dd, "stopped": stopped, "target": target,
            "ruin": ruin, "equity_paths": equity}


# ------------------------------------------------------------------ metrics
def var_es(pnl: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    """Historical VaR and Expected Shortfall as *positive loss* numbers (USD)."""
    q = np.quantile(pnl, 1 - level)
    tail = pnl[pnl <= q]
    var = max(0.0, -float(q))
    es = max(0.0, -float(tail.mean())) if tail.size else var
    return var, es


def summarise(pnl: np.ndarray, extras: dict, capital: float) -> dict:
    v95, e95 = var_es(pnl, 0.95)
    v99, e99 = var_es(pnl, 0.99)
    return {
        "expected_pnl": float(pnl.mean()),
        "median_pnl": float(np.median(pnl)),
        "std_pnl": float(pnl.std(ddof=1)),
        "p_profit": float((pnl > 0).mean()),
        "VaR95": v95, "ES95": e95, "VaR99": v99, "ES99": e99,
        "best_5pct": float(np.quantile(pnl, 0.95)),
        "worst_5pct": float(np.quantile(pnl, 0.05)),
        "p_stop": float(extras["stopped"].mean()),
        "p_target": float(extras["target"].mean()),
        "p_ruin": float(extras["ruin"].mean()),
        "max_dd_p95": float(np.quantile(extras["max_dd"], 0.95)),
        "return_on_capital": float(pnl.mean() / capital),
        "VaR95_pct_capital": v95 / capital,
    }


# ------------------------------------------------------------------ back-test statistics
def kupiec_pof(n_exceed: int, n_obs: int, p: float) -> dict:
    """Kupiec proportion-of-failures likelihood-ratio test (H0: exceedance rate = p)."""
    x, n = int(n_exceed), int(n_obs)
    if n <= 0:
        return {"lr": float("nan"), "p_value": float("nan")}
    phat = x / n

    def ll(q):
        q = min(max(q, 1e-12), 1 - 1e-12)
        return (n - x) * np.log(1 - q) + x * np.log(q)

    lr = -2.0 * (ll(p) - ll(phat))
    return {"lr": float(lr), "p_value": float(1 - stats.chi2.cdf(lr, 1))}


def christoffersen_independence(hits: np.ndarray) -> dict:
    """Christoffersen LR test that exceedances are serially independent."""
    h = np.asarray(hits, dtype=int)
    if h.size < 2:
        return {"lr": float("nan"), "p_value": float("nan")}
    a, b = h[:-1], h[1:]
    n00 = int(((a == 0) & (b == 0)).sum()); n01 = int(((a == 0) & (b == 1)).sum())
    n10 = int(((a == 1) & (b == 0)).sum()); n11 = int(((a == 1) & (b == 1)).sum())

    def term(n_ok, n_hit, p):
        p = min(max(p, 1e-12), 1 - 1e-12)
        return n_ok * np.log(1 - p) + n_hit * np.log(p)

    pi01 = n01 / max(n00 + n01, 1)
    pi11 = n11 / max(n10 + n11, 1)
    pi = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)
    lr = -2.0 * (term(n00 + n10, n01 + n11, pi) - term(n00, n01, pi01) - term(n10, n11, pi11))
    return {"lr": float(lr), "p_value": float(1 - stats.chi2.cdf(max(lr, 0.0), 1))}


def basel_zone(n_exceed: int, n_obs: int, level: float = 0.99) -> str:
    """Basel traffic-light zone (scaled to the number of observations)."""
    expected = n_obs * (1 - level)
    # Basel's 250-day / 99% table: green 0-4, yellow 5-9, red 10+; scale by sample size
    scale = n_obs / 250.0
    if level != 0.99:
        return "n/a (defined for 99% VaR)"
    if n_exceed <= 4 * scale:
        return "Green"
    if n_exceed <= 9 * scale:
        return "Yellow"
    return "Red"
