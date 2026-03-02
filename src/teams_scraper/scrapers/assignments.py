"""Scrape education assignments (may fail with 403 if scopes are lacking)."""

from __future__ import annotations

from rich.console import Console

from ..client import endpoints
from ..client.graph_client import GraphClient, InsufficientScopeError, GraphAPIError
from ..models.schemas import Assignment

console = Console()


async def list_education_classes(client: GraphClient) -> list[dict]:
    """Fetch education classes. Returns raw dicts (class_id + displayName)."""
    try:
        return await client.get_paginated(endpoints.education_classes())
    except InsufficientScopeError:
        console.print("[yellow]Education API not accessible (403). Skipping assignments.[/yellow]")
        return []
    except GraphAPIError as e:
        console.print(f"[yellow]Education classes unavailable: {e}[/yellow]")
        return []


async def scrape_assignments(client: GraphClient) -> list[Assignment]:
    """Fetch all assignments across all education classes."""
    classes = await list_education_classes(client)
    if not classes:
        return []

    assignments: list[Assignment] = []

    for cls in classes:
        class_id = cls.get("id", "")
        class_name = cls.get("displayName", class_id)
        console.print(f"[dim]  Class: {class_name}[/dim]")

        try:
            data = await client.get_paginated(endpoints.education_assignments(class_id))
            for a in data:
                assignments.append(Assignment.from_graph(a, class_id=class_id))
        except InsufficientScopeError:
            console.print(f"[yellow]  Assignments not accessible for {class_name}[/yellow]")
        except GraphAPIError as e:
            console.print(f"[red]  Error fetching assignments for {class_name}: {e}[/red]")

    return assignments
