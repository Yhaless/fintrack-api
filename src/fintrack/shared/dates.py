from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import BeforeValidator, PlainSerializer


def month_bounds(month: date) -> tuple[datetime, datetime]:
    """Return [start, end) in UTC for a given month."""
    start = datetime(month.year, month.month, 1, tzinfo=UTC)
    if month.month == 12:
        next_month = date(month.year + 1, 1, 1)
    else:
        next_month = date(month.year, month.month + 1, 1)
    end = datetime(next_month.year, next_month.month, 1, tzinfo=UTC)
    return start, end


def parse_month(value: str | date) -> date:
    """Parse 'YYYY-MM' into a date at the first of the month."""
    if isinstance(value, date):
        return value.replace(day=1)
    if isinstance(value, str) and len(value) == 7 and value[4] == "-":
        try:
            year, month = int(value[:4]), int(value[5:])
            return date(year, month, 1)
        except ValueError:
            pass
    raise ValueError("month must be in YYYY-MM format")


def format_month(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


MonthField = Annotated[
    date,
    BeforeValidator(parse_month),
    PlainSerializer(format_month, return_type=str),
]
