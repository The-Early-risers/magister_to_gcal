import os
from datetime import date, timedelta
from pathlib import Path

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource
from magister_to_gcal.calendar_targets import google_calendar
from magister_to_gcal.config import settings
from magister_to_gcal.sync.diff import sync_events
from magister_to_gcal.sync.state import StateStore


def main() -> None:
    # Resolve data directory. All runtime files (state.db, storage_state.json,
    # token.json, credentials.json) live here. In Docker this is /data (volume).
    data_dir = Path(settings.DATA_DIR)
    data_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(data_dir)

    # 1. Setup Calendar
    print(f"Ensuring calendar '{settings.GCALENDAR_NAME}' exists...")
    cal_id = google_calendar.get_or_create_calendar(
        settings.GCALENDAR_NAME,
        settings.TIMEZONE,
    )

    # 2. Setup State and Source
    state = StateStore("state.db")
    src = MagisterBrowserSource(
        base_url=settings.MAGISTER_BASE_URL,
        person_id=settings.MAGISTER_PERSON_ID,
        school=settings.MAGISTER_SCHOOL,
        username=settings.MAGISTER_USERNAME,
        password=settings.MAGISTER_PASSWORD,
        storage_state_path="storage_state.json",
    )

    # 3. Fetch Events (next 14 days)
    today = date.today()
    end_date = today + timedelta(days=14)

    print(f"Fetching events from Magister ({today} to {end_date})...")
    events = src.fetch_events(today, end_date)
    print(f"Fetched {len(events)} events.")

    # 4. Perform Sync
    print("Synchronizing with Google Calendar...")
    sync_events(cal_id, events, state)

    print("Sync complete")


if __name__ == "__main__":
    main()
