import asyncio
import sys

import psycopg
import pytest
from psycopg import sql

from support.catalog import UnusableSchema
from support.network import Network
from support.sources import Busy, Registry

pytestmark = pytest.mark.postgres


def run(coro):
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    return asyncio.run(coro)


def test_discover_restricted_catalog(practice):
    db, _ = practice

    async def check():
        registry = Registry(Network(fixture_port=db.port))
        try:
            source = registry.sources[await registry.connect(db.url)]
            assert len(source.catalog.relations) == 8
            assert sum(len(t.columns) for t in source.catalog.relations) == 52
            assert len(source.catalog.edges) == 7
            assert next(t for t in source.catalog.relations if t.name == "stock").pk == (
                "store_id",
                "variant_id",
            )
        finally:
            await registry.close()
        assert registry.pool.count == 0

    run(check())


def test_composite_key_and_snapshot(pg):
    db = pg.database()
    with db.owner() as c:
        c.execute("""
        CREATE SCHEMA "Desk Services";
        CREATE TABLE "Desk Services"."Group" (
            "Ref" text,"Place" text,seats int,taken int,PRIMARY KEY("Place","Ref"));
        CREATE TABLE "Desk Services"."line" (
            code text,branch text,price numeric(10,2),
            FOREIGN KEY(branch,code) REFERENCES "Desk Services"."Group"("Place","Ref"));
        INSERT INTO "Desk Services"."Group" VALUES ('A07','East',10,8);
        CREATE TABLE "Group" (id int PRIMARY KEY,hidden text,public_name varchar);
        CREATE TABLE internal_records (id int);
        """)
        c.execute(
            sql.SQL('GRANT SELECT(id,public_name) ON "Group" TO {}').format(sql.Identifier(db.role))
        )
    db.grant("Desk Services")

    async def check():
        r = Registry(Network(fixture_port=db.port))
        try:
            source = r.sources[await r.connect(db.url)]
            cat = source.catalog
            assert len(cat.relations) == 3
            (edge,) = cat.edges
            assert edge.source == ("branch", "code") and edge.target == ("Place", "Ref")
            assert cat.relation(edge.parent).pk == ("Place", "Ref")
            assert [f.name for t in cat.relations if t.schema == "public" for f in t.columns] == [
                "id",
                "public_name",
            ]
            async with r.pool.snapshot(source) as c:
                assert (await (await c.execute("SHOW transaction_read_only")).fetchone()) == ("on",)
                assert (await (await c.execute("SHOW transaction_isolation")).fetchone()) == (
                    "repeatable read",
                )
                old = (await (await c.execute('SELECT seats FROM "Desk Services"."Group"')).fetchone())[
                    0
                ]
                with db.owner() as owner:
                    owner.execute('UPDATE "Desk Services"."Group" SET seats=20,taken=15')
                n = (await (await c.execute('SELECT taken FROM "Desk Services"."Group"')).fetchone())[0]
                assert old - n == 2
            async with r.pool.snapshot(source) as c:
                assert (
                    await (await c.execute('SELECT seats-taken FROM "Desk Services"."Group"')).fetchone()
                ) == (5,)
        finally:
            await r.close()

    run(check())


def test_concurrent_registration_capacity_idle_and_recovery(pg):
    db = pg.database()
    with db.owner() as c:
        c.execute("CREATE TABLE books (title text PRIMARY KEY,price int)")
    db.grant()

    async def check():
        registry = Registry(Network(fixture_port=db.port), capacity=6, sockets=3)
        try:
            ids = await asyncio.gather(*(registry.connect(db.url) for _ in range(6)))
            assert len(set(ids)) == 6
            assert registry.pool.count <= 3
            with pytest.raises(Busy):
                await registry.connect(db.url)
            source = registry.sources[ids[0]]

            async def pid(c, cat):
                return (await (await c.execute("SELECT pg_backend_pid()")).fetchone())[0]

            p = await registry.read(source, pid)
            with db.owner() as writer:
                writer.execute("SELECT pg_terminate_backend(%s)", (p,))
            assert await registry.read(source, pid) != p
            registry.pool.idle_seconds = 0
            await registry.pool.expire()
            assert registry.pool.count == 0 and len(registry.sources) == 6
            assert await registry.read(source, pid) > 0

            async def exercise(c, cat):
                assert registry.pool.count <= 3
                await asyncio.sleep(0.005)

            await asyncio.gather(
                *(registry.read(registry.sources[ids[t % 6]], exercise) for t in range(12))
            )
            with db.owner() as owner:
                owner.execute("LOCK TABLE books IN ACCESS EXCLUSIVE MODE")
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    async with registry.pool.snapshot(source) as c:
                        await c.execute("SELECT 1 FROM public.books")
            assert await registry.read(source, pid) > 0
        finally:
            await registry.close()
        assert registry.pool.count == 0

    run(check())


def test_unusable_registration_unpublished(pg):
    db = pg.database()

    async def check():
        r = Registry(Network(fixture_port=db.port))
        with pytest.raises(UnusableSchema):
            await r.connect(db.url)
        assert not r.sources and not r.pool.count and not r.pending
        await r.close()

    run(check())
