"""Save and load a portfolio as a CSV file with the columns ID, Name and Weight.

Instead of Weight (in percent), the file can have the column Amount (in EUR).
The ID is the ISIN of an ETF, or the symbol or ISIN of a stock. In older files the
column is called ISIN.
"""

import io
from collections.abc import Mapping

import pandas as pd

from foundation.portfolio.holdings import Holdings, Unit


class PortfolioFileError(Exception):
    """The file is not a valid portfolio. The message is meant for the user."""


def write_portfolio(holdings: Holdings, names: Mapping[str, str]) -> bytes:
    """The names are only for the reader."""
    table = pd.DataFrame(
        {
            "ID": list(holdings.values),
            "Name": [names.get(asset, asset) for asset in holdings.values],
            holdings.unit.value: list(holdings.values.values()),
        }
    )
    # The byte order mark makes Excel read special characters correctly.
    return table.to_csv(index=False).encode("utf-8-sig")


def read_portfolio(content: bytes) -> Holdings:
    """The IDs are not checked, because that needs a provider."""
    table = _read_table(content)
    if "ID" not in table.columns:
        table = table.rename(columns={"ISIN": "ID"})
    unit = Unit.AMOUNT if Unit.AMOUNT in table.columns else Unit.PERCENT
    if "ID" not in table.columns or unit not in table.columns:
        raise PortfolioFileError("It needs the column ID, and Weight or Amount.")
    table = table.dropna(how="all")
    if table.empty:
        raise PortfolioFileError("The file contains no assets.")

    ids = _read_ids(table["ID"])
    values = _read_values(table[unit], unit, ids)
    return Holdings(dict(zip(ids, values.astype(float).tolist())), unit)


def _read_table(content: bytes) -> pd.DataFrame:
    # Only names can contain special characters, and they are not used.
    text = content.decode("utf-8-sig", errors="replace")
    # Excel saves semicolons and decimal commas in some countries.
    separator = ";" if ";" in text.partition("\n")[0] else ","
    try:
        return pd.read_csv(
            io.StringIO(text),
            sep=separator,
            dtype=str,
            # Otherwise symbols like NA would count as missing.
            keep_default_na=False,
            na_values=[""],
        )
    except ValueError as error:  # includes pandas' parser errors
        raise PortfolioFileError("The file is not a valid CSV file.") from error


def _read_ids(column: pd.Series) -> pd.Series:
    ids = column.fillna("").str.strip().str.upper()
    if (ids == "").any():
        raise PortfolioFileError("Every row needs an ID.")
    if ids.duplicated().any():
        duplicates = ids[ids.duplicated()].unique()
        raise PortfolioFileError(f"Listed more than once: {', '.join(duplicates)}.")
    return ids


def _read_values(column: pd.Series, unit: Unit, ids: pd.Series) -> pd.Series:
    entries = column.str.strip()
    values = pd.to_numeric(entries.str.replace(",", "."), errors="coerce")
    if unit == Unit.AMOUNT:
        # 1.234 could mean 1234 or 1.23, so don't guess.
        thousands = entries.str.contains(r"[.,]\d{3}(?!\d)", na=False)
        invalid = thousands | ~values.between(0, 1e12)
        rule = "a number in EUR without thousands separators"
    else:
        invalid = ~values.between(0, 100)  # also true for missing numbers
        rule = "a number from 0 to 100"
    if invalid.any():
        raise PortfolioFileError(
            f"The {unit.lower()} must be {rule}: {', '.join(ids[invalid])}."
        )
    return values
