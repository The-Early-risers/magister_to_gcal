---

# Magister → Google Calendar Sync

Personal tool to sync a child's **Magister agenda** into a dedicated **Google Calendar**, fully automatically.

Runs as a Docker container on Proxmox. Syncs at 6am daily with no manual interaction.

---

## What this does

- Fetches agenda (appointments/lessons) from **Magister** using headless Playwright
- Maps them into structured calendar events
- Syncs them into a **dedicated Google Calendar**
- Updates changed events, creates new ones, deletes removed ones (only inside the fetched
  14-day window: past lessons stay)
- Titles read like a timetable: the subject, marked `Cancelled:`, `Homework:` or `Test:`;
  cancelled lessons stay visible
- Refuses an empty fetch that would empty the calendar, and fails the run instead
- Writes a run report after every run and can POST it to Home Assistant, so a failure is
  seen the same morning
- Logs in to Magister automatically when the session expires
- A duplicate cleanup command (`python -m magister_to_gcal.cleanup`, dry run unless
  `--apply`) removes events that carry the same Magister id
- Google access through a service account, which never expires (ADR-004)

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

- Recommended: a service account the calendar is shared with (`GCALENDAR_ID` and
  `SERVICE_ACCOUNT_KEY_FILE`, ADR-004). No browser step, no expiry.
- Otherwise standard Google OAuth (Desktop app): a one-time manual step, and refresh tokens
  expire after 7 days while the OAuth app is in "Testing" status. See the
  [Setup Guide](docs/operations/setup.md)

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
| `MAGISTER_PERSON_ID` | Child's Magister person ID (integer). Required |
| `MAGISTER_SCHOOL` | School name for login autocomplete |
| `MAGISTER_USERNAME` | Magister username |
| `MAGISTER_PASSWORD` | Magister password |
| `GCALENDAR_NAME` | OAuth mode: target Google Calendar name |
| `GCALENDAR_ID` | Service-account mode: target calendar id (set with the key file) |
| `SERVICE_ACCOUNT_KEY_FILE` | Service-account mode: path to the JSON key |
| `REPORT_URL` | Optional: webhook the run report is POSTed to |
| `TIMEZONE` | IANA timezone string, e.g. `Europe/Amsterdam`; the sync runs at 06:00 here |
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
    │   ├── diff.py             # Idempotent sync logic (window-limited deletion)
    │   ├── report.py           # Run report: DATA_DIR file + optional webhook POST
    │   └── state.py            # SQLite UID→event_id mapping
    ├── cleanup.py              # Duplicate cleanup: python -m magister_to_gcal.cleanup
    └── config.py               # Settings from environment (load_settings)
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

First look at `DATA_DIR/run_report.json` (the last run's status and error) and the
container log (`/var/log/cron.log`). [docs/operations/setup.md](docs/operations/setup.md)
covers recovery, including:

- a failed Magister login or an expired session (storage state),
- an expired or revoked Google token (move to a service account),
- a run that failed with `EmptyFetchError` (Magister returned nothing while lessons were
  expected; nothing was changed),
- a report that did not reach Home Assistant (the failed POST is in the log; the file is
  still written),
- duplicate events (the cleanup command).

---

## License / usage

Personal use only.
You are responsible for complying with Magister and Google terms of service.
