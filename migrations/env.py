import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import async_engine_from_config

from fintrack.accounts.models import Account  # noqa: F401
from fintrack.auth.models import RefreshToken  # noqa: F401
from fintrack.budgets.models import Budget  # noqa: F401
from fintrack.categories.models import Category  # noqa: F401
from fintrack.core.config import get_settings
from fintrack.shared.models import Base
from fintrack.transactions.models import Transaction, Transfer  # noqa: F401
from fintrack.users.models import User  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> tuple[str, dict[str, object]]:
    """Return cleaned URL and connect_args for asyncpg."""
    raw = make_url(str(get_settings().database_url))

    has_problematic = bool(raw.query.get("channel_binding") or raw.query.get("sslmode"))

    if has_problematic:
        cleaned = raw.set(drivername="postgresql+asyncpg", query={})
        return cleaned.render_as_string(hide_password=False), {"ssl": "require"}

    return str(get_settings().database_url), {}


def run_migrations_offline() -> None:
    url, _ = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    url, connect_args = get_url()
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = url
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
