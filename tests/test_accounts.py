from httpx import AsyncClient


async def test_create_account(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "Nubank", "type": "checking"}, headers=headers)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["name"] == "Nubank"
    assert data["type"] == "checking"
    assert data["is_archived"] is False
    assert "id" in data


async def test_create_account_strips_whitespace(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/accounts",
        json={"name": "  Nubank  ", "type": "checking"},
        headers=headers,
    )
    assert r.status_code == 201
    assert r.json()["name"] == "Nubank"


async def test_create_account_blank_name(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "   ", "type": "checking"}, headers=headers)
    assert r.status_code == 422


async def test_create_account_invalid_type(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "X", "type": "invalid"}, headers=headers)
    assert r.status_code == 422


async def test_create_account_duplicate_name(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    await client.post("/accounts", json={"name": "Nubank", "type": "checking"}, headers=headers)
    r = await client.post("/accounts", json={"name": "Nubank", "type": "savings"}, headers=headers)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


async def test_create_account_duplicate_name_case_insensitive(
    client: AsyncClient, make_user
) -> None:
    _, headers = await make_user()
    await client.post("/accounts", json={"name": "Nubank", "type": "checking"}, headers=headers)
    r = await client.post("/accounts", json={"name": "nubank", "type": "savings"}, headers=headers)
    assert r.status_code == 409


async def test_create_account_requires_auth(client: AsyncClient) -> None:
    r = await client.post("/accounts", json={"name": "NoAuth", "type": "checking"})
    assert r.status_code == 401


async def test_list_accounts_paginated(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    for i in range(3):
        r = await client.post(
            "/accounts",
            json={"name": f"Account {i}", "type": "checking"},
            headers=headers,
        )
        assert r.status_code == 201

    r = await client.get("/accounts?limit=2&offset=0", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 2
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 0

    r2 = await client.get("/accounts?limit=2&offset=2", headers=headers)
    assert len(r2.json()["items"]) == 1


async def test_list_accounts_empty(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.get("/accounts", headers=headers)
    assert r.status_code == 200
    assert r.json()["total"] == 0
    assert r.json()["items"] == []


async def test_get_account_not_found(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.get("/accounts/00000000-0000-0000-0000-000000000000", headers=headers)
    assert r.status_code == 404


async def test_update_account(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "Old", "type": "checking"}, headers=headers)
    account_id = r.json()["id"]

    r = await client.patch(f"/accounts/{account_id}", json={"name": "New"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["name"] == "New"
    assert r.json()["type"] == "checking"


async def test_update_account_duplicate_name(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    await client.post("/accounts", json={"name": "A", "type": "checking"}, headers=headers)
    r = await client.post("/accounts", json={"name": "B", "type": "checking"}, headers=headers)
    b_id = r.json()["id"]

    r = await client.patch(f"/accounts/{b_id}", json={"name": "A"}, headers=headers)
    assert r.status_code == 409


async def test_update_account_same_name_no_conflict(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "Nubank", "type": "checking"}, headers=headers)
    account_id = r.json()["id"]

    r = await client.patch(f"/accounts/{account_id}", json={"name": "Nubank"}, headers=headers)
    assert r.status_code == 200


async def test_archive_account(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/accounts", json={"name": "Old", "type": "checking"}, headers=headers)
    account_id = r.json()["id"]

    r = await client.patch(f"/accounts/{account_id}", json={"is_archived": True}, headers=headers)
    assert r.status_code == 200
    assert r.json()["is_archived"] is True


async def test_delete_account(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/accounts", json={"name": "ToDelete", "type": "checking"}, headers=headers
    )
    account_id = r.json()["id"]

    r = await client.delete(f"/accounts/{account_id}", headers=headers)
    assert r.status_code == 204

    r = await client.get(f"/accounts/{account_id}", headers=headers)
    assert r.status_code == 404


async def test_accounts_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    r = await client.post(
        "/accounts",
        json={"name": "Ana's Nubank", "type": "checking"},
        headers=ana_headers,
    )
    ana_account_id = r.json()["id"]

    # Bruno não vê a conta da Ana na listagem
    r = await client.get("/accounts", headers=bruno_headers)
    assert r.json()["total"] == 0

    # Bruno não consegue ler
    r = await client.get(f"/accounts/{ana_account_id}", headers=bruno_headers)
    assert r.status_code == 404

    # Bruno não consegue atualizar
    r = await client.patch(
        f"/accounts/{ana_account_id}",
        json={"name": "Hacked"},
        headers=bruno_headers,
    )
    assert r.status_code == 404

    # Bruno não consegue deletar
    r = await client.delete(f"/accounts/{ana_account_id}", headers=bruno_headers)
    assert r.status_code == 404

    # A conta da Ana continua intacta
    r = await client.get(f"/accounts/{ana_account_id}", headers=ana_headers)
    assert r.status_code == 200
    assert r.json()["name"] == "Ana's Nubank"


async def test_same_name_different_users_allowed(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    r1 = await client.post(
        "/accounts",
        json={"name": "Nubank", "type": "checking"},
        headers=ana_headers,
    )
    assert r1.status_code == 201

    r2 = await client.post(
        "/accounts",
        json={"name": "Nubank", "type": "checking"},
        headers=bruno_headers,
    )
    assert r2.status_code == 201
