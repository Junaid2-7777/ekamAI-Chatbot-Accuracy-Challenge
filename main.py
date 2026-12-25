"""Vercel ASGI entry. For local use, run python -m support."""

from support.continuity import deployed_app

app = deployed_app()
