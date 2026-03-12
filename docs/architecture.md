# Teams Scraper - Architecture & Session Notes

## Architecture Overview

**Two-phase approach:**
1. **Auth phase** — Playwright opens teams.microsoft.com, user logs in manually (including MFA). Playwright intercepts network requests to capture **two** bearer tokens: a **Graph API** token (from `graph.microsoft.com` requests) and a **Teams CSA** token (from `teams.cloud.microsoft/api/csa` requests). Session cookies saved to `auth/session.json`.
2. **Scrape phase** — Pure HTTP with `httpx.AsyncClient`. Graph client uses the Graph token for metadata (teams, channels, drives, assignments). Teams CSA client uses the CSA token for channel messages (better coverage than Graph). No Playwright needed for scraping.

**4-tier auth strategy** (in order of preference):
1. Load cached tokens from disk (instant if still valid)
2. Silent CSA refresh via saved OAuth2 cookies (no browser)
3. Headless browser session reuse (quick refresh)
4. Interactive headed browser login (manual MFA)

## Key Files

| File | Purpose |
|------|---------|
| `src/teams_scraper/__main__.py` | Entry point (`python -m teams_scraper`) |
| `src/teams_scraper/cli.py` | Typer CLI: `login`, `teams`, `scrape --team ID`, `scrape-all`, `files --team ID` |
| `src/teams_scraper/auth/login.py` | Playwright login flow, session caching, dual token interception (Graph + CSA) |
| `src/teams_scraper/auth/token_manager.py` | JWT decode (no verify), expiry check with 5-min buffer, silent CSA refresh |
| `src/teams_scraper/client/graph_client.py` | Async httpx client for Graph API, `@odata.nextLink` pagination, retry (429/5xx), 401→re-auth, 403→skip |
| `src/teams_scraper/client/teams_client.py` | Async httpx client for Teams CSA internal API, pagination via `continuationToken` + `hasMore` |
| `src/teams_scraper/client/endpoints.py` | URL builders for Graph API paths (teams, channels, education, drives) |
| `src/teams_scraper/models/schemas.py` | Pydantic v2 models: Team, Channel, Message, Attachment, Assignment (all `extra="ignore"`) |
| `src/teams_scraper/scrapers/channels.py` | Teams → channels → messages (3-tier: CSA → Graph → Groups API) |
| `src/teams_scraper/scrapers/attachments.py` | Download attachments from message content URLs |
| `src/teams_scraper/scrapers/assignments.py` | Education API assignment scraping (graceful 403 handling) |
| `src/teams_scraper/scrapers/files.py` | Recursive SharePoint drive file listing + download (preserves folder structure, skips media) |
| `src/teams_scraper/storage/exporter.py` | JSON export to `data/{type}/{team}_{channel}_{timestamp}.json` |

## Config

`config.yaml` at project root:
```yaml
output_dir: "./data"
auth_dir: "./auth"
teams_filter: []             # empty = all, or list of team IDs
download_attachments: true
download_files: true
include_assignments: true    # tries Education API first, falls back to drive files
```

## Dependencies

Managed with `uv`. Key packages:
- `playwright` — browser automation for auth
- `httpx` — async HTTP client for Graph API + CSA API
- `pydantic>=2.0` — data validation
- `pyjwt` — JWT decode (exp check)
- `typer` — CLI framework
- `pyyaml` — config parsing
- `rich` — pretty console output

## API Endpoints Used

### Microsoft Graph API v1.0
- `GET /v1.0/me` — token validation
- `GET /v1.0/me/joinedTeams` — list teams
- `GET /v1.0/teams/{id}/channels` — list channels
- `GET /v1.0/teams/{id}/channels/{id}/messages` — channel messages (paginated, often 403)
- `GET /v1.0/groups/{id}/threads` — group threads (fallback for messages)
- `GET /v1.0/groups/{id}/threads/{id}/posts` — thread posts
- `GET /v1.0/groups/{id}/drives` — list team document libraries
- `GET /v1.0/drives/{id}/root/children` — drive root contents
- `GET /v1.0/drives/{id}/items/{id}/children` — folder contents (recursive)
- `GET /v1.0/education/me/classes` — education classes
- `GET /v1.0/education/classes/{id}/assignments` — assignments
- `GET /v1.0/education/classes/{id}/assignments/{id}/submissions` — submissions (endpoint defined, not yet used)

### Teams CSA Internal API
- `GET teams.cloud.microsoft/api/csa/emea/api/v2/teams/{thread_id}/channels/{channel_id}?pageSize=50` — channel messages with pagination

## Error Handling Strategy

- **429 Too Many Requests**: Respect `Retry-After` header, sleep and retry
- **5xx Server errors**: Exponential backoff, 3 attempts max
- **401 Unauthorized**: Raise `TokenExpiredError` — CLI needs re-auth
- **403 Forbidden**: Log warning, skip resource (insufficient scopes)
- **Per-item errors**: Caught and counted, never crash the whole scrape
- **Final summary**: Prints counts of teams, channels, messages, attachments, errors

## Data Flow

```
User (CLI)
  → login() [Playwright]
    → TokenManager [JWT + cache]
      → TeamsClient [CSA API] + GraphClient [Graph API]
        → Scrapers [channels, attachments, assignments, files]
          → Exporter [JSON to data/]
```
