"""Simulation engine, risk maths, back-test and PGM what-if."""
import numpy as np
import pandas as pd
import pytest

from crudecortex.research.analytics import get_all
from crudecortex.simulation import (MODEL_LABELS, Position, SimulationConfig, apply_position,
                                    run_simulation, validate_config)
from crudecortex.simulation.backtest import rolling_var_backtest
from crudecortex.simulation.models import GarchModel
from crudecortex.simulation.pgm_scenario import expected_log_move, fit_factor_model, simulate_scenario
from crudecortex.simulation.risk import (basel_zone, christoffersen_independence, kupiec_pof,
                                         validate_position, var_es)


@pytest.fixture(scope="module")
def garch_returns():
    rng = np.random.default_rng(1)
    n, om, a, b, nu = 2500, 0.05, 0.08, 0.90, 6.0
    h, y = om / (1 - a - b), np.empty(n)
    for t in range(n):
        y[t] = np.sqrt(h) * rng.standard_t(nu) * np.sqrt((nu - 2) / nu)
        h = om + a * y[t] ** 2 + b * h
    return y / 100


def test_garch_recovers_true_parameters(garch_returns):
    m = GarchModel("t", annual_drift=None).fit(garch_returns)
    assert abs((m.alpha + m.beta) - 0.98) < 0.02
    assert 4.0 < m.nu < 9.0


@pytest.mark.parametrize("key", list(MODEL_LABELS))
def test_models_simulate_positive_prices_and_shapes(key, garch_returns):
    res = run_simulation(garch_returns[-600:], SimulationConfig(model=key, s0=70, n_steps=10,
                                                                n_paths=1000, seed=3))
    assert res.paths.shape == (1000, 11)
    assert (res.paths > 0).all() and np.allclose(res.paths[:, 0], 70)


def test_same_seed_is_reproducible(garch_returns):
    cfg = SimulationConfig(model="garch_t", n_steps=5, n_paths=500, seed=11)
    a = run_simulation(garch_returns[-500:], cfg).paths
    b = run_simulation(garch_returns[-500:], cfg).paths
    assert np.array_equal(a, b)


def test_zero_drift_is_martingale_like(garch_returns):
    res = run_simulation(garch_returns[-800:], SimulationConfig(model="gbm", s0=100, n_steps=21,
                                                                n_paths=20000, seed=1))
    assert abs(np.median(np.log(res.terminal / 100))) < 0.01


def test_validation_rejects_bad_inputs():
    errs = validate_config(SimulationConfig(n_paths=10, n_steps=0, s0=-1), n_obs=5)
    assert len(errs) >= 4
    with pytest.raises(ValueError):
        run_simulation(np.zeros(10), SimulationConfig())


def test_position_stop_and_target_logic():
    P = np.array([[100, 101, 102, 103], [100, 97, 94, 99], [100, 95, 90, 120], [100, 100, 100, 100.0]])
    kw = dict(contracts=1, contract_size=1, capital=1000, commission_per_contract=0)
    e = apply_position(P, Position(side=1, stop_loss_pct=0.05, take_profit_pct=0.025, **kw))
    assert np.allclose(e["pnl"], [2.5, -5, -5, 0]) and list(e["stopped"]) == [False, True, True, False]
    s = apply_position(P, Position(side=-1, stop_loss_pct=0.05, **kw))
    assert np.allclose(s["pnl"], [-3, 1, -5, 0])


def test_var_es_and_tail_ordering():
    pnl = np.random.default_rng(0).normal(0, 1000, 100_000)
    v95, e95 = var_es(pnl, 0.95)
    v99, e99 = var_es(pnl, 0.99)
    assert 1600 < v95 < 1700 and e95 > v95 and v99 > v95 and e99 > v99


def test_position_validation():
    assert validate_position(Position(contracts=0), 70)
    assert not validate_position(Position(), 70)


def test_kupiec_and_basel():
    assert kupiec_pof(2, 250, 0.01)["p_value"] > 0.5
    assert kupiec_pof(15, 250, 0.01)["p_value"] < 0.001
    assert kupiec_pof(0, 250, 0.01)["p_value"] < 0.05
    assert christoffersen_independence(np.array(([0] * 8 + [1] * 3) * 10))["p_value"] < 0.05
    assert (basel_zone(3, 250), basel_zone(7, 250), basel_zone(12, 250)) == ("Green", "Yellow", "Red")


def test_rolling_backtest_runs(garch_returns):
    r = pd.Series(garch_returns, index=pd.bdate_range("2014-01-01", periods=len(garch_returns)))
    bt = rolling_var_backtest(r, "garch_t", alpha=0.01, train_window=500, test_obs=200, refit_every=20)
    assert bt["n_obs"] == 200 and 0 <= bt["n_exceed"] <= 15 and 0 <= bt["kupiec_p"] <= 1
    with pytest.raises(ValueError):
        rolling_var_backtest(r.iloc[:300], "gbm")


def test_pgm_factor_model_matches_research_blanket():
    rd = get_all()
    fm = fit_factor_model(rd.sterilized)
    assert set(fm.factors) == {"CPI_Energy", "NonOPEC_Prod", "USD_DXY"}
    assert fm.coef["USD_DXY"] < 0 < fm.coef["CPI_Energy"] and 0.3 < fm.r2 < 0.6
    mu0, _ = expected_log_move(fm, {})
    mu1, c = expected_log_move(fm, {"USD_DXY": 3.0})
    assert mu0 == 0 and mu1 < 0 and c["USD_DXY"] == mu1
    out = simulate_scenario(fm, 70, {"USD_DXY": 3.0}, 6, 2000, seed=1)
    assert np.median(out["paths"][:, -1]) < np.median(out["base_paths"][:, -1])
    with pytest.raises(ValueError):
        simulate_scenario(fm, -1, {})
