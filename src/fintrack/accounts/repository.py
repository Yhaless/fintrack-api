import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.accounts.models import Account, AccountType


class AccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account | None:
        result = await self.session.execute(
            select(Account).where(
                Account.id == account_id,
                Account.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self, user_id: uuid.UUID, account_id: uuid.UUID
    ) -> Account | None:
        """SELECT ... FOR UPDATE on the account row. Must be inside a transaction."""
        result = await self.session.execute(
            select(Account)
            .where(Account.id == account_id, Account.user_id == user_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def lock_two_accounts(
        self, user_id: uuid.UUID, id_a: uuid.UUID, id_b: uuid.UUID
    ) -> dict[uuid.UUID, Account]:
        """Lock two accounts in deterministic id order to avoid deadlocks."""
        first, second = sorted([id_a, id_b])
        locked: dict[uuid.UUID, Account] = {}

        for account_id in (first, second):
            result = await self.session.execute(
                select(Account)
                .where(Account.id == account_id, Account.user_id == user_id)
                .with_for_update()
            )
            account = result.scalar_one_or_none()
            if account is not None:
                locked[account.id] = account

        return locked

    async def exists_by_name(
        self,
        user_id: uuid.UUID,
        name: str,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        stmt = select(Account.id).where(
            Account.user_id == user_id,
            func.lower(Account.name) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(Account.id != exclude_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def create(self, *, user_id: uuid.UUID, name: str, type: AccountType) -> Account:
        account = Account(user_id=user_id, name=name.strip(), type=type)
        self.session.add(account)
        await self.session.flush()
        await self.session.refresh(account)
        return account

    async def list(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Account], int]:
        total_result = await self.session.execute(
            select(func.count()).select_from(Account).where(Account.user_id == user_id)
        )
        total = total_result.scalar_one()

        result = await self.session.execute(
            select(Account)
            .where(Account.user_id == user_id)
            .order_by(Account.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), total

    async def update(
        self,
        account: Account,
        *,
        name: str | None,
        type: AccountType | None,
        is_archived: bool | None,
    ) -> Account:
        if name is not None:
            account.name = name.strip()
        if type is not None:
            account.type = type
        if is_archived is not None:
            account.is_archived = is_archived
        await self.session.flush()
        await self.session.refresh(account)
        return account

    async def delete(self, account: Account) -> None:
        await self.session.delete(account)
        await self.session.flush()
