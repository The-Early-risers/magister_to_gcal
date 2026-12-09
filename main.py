# WHAT:    Entry point: one sync run (fetch from Magister, sync into Google Calendar), always
#          ending with a run report, and an exit code that says whether it worked.
# WHY:     Cron runs this daily. Before 2026-12-09 a failure only reached a log inside the
#          container, and the sync was dead for nine months unnoticed (brief item 1). Every
#          run now writes a report and POSTs it when REPORT_URL is set, and a failure exits 1.
# ASSUMES: Runtime files (state.db, storage_state.json, token.json, credentials.json) live in
#          DATA_DIR, which this process chdirs into (Kai K-05: relative paths resolve there).
# BREAKS:  The container's cron entry (entrypoint.sh) runs this; Home Assistant reads the POST.

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource
from magister_to_gcal.calendar_targets import google_calendar
from magister_to_gcal.config import load_settings
from magister_to_gcal.sync.diff import sync_events
from magister_to_gcal.sync.report import RunReport, sanitise_error, write_report
from magister_to_gcal.sync.state import StateStore


def _window(tz: ZoneInfo) -> tuple[date, datetime, datetime]:
    """Today in tz, and the window [today 00:00, today+14 00:00) in tz (Luca D-02)."""
    today = datetime.now(tz).date()
    start = datetime(today.year, today.month, today.day, tzinfo=tz)
    end_day = today + timedelta(days=14)
    end = datetime(end_day.year, end_day.month, end_day.day, tzinfo=tz)
    return today, start, end


def main() -> int:
    """Run one sync cycle and write the run report.

    This is a public test seam (ADR-001): accepts no parameters itself but
    delegates to sync_events (which takes source, target and state as params)
    and write_report. The process exit code is this function's return value.

    Sequence:
    1. Validate config (exits non-zero if MAGISTER_PERSON_ID unset).
    2. Build window: today .. today + 14 days in TIMEZONE.
    3. Fetch events from Magister source.
    4. Run sync_events with window bounds.
    5. Write run report to DATA_DIR; POST to REPORT_URL if configured.
    6. Return 0 on success, 1 on any exception.

    The run report is written even on failure. A POST failure does not change
    the return code.

    Returns:
        0 on success, 1 on failure.
    """
    # Step 1. FAILS: a configuration error exits here, before any network call, with no
    # report (the criterion forbids network calls first). Home Assistant's "no report in
    # 26 hours" alert (docs/operations/setup.md) is what notices that, and a dead container.
    settings = load_settings()
    data_dir = Path(settings.DATA_DIR).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(data_dir)

    tz = ZoneInfo(settings.TIMEZONE)
    today, window_start, window_end = _window(tz)
    report = RunReport(
        status="failed",
        timestamp="",
        window_start=window_start.isoformat(),
        window_end=window_end.isoformat(),
    )
    source = MagisterBrowserSource(
        base_url=settings.MAGISTER_BASE_URL,
        person_id=settings.MAGISTER_PERSON_ID,
        school=settings.MAGISTER_SCHOOL,
        username=settings.MAGISTER_USERNAME,
        password=settings.MAGISTER_PASSWORD,
        storage_state_path="storage_state.json",
        timezone=settings.TIMEZONE,
    )
    try:
        print(
            f"Fetching events from Magister ({today} to {today + timedelta(days=14)})..."
        )
        events, skipped = source.fetch_events(today, today + timedelta(days=14))
        report.fetched = len(events) + skipped
        report.skipped = skipped
        print(f"Fetched {report.fetched} items ({skipped} skipped).")

        calendar_id = google_calendar.target_calendar_id(settings)
        result = sync_events(
            calendar_id,
            events,
            StateStore("state.db"),
            window_start,
            window_end,
            skipped,
        )
        report.status = "ok"
        report.fetched, report.skipped = result.fetched, result.skipped
        report.created, report.updated, report.deleted = (
            result.created,
            result.updated,
            result.deleted,
        )
        print(f"Sync complete: {result}")
    except Exception as exc:  # noqa: BLE001 — every failure must become a report
        # DECISION (Luca D-06): the secrets are known before anything can fail, and the
        # message is sanitised before it is stored or printed.
        secrets = [settings.MAGISTER_PASSWORD, source.captured_token or ""]
        report.error = sanitise_error(f"{type(exc).__name__}: {exc}", secrets)
        print(f"Sync failed: {report.error}", file=sys.stderr)
    finally:
        report.timestamp = datetime.now(timezone.utc).isoformat()
        write_report(report, data_dir, settings.REPORT_URL)

    return 0 if report.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
