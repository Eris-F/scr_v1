"""JSON export for scraped data."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel
from rich.console import Console

console = Console()


def _sanitize(name: str) -> str:
    """Make a string safe for filenames."""
    return "".join(c if c.isalnum() or c in "-_ " else "_" for c in name).strip().replace(" ", "_")


def export_messages(
    team_name: str,
    channel_name: str,
    messages: list[BaseModel],
    output_dir: str = "./data",
) -> Path:
    """Export messages to a JSON file."""
    out = Path(output_dir) / "messages"
    out.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{_sanitize(team_name)}_{_sanitize(channel_name)}_{ts}.json"
    filepath = out / filename

    data = [m.model_dump(mode="json") for m in messages]
    filepath.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    console.print(f"  [dim]Exported {len(data)} messages to {filepath}[/dim]")
    return filepath


def export_assignments(
    assignments: list[BaseModel],
    output_dir: str = "./data",
) -> Path:
    """Export assignments to a JSON file."""
    out = Path(output_dir) / "assignments"
    out.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = out / f"assignments_{ts}.json"

    data = [a.model_dump(mode="json") for a in assignments]
    filepath.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    console.print(f"[dim]Exported {len(data)} assignments to {filepath}[/dim]")
    return filepath


def export_teams_list(
    teams: list[BaseModel],
    output_dir: str = "./data",
) -> Path:
    """Export teams list to JSON."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    filepath = out / "teams.json"
    data = [t.model_dump(mode="json") for t in teams]
    filepath.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    return filepath
