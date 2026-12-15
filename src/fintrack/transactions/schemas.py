from datetime import UTC, datetime, timedelta
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from fintrack.shared.money import MoneyStr, PositiveMoney
from fintrack.transactions.models import TransactionType


def _normalize_future_check(v: datetime | None) -> datetime | None:
    if v is None:
        return None
    if v.tzinfo is None:
        v = v.replace(tzinfo=UTC)
    if v > datetime.now(UTC) + timedelta(days=365):
        raise ValueError("Date cannot be more than 1 year in the future")
    return v


class TransactionCreate(BaseModel):
    account_id: UUID
    category_id: UUID
    type: TransactionType
    amount: PositiveMoney
    description: str | None = Field(default=None, max_length=500)
    occurred_at: datetime | None = None

    @field_validator("occurred_at")
    @classmethod
    def check_occurred_at(cls, v: datetime | None) -> datetime | None:
        return _normalize_future_check(v)


class TransactionUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=500)
    category_id: UUID | None = None


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    account_id: UUID
    category_id: UUID | None
    type: TransactionType
    amount: MoneyStr
    description: str | None
    occurred_at: datetime
    transfer_id: UUID | None
    created_at: datetime
    updated_at: datetime


class TransferCreate(BaseModel):
    from_account_id: UUID
    to_account_id: UUID
    amount: PositiveMoney
    description: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_different_accounts(self) -> "TransferCreate":
        if self.from_account_id == self.to_account_id:
            raise ValueError("from_account_id and to_account_id must differ")
        return self


class TransferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: MoneyStr
    description: str | None
    created_at: datetime
    updated_at: datetime
