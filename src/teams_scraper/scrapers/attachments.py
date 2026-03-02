"""Download attachments from messages."""

from __future__ import annotations

from pathlib import Path

import httpx
from rich.console import Console

from ..models.schemas import Message

console = Console()


async def download_attachments(
    messages: list[Message],
    output_dir: str = "./data/attachments",
    token: str = "",
) -> dict[str, int]:
    """Download all attachments from a list of messages.

    Returns summary: {"downloaded": N, "skipped": N, "errors": N}
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    stats = {"downloaded": 0, "skipped": 0, "errors": 0}

    async with httpx.AsyncClient(timeout=60) as client:
        for msg in messages:
            for att in msg.attachments:
                if not att.content_url:
                    continue

                filename = att.name or att.id or "unknown"
                filepath = out_path / filename

                if filepath.exists():
                    stats["skipped"] += 1
                    continue

                try:
                    # Try downloading with the bearer token (for driveItem URLs)
                    headers = {}
                    if token:
                        headers["Authorization"] = f"Bearer {token}"

                    resp = await client.get(att.content_url, headers=headers, follow_redirects=True)

                    if resp.status_code == 200:
                        filepath.write_bytes(resp.content)
                        stats["downloaded"] += 1
                        console.print(f"  [green]Downloaded: {filename}[/green]")
                    else:
                        stats["errors"] += 1
                        console.print(
                            f"  [red]Failed to download {filename}: {resp.status_code}[/red]"
                        )

                except Exception as e:
                    stats["errors"] += 1
                    console.print(f"  [red]Error downloading {filename}: {e}[/red]")

    return stats
