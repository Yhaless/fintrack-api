from httpx import AsyncClient

PASSWORD = "password123"


async def _register_and_login(client: AsyncClient, email: str) -> tuple[str, str]:
    """Cria usuário e devolve (access_token, refresh_token)."""
    r = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    r = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    body = r.json()
    return body["access_token"], body["refresh_token"]


async def test_register_success(client: AsyncClient, unique_email: str) -> None:
    r = await client.post("/auth/register", json={"email": unique_email, "password": PASSWORD})
    assert r.status_code == 201
    data = r.json()
    assert data["email"] == unique_email
    assert data["is_active"] is True
    assert data["is_admin"] is False
    assert "id" in data
    assert "hashed_password" not in data


async def test_register_duplicate_email(client: AsyncClient, unique_email: str) -> None:
    payload = {"email": unique_email, "password": PASSWORD}
    r1 = await client.post("/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/auth/register", json=payload)
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "conflict"


async def test_register_short_password(client: AsyncClient, unique_email: str) -> None:
    r = await client.post("/auth/register", json={"email": unique_email, "password": "short"})
    assert r.status_code == 422


async def test_register_invalid_email(client: AsyncClient) -> None:
    r = await client.post("/auth/register", json={"email": "not-an-email", "password": PASSWORD})
    assert r.status_code == 422


async def test_login_success(client: AsyncClient, unique_email: str) -> None:
    access, refresh = await _register_and_login(client, unique_email)
    assert access
    assert refresh
    assert access != refresh


async def test_login_wrong_password(client: AsyncClient, unique_email: str) -> None:
    await client.post("/auth/register", json={"email": unique_email, "password": PASSWORD})
    r = await client.post("/auth/login", json={"email": unique_email, "password": "wrong-pass"})
    assert r.status_code == 401


async def test_login_nonexistent_email(client: AsyncClient, unique_email: str) -> None:
    r = await client.post("/auth/login", json={"email": unique_email, "password": PASSWORD})
    assert r.status_code == 401


async def test_refresh_rotates_token(client: AsyncClient, unique_email: str) -> None:
    _, old_refresh = await _register_and_login(client, unique_email)

    r1 = await client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert r1.status_code == 200
    new_refresh = r1.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Reutilizar o token antigo falha
    r2 = await client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert r2.status_code == 401


async def test_refresh_invalid_token(client: AsyncClient) -> None:
    r = await client.post("/auth/refresh", json={"refresh_token": "definitely-not-a-real-token"})
    assert r.status_code == 401


async def test_logout_revokes_refresh(client: AsyncClient, unique_email: str) -> None:
    _, refresh = await _register_and_login(client, unique_email)

    r = await client.post("/auth/logout", json={"refresh_token": refresh})
    assert r.status_code == 204

    r2 = await client.post("/auth/refresh", json={"refresh_token": refresh})
    assert r2.status_code == 401


async def test_users_me_requires_token(client: AsyncClient) -> None:
    r = await client.get("/users/me")
    assert r.status_code == 401


async def test_users_me_invalid_token(client: AsyncClient) -> None:
    r = await client.get("/users/me", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert r.status_code == 401


async def test_users_me_returns_current_user(client: AsyncClient, unique_email: str) -> None:
    access, _ = await _register_and_login(client, unique_email)

    r = await client.get("/users/me", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 200
    assert r.json()["email"] == unique_email
