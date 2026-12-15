import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.core.database import get_session
from fintrack.core.exceptions import UnauthorizedError
from fintrack.core.security import decode_access_token
from fintrack.users.models import User
from fintrack.users.repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: SessionDep,
) -> User:
    if credentials is None:
        raise UnauthorizedError("missing token")

    try:
        payload = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise UnauthorizedError("invalid token") from exc

    subject = payload.get("sub")
    if not subject:
        raise UnauthorizedError("invalid token")

    try:
        user_id = uuid.UUID(subject)
    except ValueError as exc:
        raise UnauthorizedError("invalid token") from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("user not found or inactive")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
