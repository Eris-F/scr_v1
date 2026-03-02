"""Recursive SharePoint drive scraper for team files (all drives)."""

from __future__ import annotations

from pathlib import Path

import httpx
from rich.console import Console

from ..client import endpoints
from ..client.graph_client import GraphClient, GraphAPIError

console = Console()

SKIP_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm", ".m4v"}


async def list_team_drives(client: GraphClient, team_id: str) -> list[dict]:
    """List all drives (document libraries) for a team."""
    try:
        data = await client.get_paginated(endpoints.team_drives(team_id))
        drives = []
        for d in data:
            drives.append({
                "id": d["id"],
                "name": d.get("name", ""),
                "web_url": d.get("webUrl", ""),
            })
        return drives
    except GraphAPIError as e:
        console.print(f"[red]Error listing drives: {e}[/red]")
        return []


async def _list_folder_recursive(
    client: GraphClient,
    drive_id: str,
    folder_id: str | None = None,
    path_prefix: str = "",
    extensions: set[str] | None = None,
    skip_media: bool = True,
) -> list[dict]:
    """Recursively list files in a single drive/folder."""
    if folder_id:
        url = endpoints.drive_item_children_by_drive(drive_id, folder_id)
    else:
        url = endpoints.drive_root_children(drive_id)

    try:
        items = await client.get_paginated(url)
    except GraphAPIError as e:
        console.print(f"[red]  Error listing {path_prefix or '/'}: {e}[/red]")
        return []

    files: list[dict] = []

    for item in items:
        name = item.get("name", "")
        item_path = f"{path_prefix}/{name}" if path_prefix else name

        if "folder" in item:
            child_count = item.get("folder", {}).get("childCount", 0)
            console.print(f"    [dim]{item_path}/ ({child_count} items)[/dim]")
            sub_files = await _list_folder_recursive(
                client, drive_id, item["id"], item_path, extensions, skip_media
            )
            files.extend(sub_files)
        elif "file" in item:
            ext = Path(name).suffix.lower()

            if skip_media and ext in SKIP_EXTENSIONS:
                continue

            if extensions and ext not in extensions:
                continue

            files.append({
                "id": item["id"],
                "drive_id": drive_id,
                "name": name,
                "path": item_path,
                "size": item.get("size", 0),
                "download_url": item.get("@microsoft.graph.downloadUrl", ""),
                "web_url": item.get("webUrl", ""),
            })

    return files


async def list_drive_recursive(
    client: GraphClient,
    team_id: str,
    extensions: set[str] | None = None,
    skip_media: bool = True,
) -> list[dict]:
    """List all files across ALL drives for a team."""
    drives = await list_team_drives(client, team_id)
    all_files: list[dict] = []

    for drive in drives:
        console.print(f"  [bold]{drive['name']}[/bold]")
        drive_files = await _list_folder_recursive(
            client, drive["id"],
            path_prefix=drive["name"],
            extensions=extensions,
            skip_media=skip_media,
        )
        all_files.extend(drive_files)

    return all_files


async def download_drive_files(
    client: GraphClient,
    team_id: str,
    files: list[dict],
    output_dir: str = "./data/files",
) -> dict[str, int]:
    """Download files to local disk. Preserves drive/folder structure."""
    out = Path(output_dir)
    stats = {"downloaded": 0, "skipped": 0, "errors": 0}

    async with httpx.AsyncClient(timeout=120) as http:
        for i, f in enumerate(files, 1):
            filepath = out / f["path"]
            filepath.parent.mkdir(parents=True, exist_ok=True)

            if filepath.exists():
                stats["skipped"] += 1
                continue

            download_url = f.get("download_url", "")
            if not download_url:
                download_url = endpoints.drive_item_content_by_drive(f["drive_id"], f["id"])

            try:
                headers = {}
                if "graph.microsoft.com" in download_url:
                    headers["Authorization"] = f"Bearer {client._tm.token}"

                resp = await http.get(download_url, headers=headers, follow_redirects=True)

                if resp.status_code == 200:
                    filepath.write_bytes(resp.content)
                    size_mb = len(resp.content) / (1024 * 1024)
                    console.print(f"  [{i}/{len(files)}] [green]{f['path']}[/green] ({size_mb:.1f} MB)")
                    stats["downloaded"] += 1
                else:
                    console.print(f"  [{i}/{len(files)}] [red]{f['path']}: HTTP {resp.status_code}[/red]")
                    stats["errors"] += 1

            except Exception as e:
                console.print(f"  [{i}/{len(files)}] [red]{f['path']}: {e}[/red]")
                stats["errors"] += 1

    return stats
