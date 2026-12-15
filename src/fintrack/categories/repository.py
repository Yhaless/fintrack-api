import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.categories.models import Category, CategoryType


class CategoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID, category_id: uuid.UUID) -> Category | None:
        result = await self.session.execute(
            select(Category).where(
                Category.id == category_id,
                Category.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def exists_by_name(
        self,
        user_id: uuid.UUID,
        name: str,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        stmt = select(Category.id).where(
            Category.user_id == user_id,
            func.lower(Category.name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(Category.id != exclude_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def create(self, *, user_id: uuid.UUID, name: str, type: CategoryType) -> Category:
        category = Category(user_id=user_id, name=name.strip(), type=type)
        self.session.add(category)
        await self.session.flush()
        await self.session.refresh(category)
        return category

    async def bulk_create(self, categories: list[Category]) -> None:
        self.session.add_all(categories)
        await self.session.flush()

    async def list(
        self,
        user_id: uuid.UUID,
        *,
        type_filter: CategoryType | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Category], int]:
        base = select(Category).where(Category.user_id == user_id)
        count_base = select(func.count()).select_from(Category).where(Category.user_id == user_id)
        if type_filter is not None:
            base = base.where(Category.type == type_filter)
            count_base = count_base.where(Category.type == type_filter)

        total = (await self.session.execute(count_base)).scalar_one()

        result = await self.session.execute(
            base.order_by(Category.type, Category.name).limit(limit).offset(offset)
        )
        return list(result.scalars().all()), total

    async def update(self, category: Category, *, name: str | None) -> Category:
        if name is not None:
            category.name = name.strip()
        await self.session.flush()
        await self.session.refresh(category)
        return category

    async def delete(self, category: Category) -> None:
        await self.session.delete(category)
        await self.session.flush()
