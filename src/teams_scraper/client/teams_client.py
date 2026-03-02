"""HTTP client for Teams internal CSA API (channel messages)."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from rich.console import Console

from ..auth.token_manager import TokenManager

console = Console()

CSA_BASE = "https://teams.cloud.microsoft/api/csa/emea/api/v2"
PAGE_SIZE = 50


class TeamsClient:
    """Async HTTP client for the Teams internal CSA API."""

    def __init__(self, token_manager: TokenManager) -> None:
        self._tm = token_manager
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            token = self._tm.csa_token
            if not token:
                raise TeamsAPIError("No CSA token available")
            self._client = httpx.AsyncClient(
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def get_channel_messages(
        self, thread_id: str, channel_id: str
    ) -> list[dict[str, Any]]:
        """Fetch all messages in a channel via CSA v2 API.

        Response structure:
        - replyChains: list of thread objects, each containing a messages[] array
        - continuationToken + hasMore: pagination
        """
        client = await self._ensure_client()
        all_messages: list[dict[str, Any]] = []

        url = f"{CSA_BASE}/teams/{thread_id}/channels/{channel_id}"
        params: dict[str, str] = {
            "filterSystemMessage": "true",
            "pageSize": str(PAGE_SIZE),
        }

        while True:
            resp = await self._request_with_retry(client, url, params)
            if resp is None:
                break

            data = resp.json()

            # Extract messages from replyChains
            for chain in data.get("replyChains", []):
                for msg in chain.get("messages", []):
                    all_messages.append(msg)

            # Pagination
            if data.get("hasMore") and data.get("continuationToken"):
                params = {
                    "filterSystemMessage": "true",
                    "pageSize": str(PAGE_SIZE),
                    "continuationToken": data["continuationToken"],
                }
            else:
                break

        return all_messages

    async def _request_with_retry(
        self, client: httpx.AsyncClient, url: str, params: dict[str, str]
    ) -> httpx.Response | None:
        """GET with retry on 429/5xx."""
        for attempt in range(3):
            try:
                resp = await client.get(url, params=params)

                if resp.status_code == 200:
                    return resp

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", "5"))
                    console.print(f"[yellow]CSA 429, waiting {retry_after}s...[/yellow]")
                    await asyncio.sleep(retry_after)
                    continue

                if resp.status_code >= 500:
                    await asyncio.sleep(2 ** attempt)
                    continue

                console.print(f"[red]CSA {resp.status_code} for {url[:80]}[/red]")
                return None

            except (httpx.ConnectError, httpx.ReadTimeout) as e:
                console.print(f"[yellow]CSA connection error: {e}[/yellow]")
                await asyncio.sleep(2 ** attempt)

        console.print(f"[red]CSA failed after 3 attempts[/red]")
        return None


class TeamsAPIError(Exception):
    pass
