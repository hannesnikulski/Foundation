import sys
from dataclasses import dataclass
from types import ModuleType

import numpy as np
import pandas as pd
import pytest

import models
from foundation.optimization import LinearLimit, Problem
from foundation.optimization.builtin import MaximumSharpe, MinimumVariance
from foundation.optimization.discovery import discover_models
from foundation.optimization.frontier import get_efficient_frontier
from foundation.optimization.returns import to_monthly_returns
from models.mean_variance import MeanVariance
from models.risk_parity import RiskParity

ASSETS = list("ABCD")
US = pd.Series({"A": 0.9, "B": 0.5, "C": 0.1})  # D has none
RISK_FREE = 0.02
LIMITS = {
    "none": (),
    "maximum": (LinearLimit("US", US, maximum=0.2),),
    "minimum": (LinearLimit("US", US, minimum=0.7),),
    "both": (
        LinearLimit("US", US, 0.3, 0.4),
        LinearLimit("Tech", pd.Series({"B": 1.0, "D": 0.5}), 0.2, 0.6),
    ),
}


@pytest.fixture(scope="module")
def returns() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    market = rng.normal(0.006, 0.04, (120, 1))
    own = rng.normal([0.004, 0.0, 0.002, 0.001], [0.03, 0.01, 0.02, 0.005], (120, 4))
    return pd.DataFrame(market * [1.2, 1.0, 0.8, 0.2] + own, columns=ASSETS)


@pytest.fixture(params=LIMITS.values(), ids=LIMITS.keys())
def problem(returns, request) -> Problem:
    return Problem(returns, RISK_FREE, request.param)


@pytest.fixture
def candidates(problem) -> list[np.ndarray]:
    """Many portfolios within the limits."""
    weights = np.random.default_rng(2).dirichlet(np.full(4, 0.7), 20_000)
    meets = np.ones(len(weights), dtype=bool)
    for limit in problem.limits:
        values = weights @ limit.get_coefficients(problem.assets)
        meets &= (values >= limit.minimum) & (values <= limit.maximum)
    assert meets.sum() > 50
    return list(weights[meets])


def assert_valid(portfolio, problem):
    assert portfolio.weights.sum() == pytest.approx(1)
    assert portfolio.weights.min() >= 0
    for limit in problem.limits:
        value = portfolio.weights @ limit.get_coefficients(problem.assets)
        assert limit.minimum - 1e-6 <= value <= limit.maximum + 1e-6


def test_no_portfolio_has_less_variance(problem, candidates):
    best = MinimumVariance().optimize(problem)
    assert_valid(best, problem)
    others = [problem.evaluate(weights).variance for weights in candidates]
    assert best.variance <= min(others) + 1e-9


def test_no_portfolio_has_a_higher_sharpe_ratio(problem, candidates):
    best = MaximumSharpe().optimize(problem)
    assert_valid(best, problem)
    others = [problem.evaluate(weights).sharpe(RISK_FREE) for weights in candidates]
    assert best.sharpe(RISK_FREE) >= max(others) - 1e-6


@pytest.mark.parametrize("model", [MeanVariance(), RiskParity()])
def test_custom_models_beat_random_portfolios(model, problem, candidates):
    best = model.optimize(problem)
    assert_valid(best, problem)
    others = min(model.objective(weights, problem) for weights in candidates)
    assert model.objective(best.weights.to_numpy(), problem) <= others + 1e-6


def test_risk_parity_without_limits_is_exact(returns):
    problem = Problem(returns)
    weights = RiskParity().optimize(problem).weights.to_numpy()
    risks = weights * (problem.covariance @ weights)
    assert risks / risks.sum() == pytest.approx(np.full(4, 0.25), abs=1e-3)


def test_frontier_is_the_lowest_risk_per_return(problem, candidates):
    frontier = get_efficient_frontier(problem)
    for portfolio in frontier:
        assert_valid(portfolio, problem)
    expected = [p.expected_return for p in frontier]
    volatility = [p.volatility for p in frontier]
    assert np.all(np.diff(expected) > 0)
    assert np.all(np.diff(volatility) > -1e-7)
    for other in map(problem.evaluate, candidates):
        if other.expected_return >= expected[0]:
            lowest = np.interp(other.expected_return, expected, volatility)
            assert other.volatility >= lowest - 1e-4


def test_limits_never_improve_the_frontier(problem):
    free = get_efficient_frontier(problem.without_limits())
    expected = [p.expected_return for p in free]
    volatility = [p.volatility for p in free]
    for portfolio in get_efficient_frontier(problem):
        if portfolio.expected_return >= expected[0]:
            lowest = np.interp(portfolio.expected_return, expected, volatility)
            assert portfolio.volatility >= lowest - 1e-4


@pytest.mark.parametrize(
    "limits",
    [
        (LinearLimit("US", US, minimum=0.95),),
        (LinearLimit("US", US, maximum=0.1), LinearLimit("B", US, minimum=0.2)),
    ],
)
def test_impossible_limits(returns, limits):
    problem = Problem(returns, RISK_FREE, limits)
    assert not problem.is_feasible
    assert MinimumVariance().optimize(problem) is None
    assert get_efficient_frontier(problem) == []


def test_limit_that_every_portfolio_meets_changes_nothing(returns):
    everything = LinearLimit("All", pd.Series(1.0, index=ASSETS), minimum=1.0)
    limited = MinimumVariance().optimize(Problem(returns, limits=(everything,)))
    free = MinimumVariance().optimize(Problem(returns))
    assert limited.variance == pytest.approx(free.variance)


def test_no_maximum_sharpe_below_the_risk_free_rate(returns):
    assert MaximumSharpe().optimize(Problem(returns, risk_free=0.9)) is None


def test_monthly_returns_use_complete_common_months():
    days = pd.date_range("2024-01-01", "2024-04-15")
    a = pd.Series(np.arange(1.0, len(days) + 1), days)
    returns = to_monthly_returns({"A": a, "B": a["2024-02-01":]})
    assert returns.index.strftime("%Y-%m").tolist() == ["2024-03"]


def test_discovery_finds_builtin_and_custom_models():
    found = discover_models(models)
    assert not found.errors
    assert list(found.models) == [
        "Minimum variance",
        "Maximum Sharpe",
        "Mean variance",
        "Risk parity",
    ]


def test_every_model_has_a_description():
    for model in discover_models(models).models.values():
        assert model.get_description() not in ("", "No description.")


def test_generated_docstring_is_not_a_description():
    @dataclass(frozen=True)
    class Undocumented(MinimumVariance):
        parameter: float = 1.0

    assert Undocumented.get_description() == "No description."


def test_broken_model_file_is_reported(tmp_path, monkeypatch):
    (tmp_path / "broken.py").write_text("1 / 0")
    package = ModuleType("broken_models")
    package.__path__ = [str(tmp_path)]
    monkeypatch.setitem(sys.modules, "broken_models", package)
    found = discover_models(package)
    assert found.errors == {
        "broken_models.broken": "ZeroDivisionError: division by zero"
    }
    assert "Minimum variance" in found.models
