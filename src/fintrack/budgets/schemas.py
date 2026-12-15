from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from fintrack.shared.dates import MonthField
from fintrack.shared.money import MoneyStr, PositiveMoney


class BudgetCreate(BaseModel):
    category_id: UUID
    month: MonthField
    amount: PositiveMoney


class BudgetUpdate(BaseModel):
    amount: PositiveMoney


class BudgetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category_id: UUID
    month: MonthField
    amount: MoneyStr
    created_at: datetime
    updated_at: datetime


class BudgetConsumption(BaseModel):
    budget_id: UUID
    category_id: UUID
    category_name: str
    month: str
    amount: MoneyStr
    spent: MoneyStr
    remaining: MoneyStr
