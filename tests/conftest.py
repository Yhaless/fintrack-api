import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from fintrack.core.database import engine
from fintrack.core.rate_limit import limiter
from fintrack.main import app


def _reset_limiter() -> None:
    """Clear in-memory rate limiter storage between tests."""
    try:
        limiter._storage.storage.clear()
        limiter._storage.expirations.clear()
    except (AttributeError, Exception):
        pass


@pytest.fixture(autouse=True)
async def _clean_db() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE refresh_tokens, budgets, transactions, transfers, "
                "accounts, categories, users RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture(autouse=True)
async def _reset_rate_limit() -> AsyncIterator[None]:
    _reset_limiter()
    yield


@pytest.fixture
def unique_email() -> str:
    return f"user-{uuid.uuid4()}@example.com"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def make_user(client: AsyncClient) -> Any:
    """Factory que cria e autentica um usuário; devolve (user_data, headers)."""

    async def _make(email: str | None = None) -> tuple[dict[str, Any], dict[str, str]]:
        email = email or f"user-{uuid.uuid4()}@example.com"
        r = await client.post("/auth/register", json={"email": email, "password": "password123"})
        assert r.status_code == 201, r.text
        user_data = r.json()

        r2 = await client.post("/auth/login", json={"email": email, "password": "password123"})
        assert r2.status_code == 200, r2.text
        token = r2.json()["access_token"]

        return user_data, {"Authorization": f"Bearer {token}"}

    return _make
