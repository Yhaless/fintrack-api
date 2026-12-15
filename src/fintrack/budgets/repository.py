import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.budgets.models import Budget


class BudgetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID, budget_id: uuid.UUID) -> Budget | None:
        result = await self.session.execute(
            select(Budget).where(
                Budget.id == budget_id,
                Budget.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def exists(
        self,
        user_id: uuid.UUID,
        category_id: uuid.UUID,
        month: date,
    ) -> bool:
        result = await self.session.execute(
            select(Budget.id).where(
                Budget.user_id == user_id,
                Budget.category_id == category_id,
                Budget.month == month,
            )
        )
        return result.scalar_one_or_none() is not None

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        category_id: uuid.UUID,
        month: date,
        amount: Decimal,
    ) -> Budget:
        budget = Budget(
            user_id=user_id,
            category_id=category_id,
            month=month,
            amount=amount,
        )
        self.session.add(budget)
        await self.session.flush()
        await self.session.refresh(budget)
        return budget

    async def list(
        self,
        user_id: uuid.UUID,
        *,
        month_filter: date | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Budget], int]:
        base = select(Budget).where(Budget.user_id == user_id)
        count_base = select(func.count()).select_from(Budget).where(Budget.user_id == user_id)
        if month_filter is not None:
            base = base.where(Budget.month == month_filter)
            count_base = count_base.where(Budget.month == month_filter)

        total = (await self.session.execute(count_base)).scalar_one()
        result = await self.session.execute(
            base.order_by(Budget.month.desc(), Budget.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all()), total

    async def update(self, budget: Budget, *, amount: Decimal) -> Budget:
        budget.amount = amount
        await self.session.flush()
        await self.session.refresh(budget)
        return budget

    async def delete(self, budget: Budget) -> None:
        await self.session.delete(budget)
        await self.session.flush()
