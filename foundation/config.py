"""Settings of the app."""

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE = PROJECT_FOLDER / "data" / "foundation.db"


@dataclass(frozen=True)
class MaxAge:
    """How old stored data may be before it is fetched again."""

    info: timedelta = timedelta(days=30)
    history: timedelta = timedelta(days=1)
    catalog: timedelta = timedelta(days=7)


def get_database_url() -> str:
    """The local SQLite file, unless FOUNDATION_DATABASE_URL names another database."""
    if url := os.environ.get("FOUNDATION_DATABASE_URL"):
        return url
    DEFAULT_DATABASE.parent.mkdir(exist_ok=True)
    return f"sqlite:///{DEFAULT_DATABASE.as_posix()}"
