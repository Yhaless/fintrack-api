import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.transactions.models import (
    Transaction,
    TransactionType,
    Transfer,
)


class TransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
        result = await self.session.execute(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        category_id: uuid.UUID | None,
        type: TransactionType,
        amount: Decimal,
        description: str | None,
        occurred_at: datetime,
        transfer_id: uuid.UUID | None = None,
    ) -> Transaction:
        tx = Transaction(
            user_id=user_id,
            account_id=account_id,
            category_id=category_id,
            type=type,
            amount=amount,
            description=description,
            occurred_at=occurred_at,
            transfer_id=transfer_id,
        )
        self.session.add(tx)
        await self.session.flush()
        await self.session.refresh(tx)
        return tx

    async def list(
        self,
        user_id: uuid.UUID,
        *,
        account_id: uuid.UUID | None = None,
        category_id: uuid.UUID | None = None,
        type_filter: TransactionType | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int,
        offset: int,
    ) -> tuple[list[Transaction], int]:
        base = select(Transaction).where(Transaction.user_id == user_id)
        count_base = (
            select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
        )

        if account_id is not None:
            base = base.where(Transaction.account_id == account_id)
            count_base = count_base.where(Transaction.account_id == account_id)
        if category_id is not None:
            base = base.where(Transaction.category_id == category_id)
            count_base = count_base.where(Transaction.category_id == category_id)
        if type_filter is not None:
            base = base.where(Transaction.type == type_filter)
            count_base = count_base.where(Transaction.type == type_filter)
        if start_date is not None:
            base = base.where(Transaction.occurred_at >= start_date)
            count_base = count_base.where(Transaction.occurred_at >= start_date)
        if end_date is not None:
            base = base.where(Transaction.occurred_at <= end_date)
            count_base = count_base.where(Transaction.occurred_at <= end_date)

        total = (await self.session.execute(count_base)).scalar_one()

        result = await self.session.execute(
            base.order_by(
                Transaction.occurred_at.desc(),
                Transaction.created_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), total

    async def update(
        self,
        tx: Transaction,
        *,
        description: str | None,
        category_id: uuid.UUID | None,
    ) -> Transaction:
        if description is not None:
            tx.description = description
        if category_id is not None:
            tx.category_id = category_id
        await self.session.flush()
        await self.session.refresh(tx)
        return tx

    async def delete(self, tx: Transaction) -> None:
        await self.session.delete(tx)
        await self.session.flush()

    async def balance_for_account(self, account_id: uuid.UUID) -> Decimal:
        signed = case(
            (Transaction.type == TransactionType.INCOME, Transaction.amount),
            else_=-Transaction.amount,
        )
        result = await self.session.execute(
            select(func.coalesce(func.sum(signed), 0)).where(Transaction.account_id == account_id)
        )
        return result.scalar_one()

    async def exists_for_account(self, account_id: uuid.UUID) -> bool:
        result = await self.session.execute(
            select(Transaction.id).where(Transaction.account_id == account_id).limit(1)
        )
        return result.scalar_one_or_none() is not None


class TransferRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID, transfer_id: uuid.UUID) -> Transfer | None:
        result = await self.session.execute(
            select(Transfer).where(
                Transfer.id == transfer_id,
                Transfer.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        from_account_id: uuid.UUID,
        to_account_id: uuid.UUID,
        amount: Decimal,
        description: str | None,
    ) -> Transfer:
        transfer = Transfer(
            user_id=user_id,
            from_account_id=from_account_id,
            to_account_id=to_account_id,
            amount=amount,
            description=description,
        )
        self.session.add(transfer)
        await self.session.flush()
        await self.session.refresh(transfer)
        return transfer

    async def list(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Transfer], int]:
        count = select(func.count()).select_from(Transfer).where(Transfer.user_id == user_id)
        total = (await self.session.execute(count)).scalar_one()

        result = await self.session.execute(
            select(Transfer)
            .where(Transfer.user_id == user_id)
            .order_by(Transfer.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), total

    async def delete(self, transfer: Transfer) -> None:
        await self.session.delete(transfer)
        await self.session.flush()
