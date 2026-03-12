# Troubleshooting

## uv exit code 127 on Fedora/Linux

**Problem:** Running `uv sync` returns exit code 127 even though `which uv` finds the binary at `~/.local/bin/uv`.

**Root cause:** The zsh shell in some sandbox/tool environments doesn't properly inherit PATH even when `~/.local/bin` is in it. The `uv` binary exists and works, but the shell can't find it via the standard PATH resolution.

**Solution:** Always invoke uv with its full path or use `bash -c`:
```bash
# This works:
bash -c 'cd /path/to/project && /home/erisf/.local/bin/uv sync'

# Or:
bash -c 'cd /path/to/project && uv sync'

# This does NOT work (exit 127):
cd /path/to/project && uv sync
```

**Key insight:** Wrapping the command in `bash -c '...'` resolves the PATH issue. This applies to any binary in `~/.local/bin/` that shows exit code 127.

## Playwright browser not installed

If you get an error about missing browser:
```bash
bash -c 'cd /path/to/project && .venv/bin/playwright install chromium'
```

## Token not captured during login

The scraper needs **two** tokens: a Graph API token and a Teams CSA token.

If the login flow completes but tokens are missing:
- Make sure you're navigating within Teams after login (click around, open a channel)
- The **Graph token** is captured from requests to `graph.microsoft.com` — Teams needs to make at least one Graph API call
- The **CSA token** is captured from requests to `teams.cloud.microsoft/api/csa` — opening a channel conversation triggers this
- Try the login flow again; sometimes the first load doesn't trigger API calls immediately
- If only the Graph token is captured, you can still list teams/channels but message scraping will fall back to the Graph/Groups API (may 403)

## Silent CSA refresh fails

If `try_silent_csa_refresh()` fails after previously working:
- The saved `ESTSAUTHPERSISTENT` cookie in `auth/session.json` may have expired
- Delete `auth/session.json` and `auth/tokens.json`, then run `login` again for a fresh interactive session
