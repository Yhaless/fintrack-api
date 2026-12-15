from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.accounts.models import Account
from fintrack.accounts.repository import AccountRepository
from fintrack.accounts.schemas import AccountCreate, AccountUpdate
from fintrack.core.exceptions import ConflictError, NotFoundError
from fintrack.transactions.repository import TransactionRepository
from fintrack.users.models import User


class AccountService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AccountRepository(session)
        self.transactions = TransactionRepository(session)

    async def create(self, user: User, data: AccountCreate) -> Account:
        if await self.repo.exists_by_name(user.id, data.name):
            raise ConflictError(f"Account '{data.name}' already exists")
        return await self.repo.create(user_id=user.id, name=data.name, type=data.type)

    async def get(self, user: User, account_id: UUID) -> Account:
        account = await self.repo.get_by_id(user.id, account_id)
        if account is None:
            raise NotFoundError("Account not found")
        return account

    async def list(self, user: User, *, limit: int, offset: int) -> tuple[list[Account], int]:
        return await self.repo.list(user.id, limit=limit, offset=offset)

    async def update(self, user: User, account_id: UUID, data: AccountUpdate) -> Account:
        account = await self.get(user, account_id)

        if data.name is not None and data.name != account.name:
            if await self.repo.exists_by_name(user.id, data.name, exclude_id=account.id):
                raise ConflictError(f"Account '{data.name}' already exists")

        return await self.repo.update(
            account,
            name=data.name,
            type=data.type,
            is_archived=data.is_archived,
        )

    async def delete(self, user: User, account_id: UUID) -> None:
        account = await self.get(user, account_id)
        if await self.transactions.exists_for_account(account.id):
            raise ConflictError("Account has transactions; archive it instead of deleting")
        await self.repo.delete(account)

    async def get_balance(self, user: User, account_id: UUID) -> Decimal:
        account = await self.get(user, account_id)
        return await self.transactions.balance_for_account(account.id)
