from datetime import UTC, datetime

from httpx import AsyncClient

MONTH = "2026-06"


async def _setup_account_and_categories(client: AsyncClient, headers: dict[str, str]):
    r = await client.post(
        "/accounts",
        json={"name": "Conta", "type": "checking"},
        headers=headers,
    )
    account_id = r.json()["id"]

    r = await client.get("/categories?type=income", headers=headers)
    income_cats = r.json()["items"]
    salary_cat = next(c for c in income_cats if c["name"] == "Salário")

    r = await client.get("/categories?type=expense", headers=headers)
    expense_cats = r.json()["items"]
    food_cat = next(c for c in expense_cats if c["name"] == "Alimentação")
    transport_cat = next(c for c in expense_cats if c["name"] == "Transporte")

    return {
        "account_id": account_id,
        "salary_cat": salary_cat["id"],
        "food_cat": food_cat["id"],
        "transport_cat": transport_cat["id"],
    }


async def test_monthly_report_empty(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()

    r = await client.get(f"/reports/monthly?month={MONTH}", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["month"] == MONTH
    assert body["total_income"] == "0.00"
    assert body["total_expense"] == "0.00"
    assert body["balance"] == "0.00"
    assert body["by_category"] == []


async def test_monthly_report_totals(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    s = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["salary_cat"],
            "type": "income",
            "amount": "5000.00",
            "occurred_at": "2026-06-05T10:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["food_cat"],
            "type": "expense",
            "amount": "300.00",
            "occurred_at": "2026-06-10T10:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["transport_cat"],
            "type": "expense",
            "amount": "150.00",
            "occurred_at": "2026-06-15T10:00:00Z",
        },
        headers=headers,
    )

    r = await client.get(f"/reports/monthly?month={MONTH}", headers=headers)
    body = r.json()
    assert body["total_income"] == "5000.00"
    assert body["total_expense"] == "450.00"
    assert body["balance"] == "4550.00"


async def test_monthly_report_by_category(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    s = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["food_cat"],
            "type": "expense",
            "amount": "300.00",
            "occurred_at": "2026-06-10T10:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["transport_cat"],
            "type": "expense",
            "amount": "150.00",
            "occurred_at": "2026-06-15T10:00:00Z",
        },
        headers=headers,
    )

    r = await client.get(f"/reports/monthly?month={MONTH}", headers=headers)
    by_cat = r.json()["by_category"]
    assert len(by_cat) == 2

    food_entry = next(c for c in by_cat if c["category_name"] == "Alimentação")
    transport_entry = next(c for c in by_cat if c["category_name"] == "Transporte")
    assert food_entry["total"] == "300.00"
    assert food_entry["category_type"] == "expense"
    assert transport_entry["total"] == "150.00"


async def test_monthly_report_filters_by_month(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()
    s = await _setup_account_and_categories(client, headers)

    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["food_cat"],
            "type": "expense",
            "amount": "100.00",
            "occurred_at": "2026-06-15T10:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["food_cat"],
            "type": "expense",
            "amount": "200.00",
            "occurred_at": "2026-07-15T10:00:00Z",
        },
        headers=headers,
    )

    r = await client.get("/reports/monthly?month=2026-06", headers=headers)
    assert r.json()["total_expense"] == "100.00"

    r = await client.get("/reports/monthly?month=2026-07", headers=headers)
    assert r.json()["total_expense"] == "200.00"


async def test_monthly_report_excludes_transfers(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()

    r = await client.post("/accounts", json={"name": "A", "type": "checking"}, headers=headers)
    a_id = r.json()["id"]
    r = await client.post("/accounts", json={"name": "B", "type": "wallet"}, headers=headers)
    b_id = r.json()["id"]

    await client.post(
        "/transfers",
        json={
            "from_account_id": a_id,
            "to_account_id": b_id,
            "amount": "100.00",
        },
        headers=headers,
    )

    today = datetime.now(UTC).date()
    month = f"{today.year:04d}-{today.month:02d}"
    r = await client.get(f"/reports/monthly?month={month}", headers=headers)
    body = r.json()
    assert body["total_income"] == "0.00"
    assert body["total_expense"] == "0.00"
    assert body["balance"] == "0.00"
    assert body["by_category"] == []


async def test_monthly_report_default_month_is_current(client: AsyncClient, make_user) -> None:
    _, headers = await make_user()

    r = await client.get("/reports/monthly", headers=headers)
    assert r.status_code == 200
    today = datetime.now(UTC).date()
    assert r.json()["month"] == f"{today.year:04d}-{today.month:02d}"


async def test_reports_isolated_between_users(client: AsyncClient, make_user) -> None:
    _, ana_headers = await make_user()
    _, bruno_headers = await make_user()

    s = await _setup_account_and_categories(client, ana_headers)
    await client.post(
        "/transactions",
        json={
            "account_id": s["account_id"],
            "category_id": s["food_cat"],
            "type": "expense",
            "amount": "300.00",
            "occurred_at": "2026-06-10T10:00:00Z",
        },
        headers=ana_headers,
    )

    r = await client.get(f"/reports/monthly?month={MONTH}", headers=bruno_headers)
    assert r.json()["total_expense"] == "0.00"
    assert r.json()["by_category"] == []


async def test_reports_requires_auth(client: AsyncClient) -> None:
    r = await client.get(f"/reports/monthly?month={MONTH}")
    assert r.status_code == 401
