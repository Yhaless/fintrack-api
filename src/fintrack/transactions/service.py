from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.accounts.repository import AccountRepository
from fintrack.categories.repository import CategoryRepository
from fintrack.core.exceptions import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from fintrack.transactions.models import (
    Transaction,
    TransactionType,
    Transfer,
)
from fintrack.transactions.repository import (
    TransactionRepository,
    TransferRepository,
)
from fintrack.transactions.schemas import (
    TransactionCreate,
    TransactionUpdate,
    TransferCreate,
)
from fintrack.users.models import User


def _signed_delta(tx_type: TransactionType, amount: Decimal) -> Decimal:
    return amount if tx_type == TransactionType.INCOME else -amount


class TransactionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TransactionRepository(session)
        self.accounts = AccountRepository(session)
        self.categories = CategoryRepository(session)

    async def create(self, user: User, data: TransactionCreate) -> Transaction:
        account = await self.accounts.get_by_id_for_update(user.id, data.account_id)
        if account is None:
            raise NotFoundError("Account not found")
        if account.is_archived:
            raise ValidationError("Account is archived")

        category = await self.categories.get_by_id(user.id, data.category_id)
        if category is None:
            raise NotFoundError("Category not found")
        if category.type.value != data.type.value:
            raise ValidationError("Category type does not match transaction type")

        occurred_at = data.occurred_at or datetime.now(UTC)
        tx = await self.repo.create(
            user_id=user.id,
            account_id=account.id,
            category_id=category.id,
            type=data.type,
            amount=data.amount,
            description=data.description,
            occurred_at=occurred_at,
        )

        account.balance = account.balance + _signed_delta(data.type, data.amount)
        await self.session.flush()
        return tx

    async def get(self, user: User, transaction_id: UUID) -> Transaction:
        tx = await self.repo.get_by_id(user.id, transaction_id)
        if tx is None:
            raise NotFoundError("Transaction not found")
        return tx

    async def list(
        self,
        user: User,
        *,
        account_id: UUID | None,
        category_id: UUID | None,
        type_filter: TransactionType | None,
        start_date: datetime | None,
        end_date: datetime | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Transaction], int]:
        return await self.repo.list_paged(
            user.id,
            account_id=account_id,
            category_id=category_id,
            type_filter=type_filter,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset,
        )

    async def update(
        self, user: User, transaction_id: UUID, data: TransactionUpdate
    ) -> Transaction:
        tx = await self.get(user, transaction_id)
        if tx.transfer_id is not None:
            raise ConflictError("Transfer legs cannot be edited")

        if data.category_id is not None:
            category = await self.categories.get_by_id(user.id, data.category_id)
            if category is None:
                raise NotFoundError("Category not found")
            if category.type.value != tx.type.value:
                raise ValidationError("Category type does not match transaction type")

        return await self.repo.update(
            tx,
            description=data.description,
            category_id=data.category_id,
        )

    async def delete(self, user: User, transaction_id: UUID) -> None:
        tx = await self.get(user, transaction_id)
        if tx.transfer_id is not None:
            raise ConflictError("Transfer legs cannot be deleted individually")

        account = await self.accounts.get_by_id_for_update(user.id, tx.account_id)
        if account is not None:
            account.balance = account.balance - _signed_delta(tx.type, tx.amount)

        await self.repo.delete(tx)
        await self.session.flush()


class TransferService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.transfers = TransferRepository(session)
        self.transactions = TransactionRepository(session)
        self.accounts = AccountRepository(session)

    async def create(self, user: User, data: TransferCreate) -> Transfer:
        locked = await self.accounts.lock_two_accounts(
            user.id, data.from_account_id, data.to_account_id
        )
        from_account = locked.get(data.from_account_id)
        if from_account is None:
            raise NotFoundError("Source account not found")
        if from_account.is_archived:
            raise ValidationError("Source account is archived")

        to_account = locked.get(data.to_account_id)
        if to_account is None:
            raise NotFoundError("Destination account not found")
        if to_account.is_archived:
            raise ValidationError("Destination account is archived")

        if from_account.id == to_account.id:
            raise ValidationError("Source and destination accounts must differ")

        transfer = await self.transfers.create(
            user_id=user.id,
            from_account_id=from_account.id,
            to_account_id=to_account.id,
            amount=data.amount,
            description=data.description,
        )

        now = datetime.now(UTC)
        await self.transactions.create(
            user_id=user.id,
            account_id=from_account.id,
            category_id=None,
            type=TransactionType.EXPENSE,
            amount=data.amount,
            description=data.description or f"Transfer to {to_account.name}",
            occurred_at=now,
            transfer_id=transfer.id,
        )
        await self.transactions.create(
            user_id=user.id,
            account_id=to_account.id,
            category_id=None,
            type=TransactionType.INCOME,
            amount=data.amount,
            description=data.description or f"Transfer from {from_account.name}",
            occurred_at=now,
            transfer_id=transfer.id,
        )

        from_account.balance = from_account.balance - data.amount
        to_account.balance = to_account.balance + data.amount
        await self.session.flush()

        return transfer

    async def get(self, user: User, transfer_id: UUID) -> Transfer:
        transfer = await self.transfers.get_by_id(user.id, transfer_id)
        if transfer is None:
            raise NotFoundError("Transfer not found")
        return transfer

    async def list(self, user: User, *, limit: int, offset: int) -> tuple[list[Transfer], int]:
        return await self.transfers.list(user.id, limit=limit, offset=offset)

    async def delete(self, user: User, transfer_id: UUID) -> None:
        transfer = await self.get(user, transfer_id)

        locked = await self.accounts.lock_two_accounts(
            user.id, transfer.from_account_id, transfer.to_account_id
        )
        from_account = locked.get(transfer.from_account_id)
        to_account = locked.get(transfer.to_account_id)

        if from_account is not None:
            from_account.balance = from_account.balance + transfer.amount
        if to_account is not None:
            to_account.balance = to_account.balance - transfer.amount

        await self.transfers.delete(transfer)
        await self.session.flush()
