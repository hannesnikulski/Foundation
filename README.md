# Foundation: portfolio analysis and optimization

Foundation is a [Streamlit](https://streamlit.io) app that shows what a portfolio of
ETFs and stocks really consists of, and how its weights could be improved. It runs on
your own computer and stores its data in a local database.

## Purpose

A few ETFs and stocks can hide a lot of overlap: several funds may hold the same
companies, or most of the money may depend on one country. Foundation helps to answer
three questions:

1. **What do I own?** It looks through every ETF and adds up countries, sectors and
   companies across the whole portfolio.
2. **Is the risk worth it?** It compares the portfolio with the efficient frontier, the
   lowest possible risk for each expected return.
3. **What would be better?** It calculates optimized portfolios that respect your own
   limits, such as at most 40% United States.

## Features

**Portfolio**

- Select from more than 4,000 ETFs, and search for stocks by name, symbol or ISIN.
- Enter percentages or amounts in EUR, and switch between the two.
- Export the portfolio to a CSV file and import it again.

**Overview**

- See the distribution of countries, sectors and the ten largest holdings.
- Click a row to see how much each asset contributes to it.
- Compare your portfolio with the optimized ones.

**Optimization**

- Explore the efficient frontier together with your assets and portfolios in an
  interactive chart.
- Calculate the minimum variance and maximum Sharpe ratio portfolios, or use one of the
  included custom models: mean-variance and risk parity.
- Set a minimum and maximum share for countries, sectors and individual assets.
- Add your own optimization models in Python.

**Data**

- Data comes from [justETF](https://www.justetf.com) for ETFs and
  [Yahoo Finance](https://finance.yahoo.com) for stocks, converted to EUR with
  dividends reinvested.
- It is stored locally and updated automatically. If a source is unavailable, the app
  continues with the stored data.

## Installation

You need [Git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/). The project
uses Python 3.14, which uv downloads if it is missing.

```shell
git clone <repository-url> foundation
cd foundation
uv sync
```

## Usage

```shell
uv run streamlit run app.py
```

The app opens at <http://localhost:8501>. The first start takes a few seconds longer,
because the list of ETFs is downloaded.

1. **Portfolio:** select your assets and enter how much of each you hold.
2. **Overview:** check the distribution of countries, sectors and holdings.
3. **Optimization:** choose a period, models and limits. The optimized portfolios are
   then also available in the overview.

The current portfolio is lost when the browser page is reloaded, so export it to keep
it. The CSV file has the column `ID`, and either `Weight` (in percent) or `Amount` (in
EUR). The ID is the ISIN of an ETF, or the Yahoo symbol or ISIN of a stock:

```csv
ID,Weight
IE00B3RBWM25,70
IE00B4K48X80,20
SAP.DE,10
```

### Configuration

| Setting | Default | Where to change it |
|---|---|---|
| Database | `data/foundation.db` | Environment variable `FOUNDATION_DATABASE_URL`, an SQLAlchemy URL |
| Maximum age of prices | 1 day | `MaxAge` in `foundation/config.py` |
| Maximum age of the ETF list | 7 days | `MaxAge` in `foundation/config.py` |
| Maximum age of asset information | 30 days | `MaxAge` in `foundation/config.py` |

## Project structure

```text
app.py               Entry point and navigation
app_pages/           The three pages: portfolio, overview, optimization
models/              Custom optimization models
foundation/
├── assets.py        Data types for assets, independent of their source
├── config.py        Settings
├── data/            Database, data providers, and the service that combines them
├── portfolio/       Weights and amounts, CSV files, look-through of ETFs
├── optimization/    Problem, limits, solver, efficient frontier, built-in models
└── ui/              Streamlit components that the pages consist of
tests/               Tests, including the whole app with a fake data provider
```

Only `app.py`, `app_pages/` and `foundation/ui/` depend on Streamlit. Everything else can be
used and tested without the app.

Data flows in one direction: a page asks the `AssetService` for an asset. The service
reads it from the database, and only calls a provider if the data is missing or too
old. ETFs are identified by their ISIN and stocks by their Yahoo symbol, because Yahoo
Finance does not provide ISINs.

## Extending

### Optimization models

Create a file in `models/`. The app finds the model by itself, shows its docstring as
the description, and turns its parameters into inputs. Limits are applied
automatically.

```python
from dataclasses import dataclass

import numpy as np

from foundation.optimization import ObjectiveModel, Problem


@dataclass(frozen=True)
class Diversified(ObjectiveModel):
    """Minimizes risk, with a penalty for large positions."""

    penalty: float = 0.1

    def objective(self, weights: np.ndarray, problem: Problem) -> float:
        variance = weights @ problem.covariance @ weights
        return variance + self.penalty * (weights**2).sum()
```

See [models/README.md](models/README.md) for all options.

### Data providers

Subclass `Provider` from `foundation/data/providers/base.py` in a new file, and add it to
`PROVIDERS` in `foundation/data/providers/__init__.py`.

### Constraints

Every limit is a `LinearLimit`: one coefficient per asset, a minimum and a maximum. Pass
any number of them to `Problem`. `foundation/ui/limits_form.py` shows how this is done for
countries, sectors and assets.

## Development

```shell
uv run pytest
```

The tests work offline and use a temporary database.

## Limitations

- Expected returns and risks are based on past monthly returns, which are a weak guide
  to the future.
- justETF only lists the ten largest holdings of an ETF and groups small countries and
  sectors as "Other". Actual shares can therefore be higher than shown, also when a
  limit is set.
- Neither justETF nor Yahoo Finance offers an official interface for this data. Changes
  to their websites can interrupt updates.

## Disclaimer

This project is a tool for personal analysis and not investment advice.
