from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.categories.models import Category, CategoryType
from fintrack.categories.repository import CategoryRepository
from fintrack.categories.schemas import CategoryCreate, CategoryUpdate
from fintrack.core.exceptions import ConflictError, NotFoundError
from fintrack.users.models import User

DEFAULT_CATEGORIES: list[tuple[str, CategoryType]] = [
    ("Salário", CategoryType.INCOME),
    ("Freelance", CategoryType.INCOME),
    ("Investimentos", CategoryType.INCOME),
    ("Outras Receitas", CategoryType.INCOME),
    ("Alimentação", CategoryType.EXPENSE),
    ("Transporte", CategoryType.EXPENSE),
    ("Moradia", CategoryType.EXPENSE),
    ("Saúde", CategoryType.EXPENSE),
    ("Educação", CategoryType.EXPENSE),
    ("Lazer", CategoryType.EXPENSE),
    ("Compras", CategoryType.EXPENSE),
    ("Outras Despesas", CategoryType.EXPENSE),
]


class CategoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = CategoryRepository(session)

    async def create_defaults(self, user_id: UUID) -> None:
        categories = [
            Category(user_id=user_id, name=name, type=cat_type)
            for name, cat_type in DEFAULT_CATEGORIES
        ]
        await self.repo.bulk_create(categories)

    async def create(self, user: User, data: CategoryCreate) -> Category:
        if await self.repo.exists_by_name(user.id, data.name):
            raise ConflictError(f"Category '{data.name}' already exists")
        return await self.repo.create(user_id=user.id, name=data.name, type=data.type)

    async def get(self, user: User, category_id: UUID) -> Category:
        category = await self.repo.get_by_id(user.id, category_id)
        if category is None:
            raise NotFoundError("Category not found")
        return category

    async def list(
        self,
        user: User,
        *,
        type_filter: CategoryType | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Category], int]:
        return await self.repo.list(user.id, type_filter=type_filter, limit=limit, offset=offset)

    async def update(self, user: User, category_id: UUID, data: CategoryUpdate) -> Category:
        category = await self.get(user, category_id)
        if data.name is not None and data.name != category.name:
            if await self.repo.exists_by_name(user.id, data.name, exclude_id=category.id):
                raise ConflictError(f"Category '{data.name}' already exists")
        return await self.repo.update(category, name=data.name)

    async def delete(self, user: User, category_id: UUID) -> None:
        category = await self.get(user, category_id)
        await self.repo.delete(category)
