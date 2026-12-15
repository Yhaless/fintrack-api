from httpx import AsyncClient


async def _setup_account_and_categories(client: AsyncClient, headers: dict[str, str]):
    r = await client.post("/accounts", json={"name": "Conta", "type": "checking"}, headers=headers)
    assert r.status_code == 201, r.text
    account_id = r.json()["id"]

    r = await client.get("/categories?type=income", headers=headers)
    income_cat = r.json()["items"][0]["id"]
    r = await client.get("/categories?type=expense", headers=headers)
    expense_cat = r.json()["items"][0]["id"]

    return account_id, income_cat, expense_cat


async def test_create_transaction_income(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, income_cat, _ = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "income",
            "amount": "1000.00",
            "description": "Salário",
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["amount"] == "1000.00"
    assert data["type"] == "income"
    assert data["transfer_id"] is None


async def test_create_transaction_amount_serialized_as_string(
    client: AsyncClient, make_user
) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "12.50",
        },
        headers=headers,
    )
    assert r.status_code == 201
    assert r.json()["amount"] == "12.50"
    assert isinstance(r.json()["amount"], str)


async def test_create_transaction_amount_zero_rejected(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "0.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_create_transaction_amount_negative_rejected(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "-1.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_create_transaction_amount_too_many_decimals(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.123",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_create_transaction_category_type_mismatch(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, income_cat, _ = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_create_transaction_archived_account_rejected(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    await client.patch(f"/accounts/{account_id}", json={"is_archived": True}, headers=headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_create_transaction_date_far_in_future_rejected(
    client: AsyncClient, make_user
) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.00",
            "occurred_at": "2099-01-01T00:00:00Z",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_list_transactions_paginated(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    for i in range(3):
        r = await client.post(
            "/transactions",
            json={
                "account_id": account_id,
                "category_id": expense_cat,
                "type": "expense",
                "amount": f"{10 + i}.00",
            },
            headers=headers,
        )
        assert r.status_code == 201

    r = await client.get("/transactions?limit=2&offset=0", headers=headers)
    body = r.json()
    assert len(body["items"]) == 2
    assert body["total"] == 3

    r2 = await client.get("/transactions?limit=2&offset=2", headers=headers)
    assert len(r2.json()["items"]) == 1


async def test_list_transactions_filter_by_account(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post("/accounts", json={"name": "Outra", "type": "wallet"}, headers=headers)
    b_id = r.json()["id"]

    await client.post(
        "/transactions",
        json={
            "account_id": a_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": b_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "20.00",
        },
        headers=headers,
    )

    r = await client.get(f"/transactions?account_id={a_id}", headers=headers)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["account_id"] == a_id


async def test_list_transactions_filter_by_type(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, income_cat, expense_cat = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "income",
            "amount": "100.00",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "50.00",
        },
        headers=headers,
    )

    r = await client.get("/transactions?type=income", headers=headers)
    assert r.json()["total"] == 1
    r = await client.get("/transactions?type=expense", headers=headers)
    assert r.json()["total"] == 1


async def test_balance_after_transactions(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, income_cat, expense_cat = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": income_cat,
            "type": "income",
            "amount": "1000.00",
        },
        headers=headers,
    )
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

    r = await client.get(f"/accounts/{account_id}/balance", headers=headers)
    assert r.status_code == 200
    assert r.json()["balance"] == "749.50"


async def test_balance_empty_account_zero(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, _ = await _setup_account_and_categories(client, headers)

    r = await client.get(f"/accounts/{account_id}/balance", headers=headers)
    assert r.status_code == 200
    assert r.json()["balance"] == "0.00"


async def test_delete_account_with_transactions_returns_409(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=headers,
    )

    r = await client.delete(f"/accounts/{account_id}", headers=headers)
    assert r.status_code == 409


async def test_delete_transaction_success(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    account_id, _, expense_cat = await _setup_account_and_categories(client, headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": account_id,
            "category_id": expense_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=headers,
    )
    tx_id = r.json()["id"]

    r = await client.delete(f"/transactions/{tx_id}", headers=headers)
    assert r.status_code == 204

    r = await client.get(f"/transactions/{tx_id}", headers=headers)
    assert r.status_code == 404


async def test_transactions_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    ana_account_id, _, ana_cat = await _setup_account_and_categories(client, ana_headers)

    r = await client.post(
        "/transactions",
        json={
            "account_id": ana_account_id,
            "category_id": ana_cat,
            "type": "expense",
            "amount": "10.00",
        },
        headers=ana_headers,
    )
    ana_tx_id = r.json()["id"]

    r = await client.get("/transactions", headers=bruno_headers)
    assert r.json()["total"] == 0

    r = await client.get(f"/transactions/{ana_tx_id}", headers=bruno_headers)
    assert r.status_code == 404

    r = await client.delete(f"/transactions/{ana_tx_id}", headers=bruno_headers)
    assert r.status_code == 404


async def test_create_transaction_requires_auth(client: AsyncClient) -> None:
    r = await client.post(
        "/transactions",
        json={
            "account_id": "00000000-0000-0000-0000-000000000000",
            "category_id": "00000000-0000-0000-0000-000000000000",
            "type": "expense",
            "amount": "10.00",
        },
    )
    assert r.status_code == 401
