# Magister → Google Calendar Sync

## 1. Problem Statement

I want to keep my child's school schedule from Magister visible in my personal
Google Calendar. The system is for personal use only and must be reliable,
low-maintenance, and non-destructive.

The solution must work even if Magister does not provide official iCalendar
access.

---

## 2. Constraints & Assumptions

- No official Magister API or ICS feed is assumed.
- Access may require browser automation.
- The system must be read-only with respect to Magister.
- Google Calendar is the only target calendar.
- The system runs unattended in a Docker container on Proxmox.
- Secrets must never be committed to version control.
- Magister credentials are stored as environment variables (see ADR-001).

---

## 3. Architecture Overview

The system is split into two independent layers:

1. **Agenda Sources**
   - Responsible only for fetching and normalizing events.
   - Must return events as `AgendaEvent` objects.
   - Examples:
     - `MagisterBrowserSource` (Playwright-based, current implementation)
     - `IcsAgendaSource` (future replacement if Magister adds ICS support)

2. **Calendar Targets**
   - Responsible only for writing events to external calendars.
   - Must be idempotent and safe.
   - Initial target: Google Calendar.

Agenda sources must not contain calendar logic.
Calendar targets must not contain source-specific logic.

---

## 4. Core Data Model

### AgendaEvent

An agenda event is represented by:

- `uid` (string, stable unique identifier from source)
- `title` (string)
- `start` (datetime, timezone-aware)
- `end` (datetime, timezone-aware)
- `location` (optional string)
- `description` (optional string)
- `last_modified` (optional datetime)

All internal logic operates on this model only.

---

## 5. Sync Rules

- A dedicated Google Calendar is used.
- Events are matched using `AgendaEvent.uid`.
- A persistent mapping (`uid → google_event_id`) is stored locally.
- On sync:
  - New UID → create event
  - Existing UID with changed content → update event
  - Missing UID → delete event
- No duplicate events may be created.
- Sync must be safe to run repeatedly.

---

## 6. State Management

- State is stored locally using SQLite.
- In Docker, the state files live on a named volume (`/data`).
- The system must tolerate restarts and partial failures.
- Google Calendar must never be wiped wholesale.

---

## 7. Deployment Model

The system runs as a Docker container on a Proxmox host:

- Image: `python:3.12-slim` with Playwright Chromium installed
- Scheduler: `cron` inside the container, running at 6am daily (see ADR-002)
- State persistence: named Docker volume mounted at `/data`
- Configuration: environment variables loaded from `.env` via `python-dotenv`
- No display server — Playwright runs fully headless

First-run setup requires a one-time manual Google OAuth step performed locally
before deploying the container. See `docs/operations/setup.md`.

---

## 8. Non-goals

- No bidirectional sync.
- No UI.
- No editing of events in Google Calendar.
- No support for multiple children or multiple sources (for now).
- No attempt to be a reusable library or product.
- No automatic Google OAuth — the first-run flow requires a browser (see ADR-003).

---

## 9. Future Evolution

If Magister enables iCalendar access:
- The agenda source can be swapped without touching sync logic.
- No redesign should be required.
