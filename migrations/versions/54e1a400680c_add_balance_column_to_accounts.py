"""add balance column to accounts

Revision ID: 54e1a400680c
Revises: 64302268169c
Create Date: 2026-12-16 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "54e1a400680c"
down_revision: str | Sequence[str] | None = "64302268169c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column(
            "balance",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
    )
    op.execute(
        """
        UPDATE accounts a
        SET balance = COALESCE((
            SELECT SUM(CASE WHEN t.type = 'INCOME' THEN t.amount ELSE -t.amount END)
            FROM transactions t
            WHERE t.account_id = a.id
        ), 0)
        """
    )


def downgrade() -> None:
    op.drop_column("accounts", "balance")
