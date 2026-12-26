"""Ingress limits cover body reception, admission, resolution and serialization."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import time

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from support.contracts import REFER, Chat, Connect, Connected, Reply
from support.language import blocked
from support.network import InvalidSource, Network
from support.sources import Busy, Registry

_ERROR = {"error": "Request unavailable"}


def unique(pairs):
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError
    return result


class Ingress:
    def __init__(self, app: ASGIApp, chat_budget: float, connect_budget: float):
        self.app = app
        self.budgets = {"/chat": chat_budget, "/connect": connect_budget}
        self.active = {"/chat": 0, "/connect": 0}

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        sent = False

        async def guarded_send(message):
            nonlocal sent
            if message["type"] == "http.response.start":
                message["headers"] = [
                    *message.get("headers", []),
                    (b"cache-control", b"private, no-store"),
                    (b"x-content-type-options", b"nosniff"),
                ]
            sent = True
            await send(message)

        if scope["method"] != "POST" or path not in self.budgets:
            return await JSONResponse(_ERROR, status_code=404)(scope, receive, guarded_send)
        fallback = JSONResponse(REFER.model_dump()) if path == "/chat" else JSONResponse(_ERROR, 503)
        if self.active[path] >= (96 if path == "/chat" else 12):
            return await fallback(scope, receive, guarded_send)
        self.active[path] += 1
        try:
            async with asyncio.timeout(self.budgets[path]):
                mime = dict(scope["headers"]).get(b"content-type", b"").lower().split(b";")[0].strip()
                if mime != b"application/json":
                    return await JSONResponse(_ERROR, 415)(scope, receive, guarded_send)
                data = bytearray()
                while True:
                    event = await receive()
                    if event["type"] == "http.disconnect":
                        return
                    data.extend(event.get("body", b""))
                    if len(data) > 32768:
                        return await JSONResponse(_ERROR, 413)(scope, receive, guarded_send)
                    if not event.get("more_body"):
                        break
                try:
                    json.loads(data.decode("utf8"), object_pairs_hook=unique)
                except (ValueError, RecursionError):
                    return await JSONResponse(_ERROR, 400)(scope, receive, guarded_send)

                async def replay():
                    return {"type": "http.request", "body": bytes(data), "more_body": False}

                await self.app(scope, replay, guarded_send)
        except Exception:
            # No exception text or validation inputs are allowed onto the wire or into logs.
            if not sent:
                await fallback(scope, receive, guarded_send)
        finally:
            self.active[path] -= 1


def create_app(
    network: Network | None = None,
    *,
    chat_budget: float = 24,
    connect_budget: float = 52,
    until: float | None = None,
    interpreter=None,
    continuity=None,
) -> FastAPI:
    from support.service import respond

    registry = Registry(network or Network(), continuity=continuity)

    async def retire():
        while True:
            await asyncio.sleep(15)
            if until and time() >= until:
                await registry.close()
                return
            await registry.pool.expire()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        reaper = asyncio.create_task(retire())
        try:
            yield
        finally:
            reaper.cancel()
            await asyncio.gather(reaper, return_exceptions=True)
            await registry.close()
            if interpreter is not None:
                await interpreter.close()

    app = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False, lifespan=lifespan
    )
    app.add_middleware(Ingress, chat_budget=chat_budget, connect_budget=connect_budget)
    app.state.registry = registry

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse(_ERROR, 400)

    @app.post("/connect", response_model=Connected)
    async def connect(body: Connect):
        if until and time() >= until:
            return JSONResponse(_ERROR, 503)
        try:
            return Connected(source_id=await registry.connect(body.db_url))
        except InvalidSource:
            return JSONResponse(_ERROR, 400)
        except Busy:
            return JSONResponse(_ERROR, 503)
        except Exception:
            return JSONResponse(_ERROR, 502)

    @app.post("/chat", response_model=Reply)
    async def chat(body: Chat):
        if until and time() >= until:
            return REFER
        source = await registry.lookup(body.source_id)
        if source is None:
            return REFER
        session = source.session(body.session_id)
        async with session.lock:
            if continuity:
                session.frame, session.version = await continuity.latest(
                    body.source_id, body.session_id, session.frame, session.version
                )
            previous = session.frame
            result = await respond(registry, source, session, body.message, interpreter)
            if continuity and (session.frame != previous or blocked(body.message)):
                await continuity.publish(body.source_id, body.session_id, session)
            return result

    return app
