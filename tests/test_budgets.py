from httpx import AsyncClient

MONTH = "2026-06"


async def _setup_account_and_categories(client: AsyncClient, headers: dict[str, str]):
    r = await client.post(
        "/accounts",
        json={"name": "Conta", "type": "checking"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    account_id = r.json()["id"]

    r = await client.get("/categories?type=expense", headers=headers)
    expense_cats = r.json()["items"]
    food_cat = next(c for c in expense_cats if c["name"] == "Alimentação")

    return account_id, food_cat["id"]


async def test_create_budget(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["month"] == MONTH
    assert data["amount"] == "800.00"
    assert data["category_id"] == cat_id


async def test_create_budget_duplicate_returns_409(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "900.00"},
        headers=headers,
    )
    assert r.status_code == 409


async def test_create_budget_unknown_category_returns_404(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/budgets",
        json={
            "category_id": "00000000-0000-0000-0000-000000000000",
            "month": MONTH,
            "amount": "800.00",
        },
        headers=headers,
    )
    assert r.status_code == 404


async def test_create_budget_invalid_month_format(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": "2026/06", "amount": "800.00"},
        headers=headers,
    )
    assert r.status_code == 422


async def test_list_budgets_paginated(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    for m in ("2026-06", "2026-07", "2026-08"):
        await client.post(
            "/budgets",
            json={"category_id": cat_id, "month": m, "amount": "800.00"},
            headers=headers,
        )

    r = await client.get("/budgets?limit=2", headers=headers)
    body = r.json()
    assert len(body["items"]) == 2
    assert body["total"] == 3


async def test_list_budgets_filter_by_month(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    for m in ("2026-06", "2026-07"):
        await client.post(
            "/budgets",
            json={"category_id": cat_id, "month": m, "amount": "800.00"},
            headers=headers,
        )

    r = await client.get(f"/budgets?month={MONTH}", headers=headers)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["month"] == MONTH


async def test_update_budget(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    budget_id = r.json()["id"]

    r = await client.patch(f"/budgets/{budget_id}", json={"amount": "1000.00"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["amount"] == "1000.00"


async def test_delete_budget(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    _, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    budget_id = r.json()["id"]

    r = await client.delete(f"/budgets/{budget_id}", headers=headers)
    assert r.status_code == 204

    r = await client.get(f"/budgets/{budget_id}", headers=headers)
    assert r.status_code == 404


async def test_budget_consumption(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    budget_id = r.json()["id"]

    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": cat_id,
            "type": "expense",
            "amount": "250.00",
            "occurred_at": "2026-06-15T10:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": cat_id,
            "type": "expense",
            "amount": "150.00",
            "occurred_at": "2026-06-20T10:00:00Z",
        },
        headers=headers,
    )

    r = await client.get(f"/budgets/{budget_id}/consumption", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["month"] == MONTH
    assert body["amount"] == "800.00"
    assert body["spent"] == "400.00"
    assert body["remaining"] == "400.00"


async def test_budget_consumption_only_same_month(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, cat_id = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/budgets",
        json={"category_id": cat_id, "month": MONTH, "amount": "800.00"},
        headers=headers,
    )
    budget_id = r.json()["id"]

    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": cat_id,
            "type": "expense",
            "amount": "999.00",
            "occurred_at": "2026-07-01T00:00:00Z",
        },
        headers=headers,
    )

    r = await client.get(f"/budgets/{budget_id}/consumption", headers=headers)
    assert r.json()["spent"] == "0.00"


async def test_budgets_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    _, ana_cat = await _setup_account_and_categories(client, ana_headers)

    r = await client.post(
        "/budgets",
        json={"category_id": ana_cat, "month": MONTH, "amount": "800.00"},
        headers=ana_headers,
    )
    ana_budget_id = r.json()["id"]

    r = await client.get("/budgets", headers=bruno_headers)
    assert r.json()["total"] == 0

    r = await client.get(f"/budgets/{ana_budget_id}", headers=bruno_headers)
    assert r.status_code == 404

    r = await client.delete(f"/budgets/{ana_budget_id}", headers=bruno_headers)
    assert r.status_code == 404


async def test_create_budget_requires_auth(client: AsyncClient) -> None:
    r = await client.post(
        "/budgets",
        json={
            "category_id": "00000000-0000-0000-0000-000000000000",
            "month": MONTH,
            "amount": "800.00",
        },
    )
    assert r.status_code == 401
