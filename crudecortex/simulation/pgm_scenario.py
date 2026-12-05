"""PGM factor model — turns the GWP1 inferred-causality result into a what-if engine.

The Markov blanket of ``WTI_Spot`` learnt by ``inferred_causality`` (by default
CPI_Energy, NonOPEC_Prod, USD_DXY) is used as the factor set of a conditional
linear-Gaussian model of monthly WTI log-returns:

    Δln WTI_t = a + Σ_i b_i · Δln X_i,t + ε_t

Scenario shocks to the factors (monthly % changes) give the implied expected
WTI move; residuals are bootstrapped to build a price-path distribution that
is anchored at a user-chosen / live start price.

Identifier discipline: the model is *estimated* on the academic monthly series
(FRED WTISPLC etc.). Anchoring at a live CL=F price is a labelled proxy.
The relationships are statistical associations, not proven causation.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from crudecortex.research.analytics import inferred_causality


@dataclass
class FactorModel:
    factors: list
    coef: dict                # factor -> beta
    intercept: float
    se: dict                  # factor -> standard error
    tstat: dict
    pvalue: dict
    r2: float
    adj_r2: float
    resid: np.ndarray
    resid_sigma: float
    n_obs: int
    factor_sigma: dict        # monthly stdev of each factor's log change (for scenario defaults)

    def table(self) -> pd.DataFrame:
        rows = [{"Factor": f, "β (elasticity)": self.coef[f], "Std error": self.se[f],
                 "t-stat": self.tstat[f], "p-value": self.pvalue[f],
                 "1σ monthly move": self.factor_sigma[f]} for f in self.factors]
        return pd.DataFrame(rows)


def blanket_factors(ster: pd.DataFrame, target: str = "WTI_Spot", alpha: float = 0.05) -> list[str]:
    ic = inferred_causality(ster, alpha=alpha)
    return sorted(ic.markov_blankets.get(target, set()))


def fit_factor_model(ster: pd.DataFrame, factors: list[str] | None = None,
                     target: str = "WTI_Spot") -> FactorModel:
    factors = factors or blanket_factors(ster, target)
    if not factors:
        raise ValueError("The Markov blanket is empty — no factors to condition on.")
    cols = [target] + list(factors)
    dl = np.log(ster[cols].where(ster[cols] > 0)).diff().dropna()
    n, k = len(dl), len(factors)
    if n < k + 20:
        raise ValueError("Too few observations to fit the factor model.")
    y = dl[target].values
    X = np.column_stack([np.ones(n)] + [dl[f].values for f in factors])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = n - (k + 1)
    s2 = float(resid @ resid / dof)
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    t = beta / se
    p = 2 * (1 - stats.t.cdf(np.abs(t), dof))
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(resid @ resid) / ss_tot
    adj = 1 - (1 - r2) * (n - 1) / dof
    return FactorModel(
        factors=list(factors),
        coef={f: float(beta[i + 1]) for i, f in enumerate(factors)},
        intercept=float(beta[0]),
        se={f: float(se[i + 1]) for i, f in enumerate(factors)},
        tstat={f: float(t[i + 1]) for i, f in enumerate(factors)},
        pvalue={f: float(p[i + 1]) for i, f in enumerate(factors)},
        r2=float(r2), adj_r2=float(adj), resid=resid, resid_sigma=float(np.sqrt(s2)),
        n_obs=n, factor_sigma={f: float(dl[f].std(ddof=1)) for f in factors},
    )


def expected_log_move(fm: FactorModel, shocks_pct: dict[str, float],
                      include_intercept: bool = False) -> tuple[float, dict]:
    """Expected monthly WTI log-return and each factor's contribution.

    ``shocks_pct`` are monthly *percentage* changes of each factor.
    The intercept (unexplained average drift) is excluded by default so a
    zero-shock scenario is neutral.
    """
    contrib = {}
    for f in fm.factors:
        shock = np.log1p(shocks_pct.get(f, 0.0) / 100.0)
        contrib[f] = fm.coef[f] * float(shock)
    total = sum(contrib.values()) + (fm.intercept if include_intercept else 0.0)
    return float(total), contrib


def simulate_scenario(fm: FactorModel, s0: float, shocks_pct: dict[str, float],
                      n_months: int = 6, n_paths: int = 5000, seed: int | None = 42,
                      include_intercept: bool = False) -> dict:
    """Monte-Carlo monthly WTI paths under constant monthly factor shocks."""
    if s0 <= 0:
        raise ValueError("Start price must be positive.")
    if not (1 <= n_months <= 36):
        raise ValueError("Horizon must be 1–36 months.")
    if not (100 <= n_paths <= 20_000):
        raise ValueError("Paths must be between 100 and 20,000.")
    rng = np.random.default_rng(seed)
    mu, contrib = expected_log_move(fm, shocks_pct, include_intercept)
    eps = rng.choice(fm.resid - fm.resid.mean(), size=(n_paths, n_months), replace=True)
    steps = mu + eps
    paths = s0 * np.exp(np.hstack([np.zeros((n_paths, 1)), np.cumsum(steps, axis=1)]))
    base_eps = rng.choice(fm.resid - fm.resid.mean(), size=(n_paths, n_months), replace=True)
    base_paths = s0 * np.exp(np.hstack([np.zeros((n_paths, 1)), np.cumsum(base_eps, axis=1)]))
    return {"paths": paths, "base_paths": base_paths, "monthly_expected_log_move": mu,
            "monthly_expected_pct": float(np.expm1(mu) * 100), "contributions": contrib}
