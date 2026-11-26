import json

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

import main
from main import app, get_currency_rates

RATES = {"base": "EUR", "rates": {"USD": 1.1, "GBP": 0.85, "AUD": 1.6},
         "updated_at": "2024-01-01T00:00:00+00:00"}


def mock_client(status=200, payload=None):
    
    def handler(request):
        return httpx.Response(status, json=payload or RATES)
    real = httpx.AsyncClient
    return lambda *a, **kw: real(*a, transport=httpx.MockTransport(handler), **kw)


async def first_event(client):
    
    async with client.stream("GET", "/events") as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        event, data = {}, None
        async for line in resp.aiter_lines():
            if line.startswith("event:"):
                event["event"] = line[6:].strip()
            elif line.startswith("data:"):
                event["data"] = line[5:].strip()
            elif line == "" and event:
                return event
    return event


async def test_rates_ok(monkeypatch):
    monkeypatch.setattr(main.httpx, "AsyncClient", mock_client())
    result = await get_currency_rates()
    assert set(result) == {"base", "rates", "updated_at"}
    assert result["rates"] == RATES["rates"]



async def test_rates_500(monkeypatch):
    monkeypatch.setattr(main.httpx, "AsyncClient", mock_client(status=500))
    with pytest.raises(httpx.HTTPStatusError):
        await get_currency_rates()


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app),
                           base_url="http://test") as c:
        yield c


async def test_sse_headers(client, monkeypatch):
    monkeypatch.setattr(main, "get_currency_rates", lambda: _ret(RATES))
    ev = await first_event(client)
    assert ev["event"] == "currency_update"


async def test_sse_update(client, monkeypatch):
    monkeypatch.setattr(main, "get_currency_rates", lambda: _ret(RATES))
    ev = await first_event(client)
    assert ev["event"] == "currency_update"
    assert json.loads(ev["data"])["rates"] == RATES["rates"]


async def test_sse_error(client, monkeypatch):
    async def boom():
        raise httpx.HTTPStatusError("503", request=httpx.Request("GET", "http://x"),
                                    response=httpx.Response(503))
    monkeypatch.setattr(main, "get_currency_rates", boom)
    ev = await first_event(client)
    assert ev["event"] == "error"
    assert json.loads(ev["data"])["message"].strip()


async def _ret(value):
    return value

