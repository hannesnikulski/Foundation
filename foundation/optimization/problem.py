import math
from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np
import pandas as pd
from scipy.optimize import LinearConstraint

from foundation.optimization.limits import LinearLimit
from foundation.optimization.returns import MONTHS_PER_YEAR
from foundation.optimization.solver import maximize_linear, minimize_objective


@dataclass(frozen=True)
class Portfolio:
    """Weights with their risk and return per year."""

    weights: pd.Series  # fraction per asset
    expected_return: float
    variance: float

    @property
    def volatility(self) -> float:
        return math.sqrt(self.variance)

    def sharpe(self, risk_free: float) -> float:
        if self.variance == 0:
            return math.nan
        return (self.expected_return - risk_free) / self.volatility


@dataclass(frozen=True)
class Problem:
    """Everything that a model may use. It is the same for all models.

    Weights are between 0 and 1, sum to 1 and meet the limits.
    """

    returns: pd.DataFrame  # monthly, one column per asset
    risk_free: float = 0.0  # per year
    limits: tuple[LinearLimit, ...] = ()

    @property
    def assets(self) -> pd.Index:
        return self.returns.columns

    @cached_property
    def expected_returns(self) -> np.ndarray:
        """Per year, in the order of the assets."""
        return self.returns.mean().to_numpy() * MONTHS_PER_YEAR

    @cached_property
    def covariance(self) -> np.ndarray:
        """Per year, in the order of the assets."""
        return self.returns.cov().to_numpy() * MONTHS_PER_YEAR

    @cached_property
    def constraints(self) -> list[LinearConstraint]:
        """The sum of the weights and the limits.

        Limits that every portfolio meets are left out. They could contradict the
        sum by a rounding error, which confuses the solver.
        """
        total = LinearConstraint(np.ones(len(self.assets)), 1, 1)
        return [total] + [
            limit.to_constraint(self.assets)
            for limit in self.limits
            if not limit.is_always_met(self.assets)
        ]

    @cached_property
    def highest_return(self) -> Portfolio | None:
        """None if no portfolio meets the limits."""
        weights = maximize_linear(self.expected_returns, self.constraints)
        return None if weights is None else self.evaluate(weights)

    @property
    def is_feasible(self) -> bool:
        return self.highest_return is not None

    @cached_property
    def balanced_weights(self) -> np.ndarray:
        """The weights closest to equal ones. A good start for the solver."""
        if self.highest_return is None:
            raise ValueError("No portfolio meets the limits")
        equal = 1 / len(self.assets)
        return minimize_objective(
            lambda weights: ((weights - equal) ** 2).sum(),
            start=self.highest_return.weights.to_numpy(),
            constraints=self.constraints,
            gradient=lambda weights: 2 * (weights - equal),
        )

    def without_limits(self) -> Problem:
        return replace(self, limits=())

    def evaluate(self, weights: np.ndarray | pd.Series) -> Portfolio:
        """Risk and return of any weights, even if they don't meet the limits."""
        if isinstance(weights, pd.Series):
            weights = weights.reindex(self.assets).fillna(0).to_numpy(dtype=float)
        # The solver can miss the bounds and the sum by a rounding error.
        weights = np.clip(weights, 0, None)
        weights = weights / weights.sum()
        return Portfolio(
            weights=pd.Series(weights, index=self.assets),
            expected_return=float(weights @ self.expected_returns),
            variance=max(float(weights @ self.covariance @ weights), 0.0),
        )
