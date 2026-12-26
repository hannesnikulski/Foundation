"""Base classes of all optimisation models. See models/README.md for a guide."""

import re
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import LinearConstraint

from foundation.optimization.problem import Portfolio, Problem
from foundation.optimization.solver import minimize_objective


@dataclass(frozen=True)
class Model(ABC):
    """A way to choose the weights of a portfolio.

    Parameters are dataclass fields with a default value.
    """

    @classmethod
    def get_name(cls) -> str:
        """`RiskParity` becomes `Risk parity`."""
        return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", cls.__name__).capitalize()

    @classmethod
    def get_description(cls) -> str:
        """What the model optimises for: the first paragraph of the docstring."""
        text = cls.__doc__ or ""
        if text.startswith(f"{cls.__name__}("):  # added by `dataclass` if missing
            return "No description."
        return " ".join(text.partition("\n\n")[0].split())

    @abstractmethod
    def find_weights(self, problem: Problem) -> np.ndarray | None:
        """Weights in the order of `problem.assets`, or None without a solution.

        They must meet `problem.constraints`. This is only called if that is possible.
        """

    def optimize(self, problem: Problem) -> Portfolio | None:
        """The portfolio of this model, or None if there is none."""
        weights = self.find_weights(problem) if problem.is_feasible else None
        return None if weights is None else problem.evaluate(weights)


@dataclass(frozen=True)
class ObjectiveModel(Model):
    """A model that minimises a function of the weights.

    The solver follows the slope, so the objective should be smooth. If it has
    several minima, the result can be a local one.
    """

    @abstractmethod
    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        """The value to minimise."""

    def gradient(self, weights: np.ndarray, problem: Problem) -> np.ndarray | None:
        """Slope of the objective per weight. Optional, but faster and more exact."""
        return None

    def get_start(self, problem: Problem) -> np.ndarray:
        """Where the solver starts. The weights should meet the constraints."""
        return problem.balanced_weights

    def get_constraints(self, problem: Problem) -> Sequence[LinearConstraint]:
        """Override this to add constraints of the model itself."""
        return problem.constraints

    def find_weights(self, problem: Problem) -> np.ndarray | None:
        has_gradient = type(self).gradient is not ObjectiveModel.gradient
        return minimize_objective(
            lambda weights: self.objective(weights, problem),
            start=self.get_start(problem),
            constraints=self.get_constraints(problem),
            gradient=(lambda weights: self.gradient(weights, problem))
            if has_gradient
            else None,
        )
