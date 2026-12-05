"""Rolling out-of-sample 1-step VaR back-test on live (or any) return series."""
from __future__ import annotations

from typing import Callable

import pandas as pd

from crudecortex.simulation.models import make_model, MODEL_LABELS
from crudecortex.simulation.risk import kupiec_pof, christoffersen_independence, basel_zone


def rolling_var_backtest(returns: pd.Series, model_key: str, alpha: float = 0.01,
                         train_window: int = 500, test_obs: int = 250, refit_every: int = 10,
                         ppy: int = 252, progress: Callable[[float], None] | None = None) -> dict:
    """Re-fit the model on a rolling window and forecast the next-step VaR.

    ``alpha`` is the left-tail probability (0.01 → 99% VaR). Parameters are
    re-estimated every ``refit_every`` steps (speed); between refits GARCH
    models still roll their conditional variance forward each step with the
    parameters held fixed, so volatility clustering is fully exploited. The
    i.i.d. models keep their scale until the next refit.
    """
    r = returns.dropna()
    need = train_window + test_obs
    if len(r) < need:
        raise ValueError(f"Back-test needs {need} observations (train {train_window} + test "
                         f"{test_obs}); only {len(r)} available.")
    r = r.iloc[-need:]
    idx, vals = r.index, r.values
    rows = []
    model = None
    for k, t in enumerate(range(train_window, need)):
        if model is None or (t - train_window) % refit_every == 0:
            model = make_model(model_key, annual_drift=0.0).fit(vals[t - train_window:t], ppy)
        elif hasattr(model, "update_state"):
            model.update_state(vals[t - train_window:t])
        q = model.var_quantile(alpha)
        rows.append((idx[t], vals[t], q))
        if progress and k % 10 == 0:
            progress(k / test_obs)
    df = pd.DataFrame(rows, columns=["date", "return", "var_quantile"]).set_index("date")
    df["hit"] = df["return"] < df["var_quantile"]
    n_hit, n = int(df["hit"].sum()), len(df)
    kup = kupiec_pof(n_hit, n, alpha)
    chr_ = christoffersen_independence(df["hit"].values)
    if progress:
        progress(1.0)
    return {
        "model": model_key, "label": MODEL_LABELS[model_key], "alpha": alpha, "frame": df,
        "n_obs": n, "n_exceed": n_hit, "expected_exceed": n * alpha,
        "exceed_rate": n_hit / n, "kupiec_p": kup["p_value"], "kupiec_lr": kup["lr"],
        "christoffersen_p": chr_["p_value"],
        "zone": basel_zone(n_hit, n, 1 - alpha) if abs(alpha - 0.01) < 1e-9 else "n/a",
        "pass": bool(kup["p_value"] >= 0.05),
    }
