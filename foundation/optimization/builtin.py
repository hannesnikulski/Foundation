"""The models that are always available."""

from dataclasses import dataclass

import numpy as np

from foundation.optimization.model import ObjectiveModel
from foundation.optimization.problem import Problem


@dataclass(frozen=True)
class MinimumVariance(ObjectiveModel):
    """Minimises the risk (variance), whatever the expected return."""

    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        return float(weights @ problem.covariance @ weights) / _get_scale(problem)

    def gradient(self, weights: np.ndarray, problem: Problem) -> np.ndarray:
        return 2 * problem.covariance @ weights / _get_scale(problem)


@dataclass(frozen=True)
class MaximumSharpe(ObjectiveModel):
    """Maximises the return above the risk-free rate per unit of risk.

    This is the Sharpe ratio.
    """

    @classmethod
    def get_name(cls) -> str:
        return "Maximum Sharpe"

    def find_weights(self, problem: Problem) -> np.ndarray | None:
        best = problem.highest_return
        if best is None or best.expected_return <= problem.risk_free:
            return None
        return super().find_weights(problem)

    def get_start(self, problem: Problem) -> np.ndarray:
        # Above the risk-free rate, every local maximum is also the global one.
        assert problem.highest_return is not None
        return problem.highest_return.weights.to_numpy()

    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        excess = weights @ (problem.expected_returns - problem.risk_free)
        return -float(excess / np.sqrt(weights @ problem.covariance @ weights))

    def gradient(self, weights: np.ndarray, problem: Problem) -> np.ndarray:
        excess_returns = problem.expected_returns - problem.risk_free
        risks = problem.covariance @ weights
        volatility = np.sqrt(weights @ risks)
        excess = weights @ excess_returns
        return excess * risks / volatility**3 - excess_returns / volatility


def _get_scale(problem: Problem) -> float:
    """Brings variances close to 1, where the solver is most precise."""
    return float(problem.covariance.diagonal().mean()) or 1.0
