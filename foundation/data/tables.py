"""Database tables."""

from datetime import UTC, date, datetime
from typing import ClassVar

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from foundation.data.stored import utc_now


class UtcDateTime(TypeDecorator[datetime]):
    """SQLite does not store time zones, so everything is converted to UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value and value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return value and value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: UtcDateTime}


class PartColumns:
    """Columns of everything that an asset consists of."""

    asset_id: Mapped[str] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    share: Mapped[float]


class CountryRow(PartColumns, Base):
    __tablename__ = "asset_countries"


class SectorRow(PartColumns, Base):
    __tablename__ = "asset_sectors"


class HoldingRow(PartColumns, Base):
    __tablename__ = "asset_holdings"

    holding_id: Mapped[str | None]


class AssetRow(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(primary_key=True)
    isin: Mapped[str | None] = mapped_column(String(12), unique=True)
    name: Mapped[str]
    type: Mapped[str]
    ticker: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime]

    countries: Mapped[list[CountryRow]] = relationship(
        cascade="all, delete-orphan", order_by=CountryRow.position
    )
    sectors: Mapped[list[SectorRow]] = relationship(
        cascade="all, delete-orphan", order_by=SectorRow.position
    )
    holdings: Mapped[list[HoldingRow]] = relationship(
        cascade="all, delete-orphan", order_by=HoldingRow.position
    )


class HistoryRow(Base):
    """One per asset, because all its quotes have the same currency and age."""

    __tablename__ = "asset_histories"

    asset_id: Mapped[str] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    currency: Mapped[str] = mapped_column(String(3))
    updated_at: Mapped[datetime]


class QuoteRow(Base):
    __tablename__ = "asset_quotes"

    asset_id: Mapped[str] = mapped_column(
        ForeignKey("asset_histories.asset_id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(primary_key=True)
    quote: Mapped[float]


class CatalogRow(Base):
    """Assets that can be selected, whether or not their data was fetched yet."""

    __tablename__ = "catalog"

    id: Mapped[str] = mapped_column(primary_key=True)
    position: Mapped[int]
    name: Mapped[str]
    ticker: Mapped[str]
    updated_at: Mapped[datetime]
