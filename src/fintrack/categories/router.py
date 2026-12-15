from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.categories.models import CategoryType
from fintrack.categories.schemas import CategoryCreate, CategoryRead, CategoryUpdate
from fintrack.categories.service import CategoryService
from fintrack.core.database import get_session
from fintrack.shared.dependencies import CurrentUser
from fintrack.shared.pagination import Page

router = APIRouter(prefix="/categories", tags=["categories"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_category_service(session: SessionDep) -> CategoryService:
    return CategoryService(session)


CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    user: CurrentUser,
    service: CategoryServiceDep,
) -> CategoryRead:
    category = await service.create(user, payload)
    return CategoryRead.model_validate(category)


@router.get("", response_model=Page[CategoryRead])
async def list_categories(
    user: CurrentUser,
    service: CategoryServiceDep,
    type_filter: Annotated[CategoryType | None, Query(alias="type")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[CategoryRead]:
    items, total = await service.list(user, type_filter=type_filter, limit=limit, offset=offset)
    return Page(
        items=[CategoryRead.model_validate(c) for c in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(
    category_id: UUID,
    user: CurrentUser,
    service: CategoryServiceDep,
) -> CategoryRead:
    category = await service.get(user, category_id)
    return CategoryRead.model_validate(category)


@router.patch("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    user: CurrentUser,
    service: CategoryServiceDep,
) -> CategoryRead:
    category = await service.update(user, category_id, payload)
    return CategoryRead.model_validate(category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: UUID,
    user: CurrentUser,
    service: CategoryServiceDep,
) -> None:
    await service.delete(user, category_id)
