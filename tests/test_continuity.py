"""Simulate distinct regional workers. No cloud service is needed."""

import asyncio
import secrets
import time
from contextlib import asynccontextmanager

import httpx
import pytest

from evaluation.http import validate
from support.api import create_app
from support.continuity import Continuity
from support.dialogue import Frame
from support.network import Network


class Temporary:
    def __init__(self):
        self.data = {}
        self.down = False

    async def get(self, k):
        if self.down:
            raise ConnectionError()
        return self.data.get(k)

    async def set(self, k, v, ttl):
        if self.down:
            raise ConnectionError()
        assert 0 < ttl <= 3600
        self.data[k] = v


def instance(key=None, cache=None, until=None):
    return Continuity(
        key or secrets.token_urlsafe(32), until or int(time.time() + 3600), cache or Temporary()
    )


async def test_envelopes_bound_to_source_session_purpose_and_lifetime(monkeypatch):
    end = int(time.time() + 1800)
    cache = Temporary()
    a = instance(until=end, cache=cache)
    b = instance(until=end, cache=cache)
    target = Network().parse("postgresql://role:CANARY@db.example.org/fiction")
    h = a.issue(target)
    assert a.restore(h) == target
    assert a.issue(target) != h and "CANARY" not in h
    assert a.restore(h[:-3]) is None and b.restore(h) is None
    frame = Frame("catalog", "price").edit(match_subject="SUBJECT_CANARY")
    await a.write(h, "SESSION_CANARY", frame)
    assert await a.read(h, "SESSION_CANARY", None) == frame
    assert "CANARY" not in str(cache.data)
    assert await b.read(h, "SESSION_CANARY", None) is None
    sealed = next(iter(cache.data.values()))
    assert a.restore(sealed) is None
    await a.write(h, "other", None)
    second = list(cache.data)[1]
    cache.data[second] = sealed
    assert await a.read(h, "other", None) is None
    cache.down = True
    assert await a.read(h, "SESSION_CANARY", frame) == frame
    assert not await a.write(h, "SESSION_CANARY", None)
    cache.down = False
    monkeypatch.setattr("support.continuity.time", lambda: end)
    assert a.restore(h) is None
    assert await a.read(h, "SESSION_CANARY", None) is None
    assert not await a.write(h, "SESSION_CANARY", frame)


@pytest.mark.postgres
def test_registered_once_across_workers(pg):
    db = pg.database()
    with db.owner() as owner:
        owner.execute("CREATE TABLE products(name text,price_inr int,qty_available int)")
        owner.execute("INSERT INTO products VALUES('Copper mug',164,7),('Honey mug',230,3)")
    db.grant()
    network = Network(fixture_port=pg.port)
    key = secrets.token_urlsafe(32)
    end = int(time.time() + 3600)
    cache = Temporary()

    @asynccontextmanager
    async def worker():
        app = create_app(network, continuity=instance(key, cache, end))
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://owned.invalid"
            ) as c,
        ):
            yield c, app.state.registry

    async def check():
        session = "SESSION_CANARY"

        async def ask(c, h, msg, s=session):
            r = await c.post("/chat", json=dict(source_id=h, session_id=s, message=msg))
            assert "no-store" in r.headers["cache-control"]
            return validate(r)

        async with worker() as (c, reg):
            h = validate(await c.post("/connect", json={"db_url": db.url}), connect=True)
            h2 = validate(await c.post("/connect", json={"db_url": db.url}), connect=True)
            assert h != h2 and "127.0.0.1" not in h
            assert "164" in (await ask(c, h, "Copper mug price?"))["answer"]
            assert "230" in (await ask(c, h2, "Honey mug price?"))["answer"]
            assert len(reg.sources) == 2
            assert len(cache.data) == 2
        assert not reg.sources and not reg.pool.count
        for value in (db.url, session, h, "Copper", "Honey", "CANARY", "₹164"):
            assert value not in repr(cache.data)
        with db.owner() as owner:
            owner.execute("UPDATE products SET qty_available=27 WHERE name='Copper mug'")
        async with worker() as (c, reg):
            assert (await ask(c, h + "A", "price?"))["handoff"]
            assert not reg.sources
            values = await asyncio.gather(*(ask(c, h, "how many in stock?", str(i)) for i in range(5)))
            assert all(v["handoff"] for v in values)
            assert len(reg.sources) == 1
            assert "27 in stock" in (await ask(c, h, "and stock?"))["answer"]
            assert "3 in stock" in (await ask(c, h2, "and stock?"))["answer"]
            assert (await ask(c, h, "Cancel my order"))["handoff"]
        async with worker() as (c, reg):
            assert (await ask(c, h, "and stock?"))["handoff"]
            assert "230" in (await ask(c, h2, "and price?"))["answer"]
        cache.data.clear()
        async with worker() as (c, reg):
            assert (await ask(c, h, "and stock?"))["handoff"]
            assert "27 in stock" in (await ask(c, h, "Copper mug stock?"))["answer"]

    asyncio.run(check(), loop_factory=asyncio.SelectorEventLoop)
