"""Reads and writes assets in the local database."""

from collections.abc import Iterable, Sequence

import pandas as pd
from sqlalchemy import Engine, delete, insert, or_, select
from sqlalchemy.orm import Session, sessionmaker

from foundation.assets import (
    AssetInfo,
    AssetSummary,
    AssetType,
    Holding,
    Part,
    PriceHistory,
)
from foundation.data.stored import Stored, utc_now
from foundation.data.tables import (
    AssetRow,
    CatalogRow,
    CountryRow,
    HistoryRow,
    HoldingRow,
    QuoteRow,
    SectorRow,
)


class AssetRepository:
    """The only place that knows the database tables."""

    def __init__(self, engine: Engine) -> None:
        self._sessions = sessionmaker(engine)

    def get_info(self, asset_id: str) -> Stored[AssetInfo] | None:
        with self._sessions() as session:
            row = session.get(AssetRow, asset_id)
            return Stored(_to_info(row), row.updated_at) if row else None

    def save_info(self, info: AssetInfo) -> None:
        with self._sessions.begin() as session:
            row = _to_row(info)
            row.isin = _choose_isin(session, info)
            session.merge(row)

    def get_history(self, asset_id: str) -> Stored[PriceHistory] | None:
        with self._sessions() as session:
            history = session.get(HistoryRow, asset_id)
            if history is None:
                return None
            quotes = session.execute(
                select(QuoteRow.day, QuoteRow.quote)
                .where(QuoteRow.asset_id == asset_id)
                .order_by(QuoteRow.day)
            ).all()
        dates, values = zip(*quotes)
        series = pd.Series(values, index=pd.DatetimeIndex(dates), dtype=float)
        return Stored(PriceHistory(series, history.currency), history.updated_at)

    def save_history(self, asset_id: str, history: PriceHistory) -> None:
        """Replaces all quotes, because a dividend changes the earlier ones."""
        quotes = history.quotes.dropna()
        quotes = quotes[~quotes.index.duplicated(keep="last")]
        if quotes.empty:
            raise ValueError("The price history is empty")
        rows = [
            {"asset_id": asset_id, "day": day.date(), "quote": float(quote)}
            for day, quote in quotes.items()
        ]
        with self._sessions.begin() as session:
            session.merge(
                HistoryRow(
                    asset_id=asset_id, currency=history.currency, updated_at=utc_now()
                )
            )
            session.flush()
            session.execute(delete(QuoteRow).where(QuoteRow.asset_id == asset_id))
            session.execute(insert(QuoteRow), rows)

    def get_catalog(self) -> Stored[list[AssetSummary]] | None:
        with self._sessions() as session:
            rows = session.scalars(select(CatalogRow).order_by(CatalogRow.position))
            rows = rows.all()
        if not rows:
            return None
        assets = [AssetSummary(row.id, row.name, row.ticker) for row in rows]
        return Stored(assets, rows[0].updated_at)

    def save_catalog(self, assets: Sequence[AssetSummary]) -> None:
        if not assets:
            raise ValueError("The list of assets is empty")
        now = utc_now()
        rows = [
            {
                "id": asset.id,
                "position": position,
                "name": asset.name,
                "ticker": asset.ticker,
                "updated_at": now,
            }
            for position, asset in enumerate(assets)
        ]
        with self._sessions.begin() as session:
            session.execute(delete(CatalogRow))
            session.execute(insert(CatalogRow), rows)

    def list_known(self) -> list[AssetSummary]:
        """All assets whose data has been fetched before."""
        with self._sessions() as session:
            rows = session.scalars(select(AssetRow).order_by(AssetRow.name))
            return [_to_summary(row) for row in rows]

    def find(self, identifier: str) -> AssetSummary | None:
        """The asset with this ID or ISIN."""
        with self._sessions() as session:
            asset = session.scalar(
                select(AssetRow)
                .where(or_(AssetRow.id == identifier, AssetRow.isin == identifier))
                .limit(1)
            )
            row = asset or session.get(CatalogRow, identifier)
            return _to_summary(row) if row else None


def _choose_isin(session: Session, info: AssetInfo) -> str | None:
    """Keep a known ISIN, and never give the same one to two listings of a stock."""
    if info.isin is None:
        return session.scalar(select(AssetRow.isin).where(AssetRow.id == info.id))
    owner = session.scalar(select(AssetRow.id).where(AssetRow.isin == info.isin))
    return info.isin if owner in (None, info.id) else None


def _to_summary(row: AssetRow | CatalogRow) -> AssetSummary:
    return AssetSummary(row.id, row.name, row.ticker)


def _to_info(row: AssetRow) -> AssetInfo:
    return AssetInfo(
        id=row.id,
        name=row.name,
        type=AssetType(row.type),
        isin=row.isin,
        ticker=row.ticker,
        countries=tuple(Part(part.name, part.share) for part in row.countries),
        sectors=tuple(Part(part.name, part.share) for part in row.sectors),
        holdings=tuple(
            Holding(part.name, part.share, part.holding_id) for part in row.holdings
        ),
    )


def _to_row(info: AssetInfo) -> AssetRow:
    return AssetRow(
        id=info.id,
        name=info.name,
        type=info.type.value,
        ticker=info.ticker,
        updated_at=utc_now(),
        countries=_to_part_rows(CountryRow, info.countries),
        sectors=_to_part_rows(SectorRow, info.sectors),
        holdings=[
            HoldingRow(
                position=position,
                name=holding.name,
                share=holding.share,
                holding_id=holding.id,
            )
            for position, holding in enumerate(info.holdings)
        ],
    )


def _to_part_rows[Row: (CountryRow, SectorRow)](
    row_type: type[Row], parts: Iterable[Part]
) -> list[Row]:
    return [
        row_type(position=position, name=part.name, share=part.share)
        for position, part in enumerate(parts)
    ]
