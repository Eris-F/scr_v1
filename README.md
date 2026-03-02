# Teams Scraper

Minimal Microsoft Teams scraper using Playwright for auth + httpx for Graph API scraping.

## Setup

```bash
uv sync
playwright install chromium
```

## Usage

```bash
# 1. Login (opens browser for Entra ID login + MFA)
python -m teams_scraper login

# 2. List joined teams (quick check that token works)
python -m teams_scraper teams

# 3. Scrape a specific team
python -m teams_scraper scrape --team "TEAM_NAME" --output data/

# 4. Scrape everything
python -m teams_scraper scrape-all --output data/
```

## Config

Edit `config.yaml`:

```yaml
output_dir: "./data"
auth_dir: "./auth"
teams_filter: []          # empty = all, or list display names
download_attachments: true
include_assignments: true
```

## How it works

1. **Auth**: Playwright opens Teams, you login manually. Bearer token is intercepted from Graph API requests.
2. **Scrape**: httpx makes direct Graph API calls with the token. Paginated, with retry on 429/5xx.

Session is cached in `auth/session.json` for reuse.
