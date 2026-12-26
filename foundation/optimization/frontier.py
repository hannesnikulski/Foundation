from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import LinearConstraint

from foundation.optimization.builtin import MinimumVariance
from foundation.optimization.problem import Portfolio, Problem

SAME_RETURN = 1e-9


@dataclass(frozen=True)
class TargetReturn(MinimumVariance):
    """The lowest risk for a given expected return.

    `progress` is the position between the minimum variance (0) and the highest
    return (1).
    """

    lowest: Portfolio
    highest: Portfolio
    progress: float

    def get_start(self, problem: Problem) -> np.ndarray:
        # A mix of two portfolios within the limits is also within the limits.
        lowest, highest = self.lowest.weights, self.highest.weights
        return (lowest + self.progress * (highest - lowest)).to_numpy()

    def get_constraints(self, problem: Problem) -> Sequence[LinearConstraint]:
        target = float(self.get_start(problem) @ problem.expected_returns)
        distance = problem.expected_returns - target
        distance = distance / np.abs(distance).max()
        return [*problem.constraints, LinearConstraint(distance, 0, 0)]


def get_efficient_frontier(problem: Problem, points: int = 40) -> list[Portfolio]:
    """Portfolios from the minimum variance to the highest return.

    Empty if no portfolio meets the limits.
    """
    lowest = MinimumVariance().optimize(problem)
    highest = problem.highest_return
    if lowest is None or highest is None:
        return []
    if highest.expected_return - lowest.expected_return < SAME_RETURN:
        return [lowest]
    models = [
        TargetReturn(lowest, highest, progress)
        for progress in np.linspace(0, 1, points)[1:-1]
    ]
    between = [portfolio for m in models if (portfolio := m.optimize(problem))]
    return [lowest, *between, highest]
