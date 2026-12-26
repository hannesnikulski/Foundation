from dataclasses import dataclass

import numpy as np

from foundation.optimization import ObjectiveModel, Problem


@dataclass(frozen=True)
class MeanVariance(ObjectiveModel):
    """Maximises the expected return minus a penalty for risk (variance).

    The higher the risk aversion, the higher the penalty.
    """

    risk_aversion: float = 5.0

    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        expected_return = weights @ problem.expected_returns
        variance = weights @ problem.covariance @ weights
        return self.risk_aversion / 2 * variance - expected_return
