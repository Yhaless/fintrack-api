from httpx import AsyncClient


async def test_login_rate_limited(client: AsyncClient) -> None:
    """6th login attempt within 1 minute returns 429."""
    for _ in range(5):
        r = await client.post(
            "/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpass"},
        )
        assert r.status_code == 401, r.text

    r = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpass"},
    )
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"


async def test_register_rate_limited(client: AsyncClient) -> None:
    """6th register attempt within 1 minute returns 429."""
    for i in range(5):
        r = await client.post(
            "/auth/register",
            json={"email": f"ratelimit-{i}@example.com", "password": "password123"},
        )
        assert r.status_code == 201, r.text

    r = await client.post(
        "/auth/register",
        json={"email": "ratelimit-overflow@example.com", "password": "password123"},
    )
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"


async def test_login_under_limit_succeeds(client: AsyncClient) -> None:
    """5 or fewer attempts within 1 minute are allowed."""
    for _ in range(5):
        r = await client.post(
            "/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpass"},
        )
        assert r.status_code == 401
