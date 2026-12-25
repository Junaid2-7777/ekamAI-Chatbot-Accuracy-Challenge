"""Bounded connection ownership, volatile registrations and snapshot lifetimes."""

import asyncio
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from time import monotonic
from typing import TYPE_CHECKING, TypeVar

import psycopg
from psycopg import errors

from support.catalog import Catalog, discover
from support.evidence import Missing
from support.network import Network, Target

if TYPE_CHECKING:
    from support.dialogue import Frame


class Busy(Exception):
    pass


@dataclass(slots=True)
class Session:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    frame: "Frame | None" = None
    version: int = 0


@dataclass(slots=True, eq=False, repr=False)
class Source:
    target: Target
    catalog: Catalog = field(default_factory=lambda: Catalog((), ()))
    lock: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(3))
    sessions: dict[str, Session] = field(default_factory=dict)

    def session(self, key: str) -> Session:
        if key not in self.sessions:
            if len(self.sessions) >= 2048:
                raise Busy()
            self.sessions[key] = Session()
        return self.sessions[key]


@dataclass(slots=True, repr=False)
class Idle:
    source: Source
    connection: psycopg.AsyncConnection
    since: float


class Sockets:
    """One condition protects the global physical cap, including idle connections.

    An idle socket may be evicted in favour of a different source. The registration
    and its user constraints outlive the socket. Never switch roles on a connection.
    """

    def __init__(self, network: Network, limit: int = 12, idle_seconds: float = 90):
        self.network = network
        self.limit = limit
        self.idle_seconds = idle_seconds
        self.idle: list[Idle] = []
        self.count = 0
        self.changed = asyncio.Condition()
        self.stopped = False

    async def expire(self, *, shutdown: bool = False):
        async with self.changed:
            self.stopped |= shutdown
            while self.idle and (self.stopped or monotonic() - self.idle[0].since >= self.idle_seconds):
                await self.idle.pop(0).connection.close()
                self.count -= 1
            self.changed.notify_all()

    async def _take(self, source: Source):
        async with self.changed:
            while not self.stopped:
                for i, item in enumerate(self.idle):
                    if item.source is source:
                        self.idle.pop(i)
                        if not item.connection.closed and monotonic() - item.since < self.idle_seconds:
                            return item.connection
                        await item.connection.close()
                        self.count -= 1
                        break
                if self.count < self.limit:
                    self.count += 1
                    break
                if self.idle:
                    await self.idle.pop(0).connection.close()
                    break
                await self.changed.wait()
            else:
                raise Busy()
        try:
            return await self.network.dial(source.target)
        except BaseException:
            await self._release(None, source)
            raise

    async def _release(self, conn: psycopg.AsyncConnection | None, source: Source):
        async with self.changed:
            if conn is None or conn.closed or self.stopped:
                if conn is not None:
                    await conn.close()
                self.count -= 1
            else:
                self.idle.append(Idle(source, conn, monotonic()))
            self.changed.notify_all()

    @asynccontextmanager
    async def snapshot(self, source: Source) -> AsyncIterator[psycopg.AsyncConnection]:
        async with source.lock:
            conn = await self._take(source)
            try:
                # One parameter-free control batch keeps remote latency independent of
                # the number of transaction settings. All user values use bound reads.
                await conn.execute("""
                    BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
                    SET LOCAL search_path = pg_catalog;
                    SET LOCAL statement_timeout = '2500ms';
                    SET LOCAL lock_timeout = '500ms';
                    SET LOCAL idle_in_transaction_session_timeout = '10s';
                    SET LOCAL TIME ZONE 'UTC';
                    SET LOCAL DateStyle = 'ISO, YMD'
                """)
                try:
                    yield conn
                except Missing:
                    # Evidence gaps are normal. Release a healthy socket after rollback.
                    await conn.execute("ROLLBACK")
                    raise
                else:
                    await conn.execute("COMMIT")
            except BaseException:
                if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
                    await conn.close()
                raise
            finally:
                await self._release(conn, source)


T = TypeVar("T")


class Registry:
    def __init__(self, network: Network, capacity: int = 48, sockets: int = 12, *, continuity=None):
        self.sources: dict[str, Source] = {}
        self.network = network
        self.capacity = capacity
        self.pool = Sockets(network, sockets)
        self.connecting = asyncio.Semaphore(3)
        self.pending = 0
        self.continuity = continuity
        self.resume_locks = [asyncio.Lock() for _ in range(16)]

    async def connect(self, uri: str) -> str:
        target = self.network.parse(uri)
        handle = self.continuity.issue(target) if self.continuity else secrets.token_urlsafe(24)
        await self._register(target, handle)
        return handle

    async def lookup(self, handle: str) -> Source | None:
        if (source := self.sources.get(handle)) or not self.continuity:
            return source
        target = self.continuity.restore(handle)
        if not target:
            return None
        async with self.resume_locks[hash(handle) % len(self.resume_locks)]:
            if handle not in self.sources:
                await self._register(target, handle)
            return self.sources[handle]

    async def _register(self, target: Target, handle: str):
        if len(self.sources) + self.pending >= self.capacity or self.pending >= 9:
            raise Busy()
        self.pending += 1
        try:
            source = Source(target)
            async with self.connecting, self.pool.snapshot(source) as conn:
                source.catalog = await discover(conn)
            if self.pool.stopped:
                raise Busy()
            if handle in self.sources:
                raise Busy()
            self.sources[handle] = source
        finally:
            self.pending -= 1

    async def read(
        self, source: Source, reader: Callable[[psycopg.AsyncConnection, Catalog], Awaitable[T]]
    ) -> T:
        refresh = False
        for attempt in range(2):
            try:
                async with self.pool.snapshot(source) as conn:
                    if refresh:
                        source.catalog = await discover(conn)
                    return await reader(conn, source.catalog)
            except (errors.UndefinedColumn, errors.UndefinedTable):
                if attempt:
                    raise
                refresh = True
            except psycopg.OperationalError as exc:
                if attempt or (
                    exc.sqlstate
                    and not exc.sqlstate.startswith("08")
                    and exc.sqlstate not in {"57P01", "57P02", "57P03"}
                ):
                    raise
                # A stale idle socket can fail on BEGIN. A retry always redoes the entire read.
        raise Busy()

    async def close(self):
        self.sources.clear()
        await self.pool.expire(shutdown=True)
