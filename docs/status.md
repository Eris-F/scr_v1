# Teams Scraper - Status

## Current State: Functional prototype — messages, files, and assignments scraping implemented
**Last updated:** 2026-03-12

## Completed
- [x] Project structure created (`teams-scraper/src/teams_scraper/`)
- [x] `pyproject.toml` with uv — dependencies installed and synced
- [x] Playwright Chromium browser installed
- [x] Auth module: `login.py` (4-tier: cached → silent refresh → headless → interactive), `token_manager.py` (JWT decode, expiry check, silent CSA refresh)
- [x] Dual token capture: Graph API token + Teams CSA token
- [x] Graph client: `graph_client.py` (async httpx, pagination, retry on 429/5xx, 401 token refresh, 403 skip)
- [x] Teams CSA client: `teams_client.py` (async httpx, `replyChains` pagination via `continuationToken`)
- [x] Endpoints: `endpoints.py` (URL builders for teams, channels, education, drives)
- [x] Pydantic models: `schemas.py` (Team, Channel, Message, Attachment, Assignment — all with `extra="ignore"`)
- [x] Scrapers: `channels.py` (3-tier: CSA → Graph → Groups), `attachments.py` (download), `assignments.py` (education API), `files.py` (recursive drive listing + download)
- [x] Storage: `exporter.py` (JSON export to `data/{type}/`)
- [x] CLI: `cli.py` with Typer — `login`, `teams`, `scrape`, `scrape-all`, `files` commands
- [x] CLI imports verified (`python -m teams_scraper --help` works)

## Tested (with real data)
- [x] Auth flow — browser launches, login + MFA works
- [x] Token interception — captures both Graph + CSA tokens from intercepted requests
- [x] Improved interceptor to capture tokens from multiple Microsoft API domains for faster capture
- [x] Token persisted to `auth/tokens.json` — subsequent runs skip browser if token still valid
- [x] 4-tier auth: cached token → silent CSA refresh → headless session refresh → interactive login
- [x] CSA message scraping — 1,711 messages fetched successfully
- [x] CSA response parsing: `replyChains[].messages[]` with pagination

## Key Pivots
- Token scopes do NOT include `ChannelMessage.Read.All` — Graph `/teams/{id}/channels/{id}/messages` returns 403
- **Solution: Teams CSA internal API** — discovered via debug that Teams web uses `teams.cloud.microsoft/api/csa/emea/api/v2/teams/{thread_id}/channels/{channel_id}?pageSize=N` with a separate bearer token
- Auth now captures TWO tokens: Graph (for /me, teams, channels, drives) + CSA (for channel messages)
- Message fetch strategy: CSA → Graph → Groups threads API (3-tier fallback)
- `scrape --team` takes team ID (not display name)
- Fixed CSA token capture spam (only logs once per login)
- Added assignments to `scrape` command (was only in `scrape-all`)
- Added recursive SharePoint drive scraper (`scrapers/files.py`) — downloads all files preserving folder structure, skips media files by default
- New CLI command: `files --team ID [--ext .pdf,.docx] [--download]` — list or download team drive files
- Hybrid assignments: tries Education API first, then falls back to drive files
- `scrape` now does messages + assignments + drive files in one command

## Not Yet Tested (with real data)
- [ ] Graph API pagination with large datasets
- [ ] Attachment downloading (bearer token for driveItem URLs may not work for all URL types)
- [ ] Assignment scraping via Education API (likely 403 without education scopes — handled gracefully)
- [ ] Drive file downloading at scale
- [ ] Silent CSA refresh flow (token_manager.try_silent_csa_refresh)

## Known Considerations
- Assignment scraper will likely fail with 403 unless the intercepted token has education scopes — this is handled gracefully with a warning
- Token captured from Teams web app may have limited scopes vs. a registered app — this is by design for the prototype
- Attachment download uses the bearer token for driveItem URLs, which may or may not work depending on the URL type
- Drive file scraper skips media files (.mp4, .mov, etc.) by default to avoid large downloads
- No unit/integration tests yet
- No structured logging (uses rich console output)
