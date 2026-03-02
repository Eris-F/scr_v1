"""Typer CLI entry point for teams-scraper."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
import yaml
from rich.console import Console
from rich.table import Table

from .auth.login import login
from .auth.token_manager import TokenManager
from .client.graph_client import GraphClient
from .client.teams_client import TeamsClient
from .scrapers import channels, attachments, assignments, files
from .storage import exporter

app = typer.Typer(name="teams-scraper", help="Microsoft Teams scraper via Graph API")
console = Console()


def _load_config() -> dict:
    config_path = Path("config.yaml")
    if config_path.exists():
        return yaml.safe_load(config_path.read_text()) or {}
    return {}


def _get_token_manager(config: dict) -> TokenManager:
    auth_dir = config.get("auth_dir", "./auth")
    return login(auth_dir=auth_dir)


def _make_clients(tm: TokenManager) -> tuple[GraphClient, TeamsClient | None]:
    """Create Graph client and optionally Teams CSA client."""
    graph = GraphClient(tm)
    teams = TeamsClient(tm) if tm.csa_token else None
    if not teams:
        console.print("[yellow]No CSA token — channel messages will use Graph/Groups API fallback[/yellow]")
    return graph, teams


@app.command("login")
def login_cmd(
    auth_dir: str = typer.Option("./auth", help="Directory to store session data"),
) -> None:
    """Run the authentication flow and save session."""
    tm = login(auth_dir=auth_dir)
    scopes = tm.get_scopes()
    console.print(f"\n[green]Login successful![/green]")
    console.print(f"[bold]Graph scopes:[/bold] {', '.join(scopes) if scopes else '(none visible)'}")
    console.print(f"[bold]Graph token:[/bold] {tm.time_remaining('graph')}s remaining")
    console.print(f"[bold]CSA token:[/bold] {'%ds remaining' % tm.time_remaining('csa') if tm.csa_token else 'not captured'}")


@app.command()
def teams() -> None:
    """List all joined teams."""
    config = _load_config()
    tm = _get_token_manager(config)
    client = GraphClient(tm)

    async def _run() -> None:
        try:
            team_list = await channels.list_joined_teams(client)
            table = Table(title="Joined Teams")
            table.add_column("Name", style="cyan")
            table.add_column("ID", style="dim")
            table.add_column("Description")

            for t in team_list:
                table.add_row(t.display_name, t.id, t.description or "")

            console.print(table)
            console.print(f"\n[bold]{len(team_list)} teams found[/bold]")
        finally:
            await client.close()

    asyncio.run(_run())


@app.command("files")
def files_cmd(
    team: str = typer.Option(..., help="Team ID"),
    ext: Optional[str] = typer.Option(None, help="Filter by extensions, comma-separated (e.g. '.pdf,.docx')"),
    download: bool = typer.Option(False, help="Download files (default: just list)"),
    include_media: bool = typer.Option(False, help="Include video files (.mp4, .mov, etc.)"),
    output: str = typer.Option("./data/files", help="Download directory"),
) -> None:
    """List or download files from a team's SharePoint drive."""
    config = _load_config()
    tm = _get_token_manager(config)
    graph = GraphClient(tm)

    extensions = None
    if ext:
        extensions = {e.strip() if e.strip().startswith(".") else f".{e.strip()}" for e in ext.split(",")}

    async def _run() -> None:
        try:
            console.print(f"[bold]Scanning drive for team {team}...[/bold]")
            file_list = await files.list_drive_recursive(
                graph, team, extensions=extensions, skip_media=not include_media
            )

            if not file_list:
                console.print("[yellow]No files found.[/yellow]")
                return

            # Print file tree
            table = Table(title=f"Files ({len(file_list)} total)")
            table.add_column("Path", style="cyan")
            table.add_column("Size", justify="right")
            total_size = 0
            for f in file_list:
                size = f["size"]
                total_size += size
                if size > 1024 * 1024:
                    size_str = f"{size / (1024 * 1024):.1f} MB"
                elif size > 1024:
                    size_str = f"{size / 1024:.1f} KB"
                else:
                    size_str = f"{size} B"
                table.add_row(f["path"], size_str)

            console.print(table)
            console.print(f"[bold]Total: {total_size / (1024 * 1024):.1f} MB[/bold]")

            if download:
                console.print(f"\n[bold]Downloading to {output}...[/bold]")
                stats = await files.download_drive_files(graph, team, file_list, output_dir=output)
                console.print(
                    f"\n[bold]Downloaded: {stats['downloaded']}, "
                    f"Skipped: {stats['skipped']}, Errors: {stats['errors']}[/bold]"
                )
        finally:
            await graph.close()

    asyncio.run(_run())


