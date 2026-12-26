from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import LinearConstraint


@dataclass(frozen=True)
class LinearLimit:
    """Keeps `coefficients @ weights` between a minimum and a maximum.

    With the share of a country in each asset as coefficients, this limits the
    country's share in the portfolio.
    """

    name: str
    coefficients: pd.Series  # per asset, missing means 0
    minimum: float = -np.inf
    maximum: float = np.inf

    def get_coefficients(self, assets: pd.Index) -> np.ndarray:
        return self.coefficients.reindex(assets).fillna(0).to_numpy(dtype=float)

    def get_reachable(self, assets: pd.Index) -> tuple[float, float]:
        """Lowest and highest value of any portfolio of these assets."""
        coefficients = self.get_coefficients(assets)
        return float(coefficients.min()), float(coefficients.max())

    def is_reachable(self, assets: pd.Index) -> bool:
        """Whether a portfolio can meet this limit if there are no others."""
        lowest, highest = self.get_reachable(assets)
        return lowest <= self.maximum and highest >= self.minimum

    def is_always_met(self, assets: pd.Index) -> bool:
        lowest, highest = self.get_reachable(assets)
        return lowest >= self.minimum and highest <= self.maximum

    def to_constraint(self, assets: pd.Index) -> LinearConstraint:
        return LinearConstraint(
            self.get_coefficients(assets), self.minimum, self.maximum
        )
