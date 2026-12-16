import logging

from httpx import AsyncClient


async def test_response_has_request_id_header(client: AsyncClient) -> None:
    r = await client.get("/health/live")
    assert r.status_code == 200
    assert "X-Request-ID" in r.headers
    assert len(r.headers["X-Request-ID"]) == 36  # UUID4 length


async def test_request_id_echoed_when_provided(client: AsyncClient) -> None:
    custom_id = "11111111-2222-3333-4444-555555555555"
    r = await client.get("/health/live", headers={"X-Request-ID": custom_id})
    assert r.status_code == 200
    assert r.headers["X-Request-ID"] == custom_id


async def test_different_requests_get_different_ids(client: AsyncClient) -> None:
    r1 = await client.get("/health/live")
    r2 = await client.get("/health/live")
    assert r1.headers["X-Request-ID"] != r2.headers["X-Request-ID"]


async def test_access_log_is_json_with_request_id(client: AsyncClient, caplog) -> None:
    """The access log line must be structured and carry the request id."""
    with caplog.at_level(logging.INFO, logger="fintrack.access"):
        r = await client.get("/health/live")
        rid = r.headers["X-Request-ID"]

    matching = [rec for rec in caplog.records if rec.name == "fintrack.access"]
    assert matching, "no access log emitted"

    rec = matching[-1]
    assert getattr(rec, "request_id", None) == rid
    assert getattr(rec, "method", None) == "GET"
    assert getattr(rec, "path", None) == "/health/live"
    assert getattr(rec, "status", None) == 200
    assert isinstance(getattr(rec, "duration_ms", None), (int, float))
