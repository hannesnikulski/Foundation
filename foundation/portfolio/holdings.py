from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from enum import StrEnum


class Unit(StrEnum):
    """What the user enters for each asset. The values are the CSV column names."""

    PERCENT = "Weight"
    AMOUNT = "Amount"  # in EUR


@dataclass(frozen=True)
class Holdings:
    """The value per asset, as entered. Every change returns a new object."""

    values: dict[str, float] = field(default_factory=dict)
    unit: Unit = Unit.PERCENT
    last_amount: float | None = None  # total in EUR before switching to percent

    @property
    def total(self) -> float:
        return sum(self.values.values())

    @property
    def weights(self) -> dict[str, float]:
        """Fractions that sum to 1. Empty if nothing has been entered yet."""
        total = self.total
        if total == 0:
            return {}
        return {asset: value / total for asset, value in self.values.items()}

    def with_assets(self, assets: Iterable[str]) -> Holdings:
        """Keeps the values of the remaining assets. New ones start at 0."""
        values = {asset: self.values.get(asset, 0.0) for asset in assets}
        if self.unit == Unit.PERCENT and len(values) == 1:
            values = dict.fromkeys(values, 100.0)
        return replace(self, values=values)

    def with_value(self, asset: str, value: float) -> Holdings:
        return replace(self, values=self.values | {asset: value})

    def with_equal_weights(self) -> Holdings:
        total = 100.0 if self.unit == Unit.PERCENT else self.total
        return self._with_shares(
            dict.fromkeys(self.values, 1 / len(self.values)), total
        )

    def converted_to(self, unit: Unit) -> Holdings:
        """The same portfolio in the other unit."""
        if unit == self.unit:
            return self
        if unit == Unit.PERCENT:
            converted = replace(self, unit=unit, last_amount=self.total or None)
            total = 100.0
        else:
            converted = replace(self, unit=unit)
            # Without a known amount, 60 % simply becomes 60 EUR.
            total = self.last_amount or self.total
        return converted._with_shares(self.weights, total) if self.total else converted

    def _with_shares(self, shares: dict[str, float], total: float) -> Holdings:
        values = {asset: share * total for asset, share in shares.items()}
        if self.unit == Unit.AMOUNT:  # percentages stay exact, so they add up to 100
            values = {asset: round(value, 2) for asset, value in values.items()}
        return replace(self, values=values)
