from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Stored[T]:
    """A value from the local database."""

    value: T
    updated_at: datetime
    refresh_error: str | None = None  # why the value could not be updated

    def is_older_than(self, max_age: timedelta) -> bool:
        return utc_now() - self.updated_at >= max_age
