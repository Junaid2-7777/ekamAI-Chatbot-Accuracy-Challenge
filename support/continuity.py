"""Optional single-region worker continuity. This module accepts no database results."""

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
from dataclasses import astuple
from time import time, time_ns

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from support.dialogue import Frame
from support.network import Target


def _encoded(b: bytes):
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _decoded(s: str):
    if len(s) > 32768 or not re.fullmatch(r"[A-Za-z0-9_-]+", s):
        raise ValueError()
    raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    if _encoded(raw) != s:
        raise ValueError()
    return raw


class RegionalCache:
    """Use only the regional runtime cache. Never place application state in the HTTP cache."""

    # Immediate readback was successful even when another worker got the old
    # value. Keep the changing turn open through the observed propagation window.
    propagation_seconds = 1.7

    @staticmethod
    def _client():
        # Use the injected client when provided. The SDK's fallback async client
        # prints error objects. Do not give that callback access to connection errors.
        from vercel.cache.cache_build import AsyncBuildCache
        from vercel.cache.context import get_context

        if (cache := get_context().async_cache) is not None:
            return cache
        return AsyncBuildCache(
            endpoint=os.environ["RUNTIME_CACHE_ENDPOINT"],
            headers=json.loads(os.environ["RUNTIME_CACHE_HEADERS"]),
        )

    async def get(self, key):
        return await self._client().get(key)

    async def set(self, key, value, ttl):
        await self._client().set(key, value, {"ttl": ttl})


class Continuity:
    """Opaque, authenticated capabilities keep the registration with its original caller.

    Never put the password, connection mapping or schema in a cache. A replacement worker
    rediscovers the catalog through a live connection before it can answer anything.
    Only encrypted customer constraints are eligible for the ephemeral session cache.
    """

    def __init__(self, key: str, until: int, cache=None):
        self.until = until
        secret = _decoded(key)
        if len(secret) != 32:
            raise ValueError("Invalid deployment configuration")
        self.cipher = AESGCM(secret)
        self.cache = cache or RegionalCache()

    def seal(self, purpose: bytes, payload):
        if time() >= self.until:
            raise ValueError()
        nonce = secrets.token_bytes(12)
        wire = json.dumps([self.until, payload], ensure_ascii=False, separators=(",", ":")).encode()
        return _encoded(nonce + self.cipher.encrypt(nonce, wire, purpose))

    def open(self, purpose: bytes, ciphertext: str):
        b = _decoded(ciphertext)
        end, payload = json.loads(self.cipher.decrypt(b[:12], b[12:], purpose))
        if end != self.until or time() >= end:
            raise ValueError()
        return payload

    def issue(self, target: Target):
        # Only the fields already checked by Network.parse, never the original connection URI.
        return self.seal(b"pg-source-v1", astuple(target))

    def restore(self, handle: str) -> Target | None:
        try:
            return Target(*self.open(b"pg-source-v1", handle))
        except Exception:
            return None

    @staticmethod
    def session(handle, session):
        return b"user-turn-v1\0" + handle.encode("ascii") + b"\0" + session.encode("utf8")

    async def read(self, handle, session, local):
        frame, _ = await self.latest(handle, session, local, 0)
        return frame

    async def latest(self, handle, session, local, version):
        purpose = self.session(handle, session)
        key = hashlib.sha256(purpose).hexdigest()
        try:
            async with asyncio.timeout(1.6):
                value = await self.cache.get(key)
                if value is None and local is None:
                    # Ordered messages may land on different workers before propagation.
                    await asyncio.sleep(0.045)
                    value = await self.cache.get(key)
            if value is None:
                return local, version
            topic, operation, pairs, *stamp = self.open(purpose, value)
            # Older deployments signed frames before there was a version field.
            remote = int(stamp[0]) if stamp else 0
            if remote < version:
                return local, version
            frame = Frame(topic, operation, tuple((k, v) for k, v in pairs)) if topic else None
            return frame, remote
        except Exception:
            return local, version

    async def publish(self, handle, session, state):
        state.version = max(state.version + 1, time_ns())
        ok = await self.write(handle, session, state.frame, state.version)
        if delay := getattr(self.cache, "propagation_seconds", 0):
            await asyncio.sleep(delay)
        return ok

    async def write(self, handle, session, frame: Frame | None, version=None):
        purpose = self.session(handle, session)
        key = hashlib.sha256(purpose).hexdigest()
        ttl = int(self.until - time())
        if ttl <= 0:
            return False
        try:
            # A signed empty frame supersedes stale context on a topic or privacy reset.
            value = self.seal(purpose, (*astuple(frame or Frame()), version or time_ns()))
            if len(value) > 32000:
                return False
            # The SDK can return normally after a failed write. Check the exact
            # ciphertext before the next ordered request can reach a cold worker.
            async with asyncio.timeout(2.4):
                for delay in (0.025, 0.085):
                    await self.cache.set(key, value, ttl)
                    await asyncio.sleep(delay)
                    if await self.cache.get(key) == value:
                        return True
            return False
        except Exception:
            return False


def deployed_app():
    """Production entry point. Key material is independent of any model credential."""
    import logging
    from datetime import datetime

    from support.api import create_app

    logging.disable(logging.CRITICAL)
    end = datetime.fromisoformat(os.getenv("SERVICE_UNTIL", "2027-01-04T18:30:00+00:00"))
    if not end.tzinfo:
        raise ValueError("A time zone is required")
    until = int(end.timestamp())
    backend = Continuity(os.environ["SESSION_SEAL_KEY"], until)
    return create_app(until=until, continuity=backend)
