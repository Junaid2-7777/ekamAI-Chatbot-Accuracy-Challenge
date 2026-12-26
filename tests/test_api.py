import asyncio

import httpx
import pytest

from evaluation.http import chat, connect
from support.api import Ingress


@pytest.mark.postgres
def test_live_changes_and_isolation(pg, live):
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=30) as client:
        handles = []
        fixtures = []
        for price in (35, 173):
            db = pg.database()
            fixtures.append(db)
            with db.owner() as conn:
                conn.execute("""
                    CREATE TABLE products (sku text PRIMARY KEY, name text, sale_price int,
                            currency text,qty_available int,internal_note text);
                """)
                conn.execute(
                    "INSERT INTO products VALUES ('F09','Copper mug',%s,'EUR',7,'PRIVATE_CANARY')",
                    (price,),
                )
            db.grant()
            handles.append(connect(client, db))
        a, b = handles
        assert a != b
        assert "€35" in chat(client, a, "same", "Price of Copper mug?")["answer"]
        assert chat(client, b, "same", "and stock?")["handoff"]
        assert "€173" in chat(client, b, "same", "How much is F09?")["answer"]
        with fixtures[0].owner() as conn:
            conn.execute("UPDATE products SET sale_price=95,qty_available=5")
        assert "€95" in chat(client, a, "same", "how much now?")["answer"]
        assert "5 in stock" in chat(client, a, "same", "and stock?")["answer"]
        assert "7 in stock" in chat(client, b, "same", "and stock?")["answer"]
        assert chat(client, a, "other", "and stock?")["handoff"]
        assert chat(client, a, "same", "please cancel my order")["handoff"]
        assert chat(client, a, "same", "and stock?")["handoff"]
        assert not live.log.read_bytes()


@pytest.mark.postgres
def test_sanitized_inputs(live):
    with httpx.Client(base_url=live.origin, trust_env=False) as client:
        assert client.get("/docs").status_code == 404
        assert client.post("/chat/", json={}).status_code == 404
        for body in (
            {"db_url": 123},
            {"db_url": "postgres://test:CANARY@127.0.0.1/db"},
            {"unused": "CANARY"},
        ):
            r = client.post("/connect", json=body)
            assert r.status_code == 400 and "CANARY" not in r.text
        for raw in (b'{"source_id":1}', b'{"a":1,"a":2}', b"bad_CANARY", b'{"message":"\\ud800"}'):
            r = client.post("/chat", content=raw, headers={"Content-Type": "application/json"})
            assert r.status_code == 400 and "CANARY" not in r.text
        assert client.post("/chat", content="x").status_code == 415
        assert client.post("/chat", json={"message": "X" * 33000}).status_code == 413
        assert chat(client, "unregistered", "same", "tell me something")["handoff"]
        assert b"CANARY" not in live.log.read_bytes()


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/connect", "/chat"])
async def test_error_responses_keep_cache_policy(path):
    async def unresponsive(scope, receive, send):
        await asyncio.sleep(10)

    ingress = Ingress(unresponsive, 0.03, 0.03)
    fallback = 503 if path == "/connect" else 200
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ingress), base_url="http://test"
    ) as c:
        rejected = [
            (404, await c.get(path)),
            (404, await c.post("/unknown", json={})),
            (
                400,
                await c.post(
                    path, content=b'{"x":1,"x":2}', headers={"content-type": "application/json"}
                ),
            ),
            (415, await c.post(path, content=b"CANARY")),
            (413, await c.post(path, json={"x": "a" * 32769})),
            (fallback, await c.post(path, json={})),
        ]
        assert ingress.active[path] == 0
        ingress.active[path] = 100
        rejected.append((fallback, await c.post(path, json={})))
        assert ingress.active[path] == 100
    for expected, r in rejected:
        assert r.status_code == expected
        assert r.headers["cache-control"] == "private, no-store"
        assert r.headers["x-content-type-options"] == "nosniff"
        if expected == 200:
            assert r.json()["handoff"] is True
        else:
            assert r.json() == {"error": "Request unavailable"}
