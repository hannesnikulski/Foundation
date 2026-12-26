"""Finds weights between 0 and 1 that meet linear constraints."""

from collections.abc import Callable, Sequence

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp, minimize

INFEASIBLE = 2  # status of `milp`

type Objective = Callable[[np.ndarray], float]
type Gradient = Callable[[np.ndarray], np.ndarray]


class OptimizationError(Exception):
    """The solver did not find a solution, although there should be one."""


def minimize_objective(
    objective: Objective,
    start: np.ndarray,
    constraints: Sequence[LinearConstraint],
    gradient: Gradient | None = None,
) -> np.ndarray:
    """Follows the slope from `start`, so it can end in a local minimum."""
    result = minimize(
        objective,
        x0=start,
        jac=gradient,
        method="SLSQP",
        bounds=Bounds(0, 1),
        constraints=constraints,
        options={"ftol": 1e-12, "maxiter": 1000},
    )
    if not result.success:
        raise OptimizationError(result.message)
    return result.x


def maximize_linear(
    values: np.ndarray, constraints: Sequence[LinearConstraint]
) -> np.ndarray | None:
    """Weights with the highest `values @ weights`, or None if there are none."""
    result = milp(-values, bounds=Bounds(0, 1), constraints=constraints)
    if result.status == INFEASIBLE:
        return None
    if not result.success:
        raise OptimizationError(result.message)
    return result.x
