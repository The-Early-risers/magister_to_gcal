# magister_to_gcal

Syncs a child's Magister school agenda into a dedicated Google Calendar using
Playwright browser automation and the Google Calendar API. Runs as a Docker
container on Proxmox with a daily 6am cron schedule.

## Stack

- Python 3.12
- Playwright (sync API) — headless Chromium for Magister auth
- Google API Python Client — Calendar write target
- SQLite (stdlib) — local sync state
- pytest — test runner
- ruff — linter and formatter
- python-dotenv — config via `.env`

## Project Layout

```
magister_to_gcal/
  agenda_sources/   # Fetch + normalise events (source-only, no calendar logic)
  calendar_targets/ # Write to Google Calendar (target-only, no source logic)
  sync/             # diff.py (idempotent sync) + state.py (SQLite mapping) + report.py (run report)
  test/             # pytest unit tests (no browser, no network)
  cleanup.py        # Duplicate cleanup command (dry run; --apply deletes)
  config.py         # Settings dataclass + load_settings() (validation)
tests/acceptance/   # Frozen acceptance tests from the agents pipeline (never edit)
main.py             # Entrypoint
Dockerfile          # Container image definition
docker-compose.yml  # Service definition with volume mount
entrypoint.sh       # Sets the clock to TIMEZONE, exports env vars for cron, starts cron
.env.example        # Documents all required environment variables
DESIGN.md           # Architecture decisions — read before changing structure
docs/
  decisions/        # Architecture Decision Records (ADRs)
  operations/       # Runbooks: setup.md covers first run, service account, run reports and the
                    # Home Assistant alerts, duplicate cleanup, upgrade, troubleshooting
```

## ADRs — Relevant by Area

| Area | ADR | Decision |
|---|---|---|
| Magister auth | ADR-001 | Drop DPAPI, use environment variables for credentials |
| Scheduling | ADR-002 | Cron inside container (not external scheduler) |
| Google OAuth | ADR-003 | First-run OAuth remains a manual one-time step (local use) |
| Google auth | ADR-004 | Service account for the container (Proposed; supersedes ADR-003 there) |

All ADRs are in `docs/decisions/`. Read the relevant ADRs before modifying an
area they govern.

## Commands

### Dev

```bash
# Install dependencies (creates requirements.txt if missing)
pip install -r requirements.txt

# Install Playwright browsers (first time)
playwright install chromium

# Run all tests
pytest -q

# Run a single test file
pytest magister_to_gcal/test/test_sync_diff.py -v

# Lint and format check
ruff check .
ruff format --check .

# Auto-fix lint
ruff check --fix .
ruff format .
```

### Docker

```bash
# Build and start (detached)
docker compose up -d --build

# Trigger a manual sync inside the running container
docker exec magister_sync python /app/main.py

# Tail cron logs
docker exec magister_sync tail -f /var/log/cron.log
```

### Sync (local / manual run)

```bash
python main.py                            # exit 0/1; writes DATA_DIR/run_report.json
python -m magister_to_gcal.cleanup        # list duplicate events (dry run)
python -m magister_to_gcal.cleanup --apply  # delete them (Aaron's call on the real calendar)
```

## Workflow — Agent Rules

These are non-negotiable. Follow them on every task, no exceptions.

### Branching

- `master` is protected. Never commit or push directly to `master`.
- Every feature or fix gets its own branch: `feature/<short-description>` or `fix/<short-description>`.
- One feature = one branch. Do not bundle unrelated changes.

### Commit discipline

- Commits must be atomic: one logical change per commit.
- Commit message format: `<type>: <short description>` (e.g. `feat: add ICS agenda source`, `fix: handle naive datetime in _parse_dt`).
- Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.
- Do not commit: `storage_state.json`, `token.json`, `state.db`, `credentials.json`, `.env`. These are in `.gitignore` — keep them there.

### Pull Requests

