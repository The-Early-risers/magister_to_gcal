# magister_to_gcal

Syncs a child's Magister school agenda into a dedicated Google Calendar using Playwright browser automation and the Google Calendar API. Personal-use tool, Windows-only (DPAPI).

## Stack

- Python 3.11 / 3.12
- Playwright (sync API) — browser automation for Magister auth
- Google API Python Client — Calendar write target
- pywin32 — Windows DPAPI token encryption
- SQLite (stdlib) — local sync state
- pytest — test runner
- ruff — linter and formatter
- python-dotenv — config via `.env`

## Project Layout

```
magister_to_gcal/
  agenda_sources/   # Fetch + normalise events (source-only, no calendar logic)
  calendar_targets/ # Write to Google Calendar (target-only, no source logic)
  sync/             # diff.py (idempotent sync) + state.py (SQLite mapping)
  test/             # pytest unit tests (no browser, no network)
  config.py         # Settings dataclass, loaded from .env
  models.py         # (reserved)
main.py             # Entrypoint
DESIGN.md           # Architecture decisions — read before changing structure
```

## Commands

### Dev

```bash
# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (first time)
playwright install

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

### Sync (manual run)

```bash
python main.py
```

## Workflow — Agent Rules

These are non-negotiable. Follow them on every task, no exceptions.

### Branching

- `main` is protected. Never commit or push directly to `main`.
- Every feature or fix gets its own branch: `feature/<short-description>` or `fix/<short-description>`.
- One feature = one branch. Do not bundle unrelated changes.

### Commit discipline

- Commits must be atomic: one logical change per commit.
- Commit message format: `<type>: <short description>` (e.g. `feat: add ICS agenda source`, `fix: handle naive datetime in _parse_dt`).
- Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.
- Do not commit: `storage_state.json`, `token.json`, `auth_token.bin`, `state.db`, `credentials.json`. These are in `.gitignore` — keep them there.

### Pull Requests

- All work merges via PR only. No direct merges to `main`.
- A PR must pass all of the following before merge:
  1. `pytest -q` — all tests green
  2. `ruff check .` — zero lint errors
  3. `ruff format --check .` — no formatting issues
- PR description must state: what changed, why, and how it was tested.
- Keep PRs small and focused. If a task grows beyond one clear purpose, split it.

### Before starting any task

1. Read `DESIGN.md` fully — it defines the architecture boundaries.
2. Check that you are on a fresh branch off `main`.
3. Confirm tests pass on `main` before you begin: `pytest -q`.

## Important Constraints

- IMPORTANT: `AgendaEvent` is the only data model crossing the source/target boundary. Never pass raw Magister dicts into calendar logic.
- IMPORTANT: Sync must remain idempotent. Running `main.py` twice must never create duplicates.
- IMPORTANT: Never wipe or recreate the Google Calendar. All deletes go through `delete_event()` keyed by UID.
- IMPORTANT: Never store credentials, tokens, or secrets in code or committed files. Use `.env` + `.gitignore`.
- `MagisterBrowserSource` must stay read-only with respect to Magister.
- Do not add UI, bidirectional sync, or multi-child support — see DESIGN.md §7.
- Tests must not open browsers, hit Magister, or call Google APIs. Mock everything external.
- Windows DPAPI is intentional — do not replace with plaintext storage.

## Architecture Notes

- Auth flow: cached DPAPI token → fresh browser capture → interactive fallback. See `magister_browser.py::_fetch_events_once`.
- UID matching is the sole key for sync decisions. If a UID changes, the event is treated as deleted + recreated.
- State lives in `state.db` (SQLite). The mapping table is `uid → gcal_event_id + last_hash`. See `sync/state.py`.
- `_event_hash()` in `google_calendar.py` determines whether an update is needed. Changing the hash inputs changes sync behaviour — update tests accordingly.
- If Magister ever provides an ICS feed, only `agenda_sources/` changes. Sync and target layers are untouched by design.
