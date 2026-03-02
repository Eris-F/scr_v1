"""Async httpx client for Microsoft Graph API with pagination and retry."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from rich.console import Console

from ..auth.token_manager import TokenManager

console = Console()


class GraphClient:
    """Async HTTP client for Graph API with auto-pagination and retry."""

    def __init__(self, token_manager: TokenManager) -> None:
        self._tm = token_manager
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers={"Authorization": f"Bearer {self._tm.token}"},
                timeout=30,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    def _update_auth_header(self) -> None:
        if self._client and not self._client.is_closed:
            self._client.headers["Authorization"] = f"Bearer {self._tm.token}"

    async def get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response:
        """Single GET request with retry logic."""
        client = await self._ensure_client()

        for attempt in range(3):
            try:
                resp = await client.get(url, params=params)

                if resp.status_code == 200:
                    return resp

                if resp.status_code == 401:
                    console.print("[yellow]401 Unauthorized — token may be expired[/yellow]")
                    raise TokenExpiredError("Token expired, re-auth needed")

                if resp.status_code == 403:
                    console.print(f"[yellow]403 Forbidden for {url} — insufficient scopes, skipping[/yellow]")
                    raise InsufficientScopeError(f"403 for {url}")

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", "5"))
                    console.print(f"[yellow]429 Rate limited, waiting {retry_after}s...[/yellow]")
                    await asyncio.sleep(retry_after)
                    continue

                if resp.status_code >= 500:
                    wait = 2 ** attempt
                    console.print(f"[yellow]{resp.status_code} Server error, retrying in {wait}s...[/yellow]")
                    await asyncio.sleep(wait)
                    continue

                # Other errors
                console.print(f"[red]Unexpected {resp.status_code} for {url}[/red]")
                resp.raise_for_status()

            except (httpx.ConnectError, httpx.ReadTimeout) as e:
                wait = 2 ** attempt
                console.print(f"[yellow]Connection error: {e}, retrying in {wait}s...[/yellow]")
                await asyncio.sleep(wait)

        raise GraphAPIError(f"Failed after 3 attempts: {url}")

    async def get_paginated(self, url: str) -> list[dict[str, Any]]:
        """Follow @odata.nextLink to collect all 'value' items."""
        results: list[dict[str, Any]] = []
        next_url: str | None = url

        while next_url:
            resp = await self.get(next_url)
            data = resp.json()
            results.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")

        return results


class GraphAPIError(Exception):
    pass


class TokenExpiredError(GraphAPIError):
    pass


class InsufficientScopeError(GraphAPIError):
    pass
