from datetime import UTC

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.auth.repository import RefreshTokenRepository
from fintrack.auth.schemas import TokenPair
from fintrack.categories.service import CategoryService
from fintrack.core.exceptions import ConflictError, UnauthorizedError
from fintrack.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_expiry,
    verify_password,
)
from fintrack.users.models import User
from fintrack.users.repository import UserRepository


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)

    async def register(self, email: str, password: str) -> User:
        normalized = email.strip().lower()
        if await self.users.get_by_email(normalized):
            raise ConflictError("Email already registered")
        hashed = hash_password(password)
        user = await self.users.create(email=normalized, hashed_password=hashed)
        await CategoryService(self.session).create_defaults(user.id)
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        normalized = email.strip().lower()
        user = await self.users.get_by_email(normalized)
        if user is None or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid credentials")
        if not user.is_active:
            raise UnauthorizedError("User inactive")
        return await self._issue_tokens(user)

    async def refresh(self, raw_token: str) -> TokenPair:
        token_hash = hash_refresh_token(raw_token)
        token = await self.tokens.get_by_hash(token_hash)
        if token is None:
            raise UnauthorizedError("Invalid refresh token")
        if token.revoked_at is not None:
            raise UnauthorizedError("Refresh token revoked")
        from datetime import datetime

        if token.expires_at <= datetime.now(UTC):
            raise UnauthorizedError("Refresh token expired")

        user = await self.users.get_by_id(token.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User not found or inactive")

        await self.tokens.revoke(token)
        return await self._issue_tokens(user)

    async def logout(self, raw_token: str) -> None:
        token_hash = hash_refresh_token(raw_token)
        token = await self.tokens.get_by_hash(token_hash)
        if token is not None and token.revoked_at is None:
            await self.tokens.revoke(token)

    async def _issue_tokens(self, user: User) -> TokenPair:
        access = create_access_token(str(user.id))
        raw_refresh = generate_refresh_token()
        await self.tokens.create(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=refresh_expiry(),
        )
        return TokenPair(access_token=access, refresh_token=raw_refresh)
