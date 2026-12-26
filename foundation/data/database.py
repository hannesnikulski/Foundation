"""Connection to the local database."""

from sqlalchemy import Engine, create_engine, event

from foundation.data.tables import Base


def open_database(url: str) -> Engine:
    """Connect to the database and create missing tables."""
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _enforce_foreign_keys)
    Base.metadata.create_all(engine)
    return engine


def _enforce_foreign_keys(connection, _) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
