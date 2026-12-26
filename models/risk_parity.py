from dataclasses import dataclass

import numpy as np

from foundation.optimization import ObjectiveModel, Problem


@dataclass(frozen=True)
class RiskParity(ObjectiveModel):
    """Spreads the risk evenly: every asset contributes the same share of it.

    It ignores expected returns, which are the hardest input to estimate.
    """

    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        contributions = weights * (problem.covariance @ weights)
        shares = contributions / contributions.sum()
        return ((shares - 1 / len(weights)) ** 2).sum()
