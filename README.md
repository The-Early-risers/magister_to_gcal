Here’s a **clean, honest README.md** that matches what you’ve actually built and how it really works. You can copy-paste this straight into a `README.md` at the project root.

---

# Magister → Google Calendar Sync

Personal tool to sync a child’s **Magister agenda** into a dedicated **Google Calendar**, safely and reliably.

This project intentionally avoids scraping credentials or bypassing security. It uses a real browser session, securely caches short-lived auth tokens, and degrades gracefully when re-authentication is required.

---

## What this does

* Fetches agenda (appointments/lessons) from **Magister**
* Maps them into structured calendar events
* Syncs them into a **dedicated Google Calendar**
* Updates changed events, creates new ones, deletes removed ones
* Avoids duplicates
* Runs unattended most of the time

---

## What this does *not* do

* ❌ Does not store your Magister username or password
* ❌ Does not bypass SSO / 2FA
* ❌ Does not attempt “fully automated” login hacks
* ❌ Does not sync grades, messages, or homework (agenda only)

---

## High-level architecture

```
Magister (web app)
   │
   │  (real browser session via Playwright)
   ▼
Agenda JSON (afspraken API)
   │
   │  mapping + diffing
   ▼
Google Calendar (via OAuth)
```

---

## Authentication model (important)

### Magister

* Uses a **real browser session** (Playwright)
* Session cookies are stored in `storage_state.json`
* The short-lived `Authorization` header is:

  * captured once during an interactive run
  * **encrypted using Windows DPAPI**
  * stored as `auth_token.bin`
* Most runs are fully headless
* If Magister expires the session/token:

  * the tool opens a browser
  * you log in once
  * it refreshes the token automatically

**No credentials are stored in plaintext.**

### Google Calendar

* Uses standard Google OAuth (Desktop app)
* Credentials file: `credentials.json`
* OAuth token cached in `token.json`

---

## Project structure (simplified)

```
.
├── main.py
├── DESIGN.md
├── README.md
├── magister_to_gcal/
│   ├── agenda_sources/
│   │   └── magister_browser.py
│   ├── calendar_targets/
│   │   └── google_calendar.py
│   ├── sync/
│   │   ├── diff.py
│   │   └── state.py
│   ├── config.py
│   └── models.py
├── test/
│   └── ... pytest tests ...
├── storage_state.json        # browser session (ignored)
├── auth_token.bin            # encrypted Magister token (ignored)
├── token.json                # Google OAuth token (ignored)
└── state.db                  # sync state (ignored)
```

---

## Setup

### 1. Python

* Python 3.11 or 3.12 recommended
* Windows environment

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

Key dependencies:

* playwright
* google-api-python-client
* pywin32
* pytest (for tests)

### 3. Playwright setup

```powershell
playwright install
```

### 4. Google Calendar credentials

* Create a Google Cloud project
* Enable **Google Calendar API**
* Create **OAuth Desktop credentials**
* Download `credentials.json` into project root

---

## Configuration

Edit `magister_to_gcal/config.py`:

```python
GCALENDAR_NAME = "School - Ella (Magister)"
TIMEZONE = "Europe/Amsterdam"
```

`person_id` is set in `main.py` (child’s Magister ID).

---

## Running the sync

### Normal run (recommended)

```powershell
python main.py
```

Behavior:

* Tries headless first
* If session is valid → no browser, no prompts
* If session expired → browser opens, you log in once

### First run

Expect:

* Google OAuth browser popup
* Magister login in Playwright browser

Subsequent runs are usually unattended.

---

## When things break (recovery)

### Magister login loop / auth errors

Delete cached auth and rerun:

```powershell
del auth_token.bin
del storage_state.json
python main.py
```

### Google auth issues

Delete:

```powershell
del token.json
python main.py
```

---

## Testing

Unit tests cover:

* sync diff logic (create/update/delete)
* event hashing
* Magister item → event mapping
* SQLite state store
* DPAPI token caching (mocked)

Run all tests:

```powershell
pytest -q
```

Tests do **not**:

* open browsers
* hit Magister
* hit Google APIs

---

## Design choices (why this way)

* **Browser-based auth** instead of credential scraping
  → more robust, safer, future-proof
* **Encrypted token cache (DPAPI)**
  → enables headless runs without storing secrets
* **Idempotent sync + state DB**
  → no duplicates, safe deletes
* **Heavy unit testing on logic**
  → confidence without fragile integration tests

---

## Limitations

* Windows-only (because DPAPI)
* Requires occasional manual login when Magister expires sessions
* Magister UI/API changes may require small adjustments

---

## License / usage

Personal use only.
You are responsible for complying with Magister and Google terms.

---

