from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.accounts.schemas import AccountCreate, AccountRead, AccountUpdate, BalanceRead
from fintrack.accounts.service import AccountService
from fintrack.core.database import get_session
from fintrack.shared.dependencies import CurrentUser
from fintrack.shared.pagination import Page

router = APIRouter(prefix="/accounts", tags=["accounts"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_account_service(session: SessionDep) -> AccountService:
    return AccountService(session)


AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
async def create_account(
    payload: AccountCreate,
    user: CurrentUser,
    service: AccountServiceDep,
) -> AccountRead:
    account = await service.create(user, payload)
    return AccountRead.model_validate(account)


@router.get("", response_model=Page[AccountRead])
async def list_accounts(
    user: CurrentUser,
    service: AccountServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AccountRead]:
    items, total = await service.list(user, limit=limit, offset=offset)
    return Page(
        items=[AccountRead.model_validate(a) for a in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{account_id}", response_model=AccountRead)
async def get_account(
    account_id: UUID,
    user: CurrentUser,
    service: AccountServiceDep,
) -> AccountRead:
    account = await service.get(user, account_id)
    return AccountRead.model_validate(account)


@router.patch("/{account_id}", response_model=AccountRead)
async def update_account(
    account_id: UUID,
    payload: AccountUpdate,
    user: CurrentUser,
    service: AccountServiceDep,
) -> AccountRead:
    account = await service.update(user, account_id, payload)
    return AccountRead.model_validate(account)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: UUID,
    user: CurrentUser,
    service: AccountServiceDep,
) -> None:
    await service.delete(user, account_id)


@router.get("/{account_id}/balance", response_model=BalanceRead)
async def get_account_balance(
    account_id: UUID,
    user: CurrentUser,
    service: AccountServiceDep,
) -> BalanceRead:
    balance = await service.get_balance(user, account_id)
    return BalanceRead(account_id=account_id, balance=balance)
