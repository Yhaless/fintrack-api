from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.budgets.models import Budget
from fintrack.budgets.repository import BudgetRepository
from fintrack.budgets.schemas import (
    BudgetConsumption,
    BudgetCreate,
    BudgetUpdate,
)
from fintrack.categories.repository import CategoryRepository
from fintrack.core.exceptions import ConflictError, NotFoundError
from fintrack.shared.dates import format_month, month_bounds
from fintrack.transactions.repository import TransactionRepository
from fintrack.users.models import User


class BudgetService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = BudgetRepository(session)
        self.categories = CategoryRepository(session)
        self.transactions = TransactionRepository(session)

    async def create(self, user: User, data: BudgetCreate) -> Budget:
        category = await self.categories.get_by_id(user.id, data.category_id)
        if category is None:
            raise NotFoundError("Category not found")

        if await self.repo.exists(user.id, data.category_id, data.month):
            raise ConflictError("Budget already exists for this category and month")

        return await self.repo.create(
            user_id=user.id,
            category_id=category.id,
            month=data.month,
            amount=data.amount,
        )

    async def get(self, user: User, budget_id: UUID) -> Budget:
        budget = await self.repo.get_by_id(user.id, budget_id)
        if budget is None:
            raise NotFoundError("Budget not found")
        return budget

    async def list(
        self,
        user: User,
        *,
        month_filter: date | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Budget], int]:
        return await self.repo.list(user.id, month_filter=month_filter, limit=limit, offset=offset)

    async def update(self, user: User, budget_id: UUID, data: BudgetUpdate) -> Budget:
        budget = await self.get(user, budget_id)
        return await self.repo.update(budget, amount=data.amount)

    async def delete(self, user: User, budget_id: UUID) -> None:
        budget = await self.get(user, budget_id)
        await self.repo.delete(budget)

    async def consumption(self, user: User, budget_id: UUID) -> BudgetConsumption:
        budget = await self.get(user, budget_id)
        category = await self.categories.get_by_id(user.id, budget.category_id)
        assert category is not None

        start, end = month_bounds(budget.month)
        spent = await self.transactions.sum_expense_for_category(
            user.id, budget.category_id, start, end
        )
        remaining = budget.amount - spent

        return BudgetConsumption(
            budget_id=budget.id,
            category_id=budget.category_id,
            category_name=category.name,
            month=format_month(budget.month),
            amount=budget.amount,
            spent=spent,
            remaining=remaining,
        )
