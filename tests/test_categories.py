from httpx import AsyncClient


async def test_register_creates_default_categories(client: AsyncClient, unique_email: str) -> None:
    r = await client.post("/auth/register", json={"email": unique_email, "password": "password123"})
    assert r.status_code == 201

    r2 = await client.post("/auth/login", json={"email": unique_email, "password": "password123"})
    token = r2.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    r3 = await client.get("/categories?limit=100", headers=headers)
    assert r3.status_code == 200
    body = r3.json()
    assert body["total"] == 12

    names = {c["name"] for c in body["items"]}
    assert "Salário" in names
    assert "Alimentação" in names
    assert "Transporte" in names

    types = {c["type"] for c in body["items"]}
    assert types == {"income", "expense"}


async def test_create_category(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/categories",
        json={"name": "Cripto", "type": "expense"},
        headers=headers,
    )
    assert r.status_code == 201
    data = r.json()
    assert data["name"] == "Cripto"
    assert data["type"] == "expense"


async def test_create_category_duplicate(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    # "Salário" já existe como padrão
    r = await client.post(
        "/categories", json={"name": "Salário", "type": "income"}, headers=headers
    )
    assert r.status_code == 409


async def test_create_category_duplicate_case_insensitive(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/categories", json={"name": "salário", "type": "income"}, headers=headers
    )
    assert r.status_code == 409


async def test_list_categories_filter_by_type(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()

    r = await client.get("/categories?type=income&limit=100", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 4
    assert all(c["type"] == "income" for c in body["items"])

    r = await client.get("/categories?type=expense&limit=100", headers=headers)
    assert r.json()["total"] == 8


async def test_categories_paginated(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.get("/categories?limit=5&offset=0", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 5
    assert body["total"] == 12


async def test_update_category(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post("/categories", json={"name": "Old", "type": "expense"}, headers=headers)
    category_id = r.json()["id"]

    r = await client.patch(f"/categories/{category_id}", json={"name": "New"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["name"] == "New"


async def test_delete_category(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    r = await client.post(
        "/categories", json={"name": "ToDelete", "type": "expense"}, headers=headers
    )
    category_id = r.json()["id"]

    r = await client.delete(f"/categories/{category_id}", headers=headers)
    assert r.status_code == 204

    r = await client.get(f"/categories/{category_id}", headers=headers)
    assert r.status_code == 404


async def test_categories_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    r = await client.post(
        "/categories",
        json={"name": "AnaOnly", "type": "expense"},
        headers=ana_headers,
    )
    ana_category_id = r.json()["id"]

    r = await client.get(f"/categories/{ana_category_id}", headers=bruno_headers)
    assert r.status_code == 404

    r = await client.get("/categories?limit=100", headers=bruno_headers)
    names = {c["name"] for c in r.json()["items"]}
    assert "AnaOnly" not in names


async def test_create_category_requires_auth(client: AsyncClient) -> None:
    r = await client.post("/categories", json={"name": "NoAuth", "type": "expense"})
    assert r.status_code == 401