- All work merges via PR only. No direct merges to `master`.
- A PR must pass all of the following before merge:
  1. `pytest -q` — all tests green
  2. `ruff check .` — zero lint errors
  3. `ruff format --check .` — no formatting issues
  4. GitHub Actions green on the feature branch
- PR description must state: what changed, why, how it was tested, and list any proposed ADRs.
- Keep PRs small and focused. If a task grows beyond one clear purpose, split it.

### Before starting any task

1. Read `DESIGN.md` fully — it defines the architecture boundaries.
2. Read any ADRs relevant to the area being changed (see table above).
3. Check that you are on a fresh branch off `master`.
4. Confirm tests pass on `master` before you begin: `pytest -q`.

## Important Constraints

- IMPORTANT: `AgendaEvent` is the only data model crossing the source/target boundary. Never pass raw Magister dicts into calendar logic.
- IMPORTANT: Sync must remain idempotent. Running `main.py` twice must never create duplicates.
- IMPORTANT: Never wipe or recreate the Google Calendar. All deletes go through `delete_event()` keyed by UID.
- IMPORTANT: Never store credentials, tokens, or secrets in code or committed files. Use `.env` + `.gitignore`.
- `MagisterBrowserSource` must stay read-only with respect to Magister.
- Do not add UI, bidirectional sync, or multi-child support — see DESIGN.md §7.
- Tests must not open browsers, hit Magister, or call Google APIs. Mock everything external.

## Architecture Notes

- Auth flow: load `storage_state.json` → navigate to Magister → auto-login if session expired → save updated session. See `magister_browser.py::fetch_events`.
- Credentials (`MAGISTER_SCHOOL`, `MAGISTER_USERNAME`, `MAGISTER_PASSWORD`) come from environment variables. See ADR-001.
- UID matching is the sole key for sync decisions. If a UID changes, the event is treated as deleted + recreated.
- State lives in `state.db` (SQLite). The mapping table is `uid → gcal_event_id + last_hash + event_start` (event_start added by a lazy migration on open; NULL for rows written before it, and those are never deleted). See `sync/state.py`.
- `_event_hash()` in `google_calendar.py` determines whether an update is needed. Changing the hash inputs changes sync behaviour — update tests accordingly.
- Deletion is limited to the fetched window: a stored event is deleted only if its stored start is inside [today, today+14) in TIMEZONE. Rows without a start (old version) are never deleted. An empty fetch while events are expected in the window raises `EmptyFetchError`. See `sync/diff.py`.
- Every run ends with `sync/report.py::write_report` (`DATA_DIR/run_report.json`, optional POST to `REPORT_URL`); `main()` returns 1 on failure. Secrets are redacted with `sanitise_error`.
- `sync/diff.py` calls the target through the `google_calendar` module (not imported names), so tests patch `magister_to_gcal.calendar_targets.google_calendar.*`.
- Environment variables (full list and meaning in `.env.example` and README): the Magister ones, `GCALENDAR_NAME` (OAuth mode), `GCALENDAR_ID` + `SERVICE_ACCOUNT_KEY_FILE` (service-account mode, set together), optional `REPORT_URL` (webhook for the run report), `TIMEZONE` (event times and the 06:00 cron), `DATA_DIR`.
- `config.load_settings()` validates (no default `MAGISTER_PERSON_ID`; both or neither of `GCALENDAR_ID`/`SERVICE_ACCOUNT_KEY_FILE`). Importing `config` never exits.
- `tests/acceptance/` holds frozen tests from the agents pipeline: never edit or reformat them (excluded in `ruff.toml`).
- `DATA_DIR` env var sets where runtime files (`state.db`, `storage_state.json`, `token.json`, `credentials.json`) are stored. Defaults to `.` for local dev, set to `/data` in Docker.
- If Magister ever provides an ICS feed, only `agenda_sources/` changes. Sync and target layers are untouched by design.
