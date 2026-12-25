"""Run a single non-reloading worker without request or exception logging."""

import asyncio
import logging
import os
import sys
from datetime import datetime

import uvicorn

from support.api import create_app
from support.network import Network


def serve(network: Network | None = None, *, host="127.0.0.1", port=8000, interpreter=None, until=None):
    logging.disable(logging.CRITICAL)
    config = uvicorn.Config(
        create_app(network, until=until, interpreter=interpreter),
        host=host,
        port=port,
        workers=1,
        access_log=False,
        log_config=None,
        server_header=False,
        forwarded_allow_ips="",
        proxy_headers=False,
        ws="none",
        timeout_keep_alive=5,
        limit_concurrency=160,
        timeout_graceful_shutdown=25,
    )

    def factory():
        if sys.platform == "win32":
            return asyncio.SelectorEventLoop()
        return asyncio.new_event_loop()

    asyncio.run(uvicorn.Server(config).serve(), loop_factory=factory)


if __name__ == "__main__":
    expiry = os.getenv("SERVICE_UNTIL")
    serve(
        host=os.getenv("BIND", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        until=datetime.fromisoformat(expiry).timestamp() if expiry else None,
    )
