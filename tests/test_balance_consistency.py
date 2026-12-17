from decimal import Decimal

from httpx import AsyncClient

from fintrack.core.database import AsyncSessionLocal
from fintrack.transactions.repository import TransactionRepository


async def _setup(client: AsyncClient, headers: dict[str, str]):
    r = await client.post("/accounts", json={"name": "Conta", "type": "checking"}, headers=headers)
    account_id = r.json()["id"]

    r = await client.get("/categories?type=income", headers=headers)
    income_cat = r.json()["items"][0]["id"]
    r = await client.get("/categories?type=expense", headers=headers)
    expense_cat = r.json()["items"][0]["id"]

    return account_id, income_cat, expense_cat


async def test_balance_column_matches_aggregation(client: AsyncClient, make_user) -> None:
    """After a bunch of operations, the materialized column equals the SQL aggregate."""
    _, headers = await make_user()
    account_id, income_cat, expense_cat = await _setup(client, headers)

    # Income +3000
    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "income",
            "amount": "3000.00",
        },
        headers=headers,
    )
    # Expense 250.50
    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "250.50",
        },
        headers=headers,
    )
    # Income +100 (will be deleted)
    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "income",
            "amount": "100.00",
        },
        headers=headers,
    )
    to_delete = r.json()["id"]

    # Delete the +100 → balance goes back
    await client.delete(f"/transactions/{to_delete}", headers=headers)

    # Transfer 500 to another account
    r = await client.post("/accounts", json={"name": "Dest", "type": "wallet"}, headers=headers)
    dest_id = r.json()["id"]

    await client.post(
        "/transfers",
        json={
            "from_account_id": account_id,
            "to_account_id": dest_id,
            "amount": "500.00",
        },
        headers=headers,
    )

    # Balance from column (via API)
    r = await client.get(f"/accounts/{account_id}/balance", headers=headers)
    column_balance = Decimal(r.json()["balance"])

    # Balance from SQL aggregate (direct, bypassing the column)
    async with AsyncSessionLocal() as session:
        agg = await TransactionRepository(session).balance_for_account(account_id)

    assert column_balance == agg
    assert column_balance == Decimal("2249.50")  # 3000 - 250.50 - 500
