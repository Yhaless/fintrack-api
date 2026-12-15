from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.core.database import get_session
from fintrack.shared.dependencies import CurrentUser
from fintrack.shared.pagination import Page
from fintrack.transactions.models import TransactionType
from fintrack.transactions.schemas import (
    TransactionCreate,
    TransactionRead,
    TransactionUpdate,
    TransferCreate,
    TransferRead,
)
from fintrack.transactions.service import TransactionService, TransferService

router = APIRouter(tags=["transactions"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_transaction_service(session: SessionDep) -> TransactionService:
    return TransactionService(session)


def get_transfer_service(session: SessionDep) -> TransferService:
    return TransferService(session)


TransactionServiceDep = Annotated[TransactionService, Depends(get_transaction_service)]
TransferServiceDep = Annotated[TransferService, Depends(get_transfer_service)]


@router.post(
    "/transactions",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_transaction(
    payload: TransactionCreate,
    user: CurrentUser,
    service: TransactionServiceDep,
) -> TransactionRead:
    tx = await service.create(user, payload)
    return TransactionRead.model_validate(tx)


@router.get("/transactions", response_model=Page[TransactionRead])
async def list_transactions(
    user: CurrentUser,
    service: TransactionServiceDep,
    account_id: Annotated[UUID | None, Query()] = None,
    category_id: Annotated[UUID | None, Query()] = None,
    type_filter: Annotated[TransactionType | None, Query(alias="type")] = None,
    start_date: Annotated[datetime | None, Query()] = None,
    end_date: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[TransactionRead]:
    items, total = await service.list(
        user,
        account_id=account_id,
        category_id=category_id,
        type_filter=type_filter,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return Page(
        items=[TransactionRead.model_validate(t) for t in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionRead)
async def get_transaction(
    transaction_id: UUID,
    user: CurrentUser,
    service: TransactionServiceDep,
) -> TransactionRead:
    tx = await service.get(user, transaction_id)
    return TransactionRead.model_validate(tx)


@router.patch("/transactions/{transaction_id}", response_model=TransactionRead)
async def update_transaction(
    transaction_id: UUID,
    payload: TransactionUpdate,
    user: CurrentUser,
    service: TransactionServiceDep,
) -> TransactionRead:
    tx = await service.update(user, transaction_id, payload)
    return TransactionRead.model_validate(tx)


@router.delete("/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: UUID,
    user: CurrentUser,
    service: TransactionServiceDep,
) -> None:
    await service.delete(user, transaction_id)


@router.post(
    "/transfers",
    response_model=TransferRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_transfer(
    payload: TransferCreate,
    user: CurrentUser,
    service: TransferServiceDep,
) -> TransferRead:
    transfer = await service.create(user, payload)
    return TransferRead.model_validate(transfer)


@router.get("/transfers", response_model=Page[TransferRead])
async def list_transfers(
    user: CurrentUser,
    service: TransferServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[TransferRead]:
    items, total = await service.list(user, limit=limit, offset=offset)
    return Page(
        items=[TransferRead.model_validate(t) for t in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/transfers/{transfer_id}", response_model=TransferRead)
async def get_transfer(
    transfer_id: UUID,
    user: CurrentUser,
    service: TransferServiceDep,
) -> TransferRead:
    transfer = await service.get(user, transfer_id)
    return TransferRead.model_validate(transfer)


@router.delete("/transfers/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transfer(
    transfer_id: UUID,
    user: CurrentUser,
    service: TransferServiceDep,
) -> None:
    await service.delete(user, transfer_id)
