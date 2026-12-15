from decimal import Decimal
from typing import Annotated

from pydantic import Field, PlainSerializer


def _fmt(v: Decimal) -> str:
    return f"{v:.2f}"


PositiveMoney = Annotated[
    Decimal,
    Field(gt=0, max_digits=14, decimal_places=2),
    PlainSerializer(_fmt, return_type=str),
]

MoneyStr = Annotated[
    Decimal,
    PlainSerializer(_fmt, return_type=str),
]
