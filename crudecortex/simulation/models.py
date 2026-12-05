"""Return-generating models for Monte-Carlo simulation (NumPy / SciPy only).

Every model implements the same tiny interface::

    model.fit(log_returns, periods_per_year)  -> self
    model.simulate(n_steps, n_paths, rng)      -> ndarray (n_paths, n_steps) of log-returns
    model.var_quantile(alpha)                  -> next-step return quantile (for VaR back-tests)
    model.describe()                           -> dict of calibrated parameters

Models
------
gbm        Geometric Brownian motion — Gaussian i.i.d. benchmark.
student_t  i.i.d. Student-t — captures the fat tails documented in the GWP1
           stylized-facts analysis (excess kurtosis 13.4 on monthly returns).
garch_t    GARCH(1,1) with Student-t innovations — adds volatility clustering
           (Ljung–Box on squared returns, GWP1 Step 8).
garch_fhs  Filtered historical simulation — GARCH volatility with *empirical*
           standardised residuals re-sampled (no distributional assumption).

All returns are *log* returns, so simulated prices stay positive. This cannot
reproduce the April-2020 negative WTI print; that limitation is disclosed in
the UI.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
from scipy import optimize, stats
from scipy.signal import lfilter
from scipy.special import gammaln

MIN_OBS = 60


class ReturnModel(ABC):
    key: str = ""
    label: str = ""
    blurb: str = ""

    def __init__(self, annual_drift: float | None = 0.0):
        """``annual_drift``: annual log-drift to impose (0 = martingale, the
        conservative default for oil). ``None`` keeps the sample mean."""
        self.annual_drift = annual_drift
        self.ppy = 252
        self.mu = 0.0
        self._fitted = False

    # -- helpers --------------------------------------------------------
    def _prep(self, r, ppy: int) -> np.ndarray:
        r = np.asarray(r, dtype="float64")
        r = r[np.isfinite(r)]
        if r.size < MIN_OBS:
            raise ValueError(f"need at least {MIN_OBS} return observations, got {r.size}")
        self.ppy = int(ppy)
        self.mu = float(r.mean()) if self.annual_drift is None else self.annual_drift / self.ppy
        return r

    @abstractmethod
    def fit(self, r, ppy: int = 252) -> "ReturnModel": ...

    @abstractmethod
    def simulate(self, n_steps: int, n_paths: int, rng: np.random.Generator) -> np.ndarray: ...

    @abstractmethod
    def var_quantile(self, alpha: float) -> float: ...

    @abstractmethod
    def describe(self) -> dict: ...

    def _check(self):
        if not self._fitted:
            raise RuntimeError("model is not fitted")


class GBMModel(ReturnModel):
    key, label = "gbm", "Geometric Brownian motion (Gaussian)"
    blurb = "Benchmark: normally distributed, constant volatility. Understates tail risk."

    def fit(self, r, ppy=252):
        r = self._prep(r, ppy)
        self.sigma = float(r.std(ddof=1))
        self._fitted = True
        return self

    def simulate(self, n_steps, n_paths, rng):
        self._check()
        return self.mu + self.sigma * rng.standard_normal((n_paths, n_steps))

    def var_quantile(self, alpha):
        self._check()
        return self.mu + self.sigma * float(stats.norm.ppf(alpha))

    def describe(self):
        return {"σ per period": self.sigma, "σ annualised": self.sigma * np.sqrt(self.ppy),
                "drift (annual)": self.mu * self.ppy}


class StudentTModel(ReturnModel):
    key, label = "student_t", "Student-t (fat tails, i.i.d.)"
    blurb = "Fat-tailed shocks with constant scale — realistic extremes, no vol clustering."

    def fit(self, r, ppy=252):
        r = self._prep(r, ppy)
        centred = r - r.mean()
        df, _, scale = stats.t.fit(centred, floc=0.0)
        self.df = float(np.clip(df, 2.2, 100.0))
        # rescale so the model's variance matches the sample variance
        self.sd = float(centred.std(ddof=1))
        self._unit = np.sqrt((self.df - 2.0) / self.df)      # t -> unit variance
        self._fitted = True
        return self

    def simulate(self, n_steps, n_paths, rng):
        self._check()
        z = rng.standard_t(self.df, size=(n_paths, n_steps)) * self._unit
        return self.mu + self.sd * z

    def var_quantile(self, alpha):
        self._check()
        return self.mu + self.sd * float(stats.t.ppf(alpha, self.df)) * self._unit

    def describe(self):
        return {"degrees of freedom ν": self.df, "σ annualised": self.sd * np.sqrt(self.ppy),
                "drift (annual)": self.mu * self.ppy}


class GarchModel(ReturnModel):
    """GARCH(1,1) with variance targeting; Student-t or filtered-historical shocks."""

    def __init__(self, innovations: str = "t", annual_drift: float | None = 0.0):
        super().__init__(annual_drift)
        if innovations not in ("t", "fhs"):
            raise ValueError("innovations must be 't' or 'fhs'")
        self.innovations = innovations
        self.key = "garch_t" if innovations == "t" else "garch_fhs"
        self.label = ("GARCH(1,1) + Student-t shocks" if innovations == "t"
                      else "GARCH(1,1) filtered historical simulation")
        self.blurb = ("Volatility clusters and shocks are fat-tailed — the closest match to the "
                      "stylized facts." if innovations == "t" else
                      "GARCH volatility with re-sampled empirical residuals — fewer assumptions.")

    # percent-scaled recursion: y = 100*(r - mean)
    @staticmethod
    def _cond_var(y, omega, alpha, beta, v0):
        x = omega + alpha * np.concatenate([[v0], y[:-1] ** 2])
        h, _ = lfilter([1.0], [1.0, -beta], x, zi=[beta * v0])
        return h

    @staticmethod
    def _nll(theta, y, v0):
        alpha, beta, nu = theta
        omega = v0 * (1.0 - alpha - beta)
        if omega <= 0:
            return 1e12
        h = GarchModel._cond_var(y, omega, alpha, beta, v0)
        if np.any(h <= 0) or not np.all(np.isfinite(h)):
            return 1e12
        c = gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(np.pi * (nu - 2))
        ll = c - 0.5 * np.log(h) - (nu + 1) / 2 * np.log1p(y ** 2 / (h * (nu - 2)))
        return float(-ll.sum())

    def fit(self, r, ppy=252):
        r = self._prep(r, ppy)
        self._sample_mean = float(r.mean())
        y = 100.0 * (r - r.mean())
        v0 = float(y.var(ddof=1))
        best = None
        for start in ((0.08, 0.90, 8.0), (0.05, 0.93, 6.0), (0.15, 0.80, 10.0)):
            res = optimize.minimize(
                self._nll, x0=np.array(start), args=(y, v0), method="SLSQP",
                bounds=[(1e-4, 0.6), (0.2, 0.9995), (2.1, 60.0)],
                constraints=[{"type": "ineq", "fun": lambda t: 0.9995 - t[0] - t[1]}],
                options={"maxiter": 300, "ftol": 1e-9})
            if res.success or np.isfinite(res.fun):
                if best is None or res.fun < best.fun:
                    best = res
        if best is None:
            raise RuntimeError("GARCH calibration failed")
        self.alpha, self.beta, self.nu = (float(v) for v in best.x)
        self.v0 = v0
        self.omega = v0 * (1.0 - self.alpha - self.beta)
        h = self._cond_var(y, self.omega, self.alpha, self.beta, v0)
        self.h_next = float(self.omega + self.alpha * y[-1] ** 2 + self.beta * h[-1])
        self.std_resid = y / np.sqrt(h)
        self.cond_vol = np.sqrt(h) / 100.0          # per-period conditional sigma (decimal)
        self.loglik = -float(best.fun)
        self._unit = np.sqrt((self.nu - 2.0) / self.nu)
        self._fitted = True
        return self

    def update_state(self, r) -> None:
        """Roll the conditional variance forward on newer data with the
        calibrated parameters held fixed (cheap — no re-optimisation)."""
        self._check()
        y = 100.0 * (np.asarray(r, dtype="float64") - self._sample_mean)
        h = self._cond_var(y, self.omega, self.alpha, self.beta, self.v0)
        self.h_next = float(self.omega + self.alpha * y[-1] ** 2 + self.beta * h[-1])

    def simulate(self, n_steps, n_paths, rng):
        self._check()
        out = np.empty((n_paths, n_steps))
        h = np.full(n_paths, self.h_next)
        for t in range(n_steps):
            if self.innovations == "t":
                z = rng.standard_t(self.nu, size=n_paths) * self._unit
            else:
                z = rng.choice(self.std_resid, size=n_paths, replace=True)
            y = np.sqrt(h) * z
            out[:, t] = self.mu + y / 100.0
            h = self.omega + self.alpha * y ** 2 + self.beta * h
        return out

    def var_quantile(self, alpha):
        self._check()
        sd = np.sqrt(self.h_next) / 100.0
        if self.innovations == "t":
            q = float(stats.t.ppf(alpha, self.nu)) * self._unit
        else:
            q = float(np.quantile(self.std_resid, alpha))
        return self.mu + sd * q

    def describe(self):
        pers = self.alpha + self.beta
        return {
            "α (shock reaction)": self.alpha, "β (vol persistence)": self.beta,
            "persistence α+β": pers,
            "vol half-life (periods)": float(np.log(0.5) / np.log(pers)) if pers < 1 else float("inf"),
            "long-run σ annualised": float(np.sqrt(self.v0) / 100.0 * np.sqrt(self.ppy)),
            "current σ annualised": float(np.sqrt(self.h_next) / 100.0 * np.sqrt(self.ppy)),
            "tail ν (Student-t)": self.nu,
            "drift (annual)": self.mu * self.ppy,
        }


MODEL_REGISTRY = {
    "gbm": GBMModel,
    "student_t": StudentTModel,
    "garch_t": lambda **kw: GarchModel("t", **kw),
    "garch_fhs": lambda **kw: GarchModel("fhs", **kw),
}
MODEL_LABELS = {
    "gbm": "Geometric Brownian motion (Gaussian)",
    "student_t": "Student-t (fat tails, i.i.d.)",
    "garch_t": "GARCH(1,1) + Student-t shocks",
    "garch_fhs": "GARCH(1,1) filtered historical simulation",
}


def make_model(key: str, annual_drift: float | None = 0.0) -> ReturnModel:
    if key not in MODEL_REGISTRY:
        raise KeyError(f"unknown model '{key}' (choose from {sorted(MODEL_REGISTRY)})")
    return MODEL_REGISTRY[key](annual_drift=annual_drift)
