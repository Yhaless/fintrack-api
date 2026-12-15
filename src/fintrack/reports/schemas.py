from uuid import UUID

from pydantic import BaseModel

from fintrack.categories.models import CategoryType
from fintrack.shared.money import MoneyStr


class CategorySummary(BaseModel):
    category_id: UUID
    category_name: str
    category_type: CategoryType
    total: MoneyStr


class MonthlyReportRead(BaseModel):
    month: str
    total_income: MoneyStr
    total_expense: MoneyStr
    balance: MoneyStr
    by_category: list[CategorySummary]
