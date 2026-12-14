"""Serialised HTTP access to the BSB-LAN gateway.

The ESP32 answers one request at a time: concurrent reads end in timeouts.
Every request to a given gateway therefore goes through the same lock, and
read-only requests are retried once. Writes are never retried.
"""
from __future__ import annotations

import asyncio

RETRY_DELAY = 2.0
_LOCKS: dict[str, asyncio.Lock] = {}


def bsb_lock(base_url: str) -> asyncio.Lock:
    """Return the request lock shared by everything talking to this gateway."""
    return _LOCKS.setdefault(base_url.rstrip("/"), asyncio.Lock())


def _retryable() -> tuple[type[BaseException], ...]:
    errors: tuple[type[BaseException], ...] = (TimeoutError, OSError)
    try:
        import aiohttp
    except ImportError:
        return errors
    return (*errors, aiohttp.ClientConnectionError)


async def async_get_json(session, base_url: str, query: str,
                         timeout: float = 8, attempts: int = 2) -> object:
    """GET a read-only BSB-LAN JSON endpoint such as JQ=700."""
    base = base_url.rstrip("/")
    for attempt in range(1, attempts + 1):
        try:
            async with bsb_lock(base):
                async with asyncio.timeout(timeout):
                    async with session.get(f"{base}/{query}") as response:
                        response.raise_for_status()
                        return await response.json(content_type=None)
        except _retryable():
            if attempt == attempts:
                raise
            await asyncio.sleep(RETRY_DELAY)
