"""Shared HTTP transport: timeouts, retries with exponential backoff,
rate-limit handling, TTL caching and structured logging."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("mungpt.http")


class FetchError(RuntimeError):
    """Raised when an upstream provider cannot be reached after retries."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class TTLCache:
    """Small in-process cache with per-entry expiry (documented in docs/api_documentation.md)."""

    def __init__(self, ttl_seconds: int) -> None:
        self.ttl = ttl_seconds
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        hit = self._store.get(key)
        if not hit:
            return None
        expires_at, value = hit
        if expires_at < time.time():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.time() + self.ttl, value)

    def clear(self) -> None:
        self._store.clear()

    def stats(self) -> dict[str, Any]:
        now = time.time()
        live = {k: v for k, v in self._store.items() if v[0] > now}
        self._store = live
        return {"entries": len(live), "ttl_seconds": self.ttl}


cache = TTLCache(settings.cache_ttl_s)


class HttpClient:
    """Async HTTP wrapper used by every provider integration."""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()

    async def client(self) -> httpx.AsyncClient:
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    self._client = httpx.AsyncClient(
                        timeout=httpx.Timeout(settings.http_timeout_s),
                        headers={"User-Agent": "MunGPT/1.0 (academic research prototype)"},
                        follow_redirects=True,
                    )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        cache_key: str | None = None,
        accept: str = "application/json",
    ) -> httpx.Response:
        if cache_key:
            cached = cache.get(cache_key)
            if cached is not None:
                logger.debug("cache hit %s", cache_key)
                return cached

        client = await self.client()
        last_error: Exception | None = None
        for attempt in range(settings.http_retries + 1):
            try:
                response = await client.get(url, params=params, headers={"Accept": accept})
                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", 2))
                    logger.warning("rate limited by %s, sleeping %.1fs", url, retry_after)
                    if attempt < settings.http_retries:
                        await asyncio.sleep(min(retry_after, 10))
                        continue
                    raise FetchError("Provider rate limit reached", 429)
                if response.status_code >= 500:
                    raise FetchError(f"Provider error {response.status_code}", response.status_code)
                if response.status_code >= 400:
                    # 404 from openFDA means "no matching records", handled by callers.
                    raise FetchError(f"Provider rejected request ({response.status_code})", response.status_code)
                if cache_key:
                    cache.set(cache_key, response)
                return response
            except (httpx.TimeoutException, httpx.TransportError, FetchError) as exc:
                last_error = exc
                if isinstance(exc, FetchError) and exc.status_code not in (None, 429) and exc.status_code < 500:
                    break
                if attempt < settings.http_retries:
                    delay = min(0.4 * (2**attempt), 4)
                    await asyncio.sleep(delay)
                    continue
                break
        message = str(last_error) if last_error else "unknown transport error"
        logger.warning("GET failed %s: %s", url, message)
        raise FetchError(message, getattr(last_error, "status_code", None))


http = HttpClient()


def timed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
