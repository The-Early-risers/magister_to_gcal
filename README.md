---

# Magister → Google Calendar Sync

Personal tool to sync a child's **Magister agenda** into a dedicated **Google Calendar**, fully automatically.

Runs as a Docker container on Proxmox. Syncs at 6am daily with no manual interaction.

---

## What this does

- Fetches agenda (appointments/lessons) from **Magister** using headless Playwright
- Maps them into structured calendar events
- Syncs them into a **dedicated Google Calendar**
- Updates changed events, creates new ones, deletes removed ones
- Avoids duplicates
- Logs in to Magister automatically when the session expires

---

## What this does *not* do

- ❌ Does not store credentials in the codebase
- ❌ Does not bypass SSO / 2FA
- ❌ Does not sync grades, messages, or homework (agenda only)
- ❌ Does not support multiple children

---

## Architecture

```
Magister (web app)
   │
   │  headless Playwright browser (auto-login on session expiry)
   ▼
Magister agenda API (afspraken)
   │
   │  mapping + diffing
   ▼
Google Calendar (via OAuth)
```

---

## Authentication

### Magister

- Playwright logs in automatically using `MAGISTER_SCHOOL`, `MAGISTER_USERNAME`, `MAGISTER_PASSWORD` from environment variables
- After login, the session is saved to `storage_state.json` on the Docker volume
- Subsequent runs reuse the session; login only happens again when it expires
- No credentials stored in code or committed files

### Google Calendar

- Standard Google OAuth (Desktop app)
- First-run authorisation is a one-time manual step — see [Setup Guide](docs/operations/setup.md)
- After that, the refresh token in `token.json` handles renewal automatically

---

## CI

[![CI](https://github.com/The-Early-risers/magister_to_gcal/actions/workflows/ci.yml/badge.svg)](https://github.com/The-Early-risers/magister_to_gcal/actions/workflows/ci.yml)

Every PR and push to `master` runs pytest and ruff on ubuntu-latest Python 3.12.

---

## Quick Start (Docker)

See [docs/operations/setup.md](docs/operations/setup.md) for the complete first-run guide. Summary:

```bash
# 1. Create the data volume (once)
docker volume create magister_data

# 2. Configure credentials
cp .env.example .env
# edit .env with real values

# 3. Complete one-time Google OAuth (requires a local browser)
pip install -r requirements.txt
python main.py   # follow the OAuth popup

# 4. Copy token and credentials to the volume
VOLUME_PATH=$(docker volume inspect magister_data --format '{{ .Mountpoint }}')
sudo cp token.json credentials.json "$VOLUME_PATH/"

# 5. Start the container
docker compose up -d
```

---

## Environment Variables

See `.env.example` for the full list. Required variables:

| Variable | Description |
|---|---|
| `MAGISTER_BASE_URL` | School Magister URL, e.g. `https://zaam.magister.net` |
| `MAGISTER_PERSON_ID` | Child's Magister person ID (integer) |
| `MAGISTER_SCHOOL` | School name for login autocomplete |
| `MAGISTER_USERNAME` | Magister username |
| `MAGISTER_PASSWORD` | Magister password |
| `GCALENDAR_NAME` | Target Google Calendar name |
| `TIMEZONE` | IANA timezone string, e.g. `Europe/Amsterdam` |
| `DATA_DIR` | Runtime data directory (default `/data` in Docker) |

---

## Project Structure

```
.
├── main.py                     # Entrypoint
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh               # Exports env vars for cron, starts daemon
├── .env.example
├── requirements.txt
├── DESIGN.md                   # Architecture decisions
├── docs/
│   ├── decisions/              # Architecture Decision Records (ADRs)
│   └── operations/
│       └── setup.md            # First-run setup guide
└── magister_to_gcal/
    ├── agenda_sources/
    │   └── magister_browser.py # Playwright auth + event fetch
    ├── calendar_targets/
    │   └── google_calendar.py  # Google Calendar write
    ├── sync/
    │   ├── diff.py             # Idempotent sync logic
    │   └── state.py            # SQLite UID→event_id mapping
    └── config.py               # Settings from environment
```

---

## Local Development

```bash
pip install -r requirements.txt
playwright install chromium
pytest -q
```

Tests do **not** open browsers, hit Magister, or call Google APIs. Everything is mocked.

---

## Troubleshooting

See [docs/operations/setup.md](docs/operations/setup.md) for recovery steps.

---

## License / usage

Personal use only.
You are responsible for complying with Magister and Google terms of service.
