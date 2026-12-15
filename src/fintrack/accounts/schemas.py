from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from fintrack.accounts.models import AccountType
from fintrack.shared.money import MoneyStr


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: AccountType

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name cannot be blank")
        return v


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: AccountType | None = None
    is_archived: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            raise ValueError("name cannot be blank")
        return v


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: AccountType
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class BalanceRead(BaseModel):
    account_id: UUID
    balance: MoneyStr
