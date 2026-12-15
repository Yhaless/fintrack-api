from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.budgets.schemas import (
    BudgetConsumption,
    BudgetCreate,
    BudgetRead,
    BudgetUpdate,
)
from fintrack.budgets.service import BudgetService
from fintrack.core.database import get_session
from fintrack.shared.dates import parse_month
from fintrack.shared.dependencies import CurrentUser
from fintrack.shared.pagination import Page

router = APIRouter(prefix="/budgets", tags=["budgets"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_budget_service(session: SessionDep) -> BudgetService:
    return BudgetService(session)


BudgetServiceDep = Annotated[BudgetService, Depends(get_budget_service)]


@router.post("", response_model=BudgetRead, status_code=status.HTTP_201_CREATED)
async def create_budget(
    payload: BudgetCreate,
    user: CurrentUser,
    service: BudgetServiceDep,
) -> BudgetRead:
    budget = await service.create(user, payload)
    return BudgetRead.model_validate(budget)


@router.get("", response_model=Page[BudgetRead])
async def list_budgets(
    user: CurrentUser,
    service: BudgetServiceDep,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[BudgetRead]:
    month_date = parse_month(month) if month else None
    items, total = await service.list(user, month_filter=month_date, limit=limit, offset=offset)
    return Page(
        items=[BudgetRead.model_validate(b) for b in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{budget_id}", response_model=BudgetRead)
async def get_budget(
    budget_id: UUID,
    user: CurrentUser,
    service: BudgetServiceDep,
) -> BudgetRead:
    budget = await service.get(user, budget_id)
    return BudgetRead.model_validate(budget)


@router.patch("/{budget_id}", response_model=BudgetRead)
async def update_budget(
    budget_id: UUID,
    payload: BudgetUpdate,
    user: CurrentUser,
    service: BudgetServiceDep,
) -> BudgetRead:
    budget = await service.update(user, budget_id, payload)
    return BudgetRead.model_validate(budget)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_budget(
    budget_id: UUID,
    user: CurrentUser,
    service: BudgetServiceDep,
) -> None:
    await service.delete(user, budget_id)


@router.get("/{budget_id}/consumption", response_model=BudgetConsumption)
async def get_budget_consumption(
    budget_id: UUID,
    user: CurrentUser,
    service: BudgetServiceDep,
) -> BudgetConsumption:
    return await service.consumption(user, budget_id)
