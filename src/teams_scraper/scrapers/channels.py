"""Scrape teams, channels, and messages."""

from __future__ import annotations

from rich.console import Console

from ..client import endpoints
from ..client.graph_client import GraphClient, GraphAPIError, InsufficientScopeError
from ..client.teams_client import TeamsClient, TeamsAPIError
from ..models.schemas import Team, Channel, Message

console = Console()


async def list_joined_teams(client: GraphClient) -> list[Team]:
    """Fetch all teams the user is a member of."""
    data = await client.get_paginated(endpoints.joined_teams())
    return [Team.model_validate(t) for t in data]


async def list_channels(client: GraphClient, team_id: str) -> list[Channel]:
    """Fetch all channels for a team."""
    data = await client.get_paginated(endpoints.team_channels(team_id))
    channels = []
    for c in data:
        ch = Channel.model_validate(c)
        ch.team_id = team_id
        channels.append(ch)
    return channels


async def fetch_channel_messages(
    client: GraphClient,
    teams_client: TeamsClient | None,
    team_id: str,
    channel: Channel,
) -> list[Message]:
    """Fetch messages: try CSA internal API first, fall back to Graph, then Groups API."""

    # Attempt 1: Teams CSA internal API (best coverage)
    if teams_client:
        try:
            data = await teams_client.get_channel_messages(channel.id, channel.id)
            if data:
                return [Message.from_csa(m, channel_id=channel.id) for m in data]
        except TeamsAPIError as e:
            console.print(f"    [dim]CSA API unavailable: {e}, trying Graph...[/dim]")

    # Attempt 2: Graph channel messages API
    try:
        url = endpoints.channel_messages(team_id, channel.id)
        data = await client.get_paginated(url)
        return [Message.from_graph(m, channel_id=channel.id) for m in data]
    except InsufficientScopeError:
        console.print(f"    [dim]Graph messages API 403, trying Groups threads...[/dim]")

    # Attempt 3: Groups threads API (limited — only email-style posts)
    return await _fetch_via_groups_api(client, team_id, channel.id)


async def _fetch_via_groups_api(
    client: GraphClient, team_id: str, channel_id: str
) -> list[Message]:
    """Fetch messages via Groups conversations/threads API (uses Group.Read.All)."""
    messages: list[Message] = []

    try:
        threads = await client.get_paginated(endpoints.group_threads(team_id))
    except GraphAPIError:
        return messages

    for thread in threads:
        thread_id = thread.get("id", "")
        if not thread_id:
            continue
        try:
            posts = await client.get_paginated(
                endpoints.group_thread_posts(team_id, thread_id)
            )
            for post in posts:
                messages.append(Message.from_graph(post, channel_id=channel_id))
        except GraphAPIError:
            pass

    return messages


async def scrape_team(
    client: GraphClient, teams_client: TeamsClient | None, team: Team
) -> dict:
    """Scrape all channels and messages for a single team."""
    result = {"team": team, "channels": [], "messages": [], "errors": 0}

    try:
        channel_list = await list_channels(client, team.id)
    except GraphAPIError as e:
        console.print(f"[red]Error listing channels for {team.display_name}: {e}[/red]")
        result["errors"] += 1
        return result

    result["channels"] = channel_list

    for ch in channel_list:
        try:
            msgs = await fetch_channel_messages(client, teams_client, team.id, ch)
            result["messages"].extend(msgs)
            console.print(
                f"  [dim]{ch.display_name}: {len(msgs)} messages[/dim]"
            )
        except (GraphAPIError, TeamsAPIError) as e:
            console.print(f"[red]  Error in {ch.display_name}: {e}[/red]")
            result["errors"] += 1

    return result


async def scrape_all(
    client: GraphClient,
    teams_client: TeamsClient | None = None,
    team_ids: list[str] | None = None,
) -> list[dict]:
    """Scrape all joined teams (optionally filtered by team ID)."""
    teams = await list_joined_teams(client)

    if team_ids:
        teams = [t for t in teams if t.id in team_ids]

    console.print(f"[bold]Scraping {len(teams)} team(s)...[/bold]")
    results = []

    for team in teams:
        console.print(f"\n[bold cyan]{team.display_name}[/bold cyan]")
        result = await scrape_team(client, teams_client, team)
        results.append(result)

    return results
