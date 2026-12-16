from collections.abc import AsyncGenerator

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from fintrack.core.config import get_settings

settings = get_settings()

_raw_url = make_url(str(settings.database_url))

_has_problematic_params = bool(
    _raw_url.query.get("channel_binding") or _raw_url.query.get("sslmode")
)

if _has_problematic_params:
    _engine_url = str(_raw_url.set(drivername="postgresql+asyncpg", query={}))
    _connect_args: dict[str, object] = {"ssl": "require"}
else:
    _engine_url = str(settings.database_url)
    _connect_args = {}

engine = create_async_engine(
    _engine_url,
    pool_pre_ping=True,
    echo=False,
    connect_args=_connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            yield session
