"""Run a live Monte-Carlo simulation from the command line.

    python scripts/simulate_live.py --ticker CL=F --model garch_t --days 21 --contracts 1 --side long
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crudecortex.live.market import CONTRACT_BARRELS, fetch_close, log_returns
from crudecortex.simulation import (MODEL_LABELS, Position, SimulationConfig, apply_position,
                                    run_simulation, summarise)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ticker", default="CL=F")
    ap.add_argument("--model", default="garch_t", choices=list(MODEL_LABELS))
    ap.add_argument("--period", default="2y")
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--paths", type=int, default=5000)
    ap.add_argument("--contracts", type=int, default=1)
    ap.add_argument("--side", choices=["long", "short"], default="long")
    ap.add_argument("--capital", type=float, default=20_000)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    prices = fetch_close(a.ticker, period=a.period)
    cfg = SimulationConfig(model=a.model, s0=float(prices.iloc[-1]), n_steps=a.days,
                           n_paths=a.paths, seed=a.seed)
    res = run_simulation(log_returns(prices), cfg)
    pos = Position(side=1 if a.side == "long" else -1, contracts=a.contracts, capital=a.capital,
                   contract_size=CONTRACT_BARRELS.get(a.ticker, 1000))
    s = summarise(*(lambda e: (e["pnl"], e, pos.capital))(apply_position(res.paths, pos)))
    print(f"{res.model_label} | {a.ticker} @ {cfg.s0:.2f} ({prices.index[-1].date()}) | "
          f"{a.days} days | {a.paths:,} paths")
    for k in ("expected_pnl", "p_profit", "VaR95", "ES95", "VaR99", "ES99", "max_dd_p95"):
        v = s[k]
        print(f"  {k:14s} {v:>12.1%}" if k == "p_profit" else f"  {k:14s} {v:>12,.0f}")


if __name__ == "__main__":
    main()
