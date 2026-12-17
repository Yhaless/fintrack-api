import asyncio
from decimal import Decimal

from httpx import AsyncClient


async def test_concurrent_transfers_preserve_balance(client: AsyncClient, make_user) -> None:
    """Two concurrent transfers must not lose updates (proves FOR UPDATE works)."""
    _, headers = await make_user()

    r = await client.post("/accounts", json={"name": "Src", "type": "checking"}, headers=headers)
    src = r.json()["id"]
    r = await client.post("/accounts", json={"name": "Dst", "type": "wallet"}, headers=headers)
    dst = r.json()["id"]

    r = await client.get("/categories?type=income", headers=headers)
    income_cat = r.json()["items"][0]["id"]

    # Seed 1000
    await client.post(
        "/transactions",
        json={
            "account_id": src,
            "category_id": income_cat,
            "type": "income",
            "amount": "1000.00",
        },
        headers=headers,
    )

    # Fire two concurrent transfers of 100 each
    responses = await asyncio.gather(
        client.post(
            "/transfers",
            json={"from_account_id": src, "to_account_id": dst, "amount": "100.00"},
            headers=headers,
        ),
        client.post(
            "/transfers",
            json={"from_account_id": src, "to_account_id": dst, "amount": "100.00"},
            headers=headers,
        ),
    )
    assert all(r.status_code == 201 for r in responses), [r.text for r in responses]

    r = await client.get(f"/accounts/{src}/balance", headers=headers)
    assert Decimal(r.json()["balance"]) == Decimal("800.00")

    r = await client.get(f"/accounts/{dst}/balance", headers=headers)
    assert Decimal(r.json()["balance"]) == Decimal("200.00")


async def test_concurrent_income_and_expense_same_account(client: AsyncClient, make_user) -> None:
    """One income and one expense concurrently on the same account: no lost update."""
    _, headers = await make_user()

    r = await client.post("/accounts", json={"name": "Conta", "type": "checking"}, headers=headers)
    acc = r.json()["id"]

    r = await client.get("/categories?type=income", headers=headers)
    income_cat = r.json()["items"][0]["id"]
    r = await client.get("/categories?type=expense", headers=headers)
    expense_cat = r.json()["items"][0]["id"]

    responses = await asyncio.gather(
        client.post(
            "/transactions",
            json={
                "account_id": acc,
                "category_id": income_cat,
                "type": "income",
                "amount": "500.00",
            },
            headers=headers,
        ),
        client.post(
            "/transactions",
            json={
                "account_id": acc,
                "category_id": expense_cat,
                "type": "expense",
                "amount": "200.00",
            },
            headers=headers,
        ),
    )
    assert all(r.status_code == 201 for r in responses), [r.text for r in responses]

    r = await client.get(f"/accounts/{acc}/balance", headers=headers)
    assert Decimal(r.json()["balance"]) == Decimal("300.00")