@app.command()
def scrape(
    team: str = typer.Option(..., help="Team ID (from 'teams' command)"),
    output: str = typer.Option("./data", help="Output directory"),
) -> None:
    """Scrape messages + files + assignments for a specific team."""
    config = _load_config()
    tm = _get_token_manager(config)
    graph, teams_cl = _make_clients(tm)
    download_att = config.get("download_attachments", True)
    include_assign = config.get("include_assignments", True)
    download_files = config.get("download_files", True)

    async def _run() -> None:
        try:
            # --- Messages ---
            results = await channels.scrape_all(graph, teams_client=teams_cl, team_ids=[team])

            total_msgs = 0
            total_att = {"downloaded": 0, "skipped": 0, "errors": 0}
            total_errors = 0

            for r in results:
                team_obj = r["team"]
                total_errors += r["errors"]

                for ch in r["channels"]:
                    ch_msgs = [m for m in r["messages"] if m.channel_id == ch.id]
                    if ch_msgs:
                        exporter.export_messages(team_obj.display_name, ch.display_name, ch_msgs, output)
                    total_msgs += len(ch_msgs)

                if download_att and r["messages"]:
                    att_dir = str(Path(output) / "attachments")
                    stats = await attachments.download_attachments(
                        r["messages"], output_dir=att_dir, token=tm.token or ""
                    )
                    for k in total_att:
                        total_att[k] += stats[k]

            # --- Assignments (hybrid: education API + drive files) ---
            if include_assign:
                console.print("\n[bold]Fetching assignments...[/bold]")

                # Try education API first
                assign_list = await assignments.scrape_assignments(graph)
                if assign_list:
                    exporter.export_assignments(assign_list, output)
                    console.print(f"[green]{len(assign_list)} assignments exported via Education API[/green]")
                else:
                    console.print("[dim]Education API unavailable, assignments will come from drive files[/dim]")

            # --- Drive files ---
            if download_files:
                console.print("\n[bold]Scanning team drive...[/bold]")
                file_list = await files.list_drive_recursive(graph, team)
                if file_list:
                    console.print(f"[dim]Found {len(file_list)} files in drive[/dim]")
                    files_dir = str(Path(output) / "files")
                    file_stats = await files.download_drive_files(
                        graph, team, file_list, output_dir=files_dir
                    )
                    console.print(
                        f"[dim]Files: {file_stats['downloaded']} downloaded, "
                        f"{file_stats['skipped']} skipped, {file_stats['errors']} errors[/dim]"
                    )

            _print_summary(len(results), sum(len(r["channels"]) for r in results),
                          total_msgs, total_att, total_errors)
        finally:
            await graph.close()
            if teams_cl:
                await teams_cl.close()

    asyncio.run(_run())


@app.command()
def scrape_all(
    output: str = typer.Option("./data", help="Output directory"),
) -> None:
    """Scrape all joined teams."""
    config = _load_config()
    tm = _get_token_manager(config)
    graph, teams_cl = _make_clients(tm)
    team_filter = config.get("teams_filter", []) or []
    download_att = config.get("download_attachments", True)
    include_assign = config.get("include_assignments", True)
    download_files_cfg = config.get("download_files", True)

    async def _run() -> None:
        try:
            results = await channels.scrape_all(
                graph, teams_client=teams_cl,
                team_ids=team_filter if team_filter else None,
            )

            total_msgs = 0
            total_att = {"downloaded": 0, "skipped": 0, "errors": 0}
            total_errors = 0

            for r in results:
                team_obj = r["team"]
                total_errors += r["errors"]

                for ch in r["channels"]:
                    ch_msgs = [m for m in r["messages"] if m.channel_id == ch.id]
                    if ch_msgs:
                        exporter.export_messages(team_obj.display_name, ch.display_name, ch_msgs, output)
                    total_msgs += len(ch_msgs)

                if download_att and r["messages"]:
                    att_dir = str(Path(output) / "attachments")
                    stats = await attachments.download_attachments(
                        r["messages"], output_dir=att_dir, token=tm.token or ""
                    )
                    for k in total_att:
                        total_att[k] += stats[k]

                # Drive files per team
                if download_files_cfg:
                    console.print(f"\n[dim]Scanning drive for {team_obj.display_name}...[/dim]")
                    file_list = await files.list_drive_recursive(graph, team_obj.id)
                    if file_list:
                        files_dir = str(Path(output) / "files" / team_obj.display_name)
                        await files.download_drive_files(graph, team_obj.id, file_list, output_dir=files_dir)

            if include_assign:
                console.print("\n[bold]Fetching assignments...[/bold]")
                assign_list = await assignments.scrape_assignments(graph)
                if assign_list:
                    exporter.export_assignments(assign_list, output)
                    console.print(f"[green]{len(assign_list)} assignments exported[/green]")

            _print_summary(len(results), sum(len(r["channels"]) for r in results),
                          total_msgs, total_att, total_errors)
        finally:
            await graph.close()
            if teams_cl:
                await teams_cl.close()

    asyncio.run(_run())


def _print_summary(
    teams_count: int,
    channels_count: int,
    messages_count: int,
    att_stats: dict[str, int],
    errors: int,
) -> None:
    console.print("\n[bold]--- Summary ---[/bold]")
    console.print(f"Teams scraped: {teams_count}")
    console.print(f"Channels: {channels_count}")
    console.print(f"Messages: {messages_count}")
    console.print(
        f"Attachments: {att_stats['downloaded']} downloaded, "
        f"{att_stats['skipped']} skipped, {att_stats['errors']} errors"
    )
    if errors:
        console.print(f"[red]Errors: {errors}[/red]")
    else:
        console.print("[green]No errors[/green]")
