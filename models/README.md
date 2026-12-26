# Custom optimisation models

Every model in this folder appears on the Optimization page. To add one, create a
Python file here and reload the app. There are two base classes:

- `ObjectiveModel`: define `objective`, a function of the weights to minimise. The
  solver takes care of the weights and the limits on countries, sectors and assets.
- `Model`: define `find_weights` and calculate the weights yourself. They must meet
  `problem.constraints`.

```python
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
```

- The name in the app comes from the class name. The description is the first
  paragraph of the docstring, so say there what the model optimises for.
- Dataclass fields of the type `float`, `int`, `bool` or `str` become inputs in the
  app. Give each one a default value.
- `problem` contains `returns` (monthly), `expected_returns`, `covariance`,
  `risk_free` (all per year), `assets` and `limits`. Arrays are in the order of
  `problem.assets`.
- Optional methods of `ObjectiveModel`: `gradient` makes the solver faster and more
  exact, `get_constraints` adds constraints, `get_start` changes where it starts.
