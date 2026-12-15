import pytest
from httpx import AsyncClient


async def _setup_two_accounts(client: AsyncClient, headers: dict[str, str]):
    r = await client.post("/accounts", json={"name": "Origem", "type": "checking"}, headers=headers)
    a_id = r.json()["id"]
    r = await client.post("/accounts", json={"name": "Destino", "type": "wallet"}, headers=headers)
    b_id = r.json()["id"]
    return a_id, b_id


async def test_create_transfer(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "200.00",
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["amount"] == "200.00"
    assert data["from_account_id"] == a_id
    assert data["to_account_id"] == b_id


async def test_transfer_creates_two_legs(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "200.00",
        },
        headers=headers,
    )
    transfer_id = r.json()["id"]

    r = await client.get("/transactions", headers=headers)
    items = r.json()["items"]
    assert len(items) == 2

    legs = [t for t in items if t["transfer_id"] == transfer_id]
    assert len(legs) == 2

    types = {leg["type"] for leg in legs}
    assert types == {"income", "expense"}

    accounts = {leg["account_id"] for leg in legs}
    assert accounts == {a_id, b_id}


async def test_transfer_updates_both_balances(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "100.00",
        },
        headers=headers,
    )

    r = await client.get(f"/accounts/{a_id}/balance", headers=headers)
    assert r.json()["balance"] == "-100.00"

    r = await client.get(f"/accounts/{b_id}/balance", headers=headers)
    assert r.json()["balance"] == "100.00"


async def test_transfer_same_account_rejected(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, _ = await _setup_two_accounts(client, headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": a_id,
            "amount": "100.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_transfer_archived_account_rejected(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    await client.patch(f"/accounts/{a_id}", json={"is_archived": True}, headers=headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "100.00",
        },
        headers=headers,
    )
    assert r.status_code == 422


async def test_delete_transfer_deletes_both_legs(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "200.00",
        },
        headers=headers,
    )
    transfer_id = r.json()["id"]

    r = await client.delete(f"/transfers/{transfer_id}", headers=headers)
    assert r.status_code == 204

    r = await client.get("/transactions", headers=headers)
    assert r.json()["total"] == 0

    r = await client.get(f"/transfers/{transfer_id}", headers=headers)
    assert r.status_code == 404


async def test_delete_transfer_leg_returns_409(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "200.00",
        },
        headers=headers,
    )

    r = await client.get("/transactions", headers=headers)
    leg_id = r.json()["items"][0]["id"]

    r = await client.delete(f"/transactions/{leg_id}", headers=headers)
    assert r.status_code == 409


async def test_update_transfer_leg_returns_409(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "200.00",
        },
        headers=headers,
    )

    r = await client.get("/transactions", headers=headers)
    leg_id = r.json()["items"][0]["id"]

    r = await client.patch(
        f"/transactions/{leg_id}",
        json={"description": "trying to edit"},
        headers=headers,
    )
    assert r.status_code == 409


async def test_transfer_atomicity_on_failure(client: AsyncClient, make_user, monkeypatch) -> None:
    """Simula falha no meio da transferência e confirma que nada foi gravado."""
    _, headers = await make_user()
    a_id, b_id = await _setup_two_accounts(client, headers)

    from fintrack.transactions.repository import TransactionRepository

    original_create = TransactionRepository.create
    call_count = {"n": 0}

    async def failing_create(self, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 2:
            raise RuntimeError("simulated crash mid-transfer")
        return await original_create(self, **kwargs)

    monkeypatch.setattr(TransactionRepository, "create", failing_create)

    with pytest.raises(RuntimeError, match="simulated crash mid-transfer"):
        await client.post(
            "/transfers",
            json={
                "from_account_id": a_id,
                "to_account_id": b_id,
                "amount": "100.00",
            },
            headers=headers,
        )

    monkeypatch.undo()

    # Nenhuma das duas pernas nem a transferência devem ter sido gravadas
    r = await client.get("/transactions", headers=headers)
    assert r.json()["total"] == 0

    r = await client.get("/transfers", headers=headers)
    assert r.json()["total"] == 0

    r = await client.get(f"/accounts/{a_id}/balance", headers=headers)
    assert r.json()["balance"] == "0.00"


async def test_transfers_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    ana_a, ana_b = await _setup_two_accounts(client, ana_headers)

    r = await client.post(
        "/transfers",
        json={
            "from_account_id": ana_a,
            "to_account_id": ana_b,
            "amount": "50.00",
        },
        headers=ana_headers,
    )
    ana_transfer_id = r.json()["id"]

    r = await client.get("/transfers", headers=bruno_headers)
    assert r.json()["total"] == 0

    r = await client.get(f"/transfers/{ana_transfer_id}", headers=bruno_headers)
    assert r.status_code == 404

    r = await client.delete(f"/transfers/{ana_transfer_id}", headers=bruno_headers)
    assert r.status_code == 404


async def test_create_transfer_requires_auth(client: AsyncClient) -> None:
    r = await client.post(
        "/transfers",
        json={
            "from_account_id": "00000000-0000-0000-0000-000000000000",
            "to_account_id": "00000000-0000-0000-0000-000000000001",
            "amount": "100.00",
        },
    )
    assert r.status_code == 401
