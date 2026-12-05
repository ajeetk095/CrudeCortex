"""Monte-Carlo price-path engine built on the return models."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from crudecortex.simulation.models import MODEL_LABELS, make_model

MAX_PATHS = 20_000
MAX_STEPS = 504
MIN_STEPS = 1
CHUNK = 2_000


@dataclass
class SimulationConfig:
    model: str = "garch_t"
    s0: float = 70.0
    n_steps: int = 21                 # trading days (or months for monthly data)
    n_paths: int = 5_000
    annual_drift: float | None = 0.0
    seed: int | None = 42
    ppy: int = 252


@dataclass
class SimulationResult:
    config: SimulationConfig
    model_label: str
    params: dict
    paths: np.ndarray                 # (n_paths, n_steps + 1) price paths, column 0 = s0
    n_obs_calibration: int
    warnings: list = field(default_factory=list)

    @property
    def terminal(self) -> np.ndarray:
        return self.paths[:, -1]

    def percentile_fan(self, qs=(5, 25, 50, 75, 95)) -> pd.DataFrame:
        arr = np.percentile(self.paths, qs, axis=0)
        return pd.DataFrame(arr.T, columns=[f"p{q}" for q in qs])


def validate_config(cfg: SimulationConfig, n_obs: int) -> list[str]:
    """Return a list of human-readable problems (empty list = valid)."""
    errs = []
    if not np.isfinite(cfg.s0) or cfg.s0 <= 0:
        errs.append("Starting price must be a positive number.")
    if not (MIN_STEPS <= cfg.n_steps <= MAX_STEPS):
        errs.append(f"Horizon must be between {MIN_STEPS} and {MAX_STEPS} steps.")
    if not (100 <= cfg.n_paths <= MAX_PATHS):
        errs.append(f"Number of paths must be between 100 and {MAX_PATHS:,}.")
    if cfg.model not in MODEL_LABELS:
        errs.append(f"Unknown model '{cfg.model}'.")
    if n_obs < 60:
        errs.append(f"At least 60 return observations are needed to calibrate (have {n_obs}).")
    return errs


def run_simulation(returns: pd.Series | np.ndarray, cfg: SimulationConfig,
                   progress: Callable[[float], None] | None = None) -> SimulationResult:
    """Calibrate the chosen model on ``returns`` and simulate price paths."""
    r = np.asarray(returns, dtype="float64")
    r = r[np.isfinite(r)]
    errs = validate_config(cfg, r.size)
    if errs:
        raise ValueError(" ".join(errs))

    model = make_model(cfg.model, cfg.annual_drift).fit(r, cfg.ppy)
    rng = np.random.default_rng(cfg.seed)
    n_chunks = int(np.ceil(cfg.n_paths / CHUNK))
    parts = []
    done = 0
    for i in range(n_chunks):
        m = min(CHUNK, cfg.n_paths - done)
        parts.append(model.simulate(cfg.n_steps, m, rng))
        done += m
        if progress:
            progress(done / cfg.n_paths)
    log_ret = np.vstack(parts)
    cum = np.cumsum(log_ret, axis=1)
    paths = cfg.s0 * np.exp(np.hstack([np.zeros((cfg.n_paths, 1)), cum]))

    warns = []
    if r.size < 250 and cfg.ppy == 252:
        warns.append("Fewer than one year of daily observations — calibration is noisy.")
    if cfg.model.startswith("garch") and model.alpha + model.beta > 0.995:
        warns.append("GARCH persistence is near 1 (integrated volatility); long-horizon "
                     "volatility forecasts are unreliable.")
    return SimulationResult(cfg, MODEL_LABELS[cfg.model], model.describe(), paths, int(r.size), warns)
