from datetime import date, timedelta
from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource
from magister_to_gcal.calendar_targets import google_calendar
from magister_to_gcal.sync.diff import sync_events
from magister_to_gcal.sync.state import StateStore
from magister_to_gcal.config import settings



def main() -> None:
    # 1. Setup Calendar
    print(f"Ensuring calendar '{settings.GCALENDAR_NAME}' exists...")
    cal_id = google_calendar.get_or_create_calendar(
        settings.GCALENDAR_NAME,
        settings.TIMEZONE
    )

    # 2. Setup State and Source
    state = StateStore("state.db")
    src = MagisterBrowserSource(
        base_url="https://zaam.magister.net",
        person_id=263928,  # Ella
        storage_state_path="storage_state.json",
    )

    # 3. Fetch Events (Next 21 days)
    today = date.today()
    end_date = today + timedelta(days=21)

    print(f"Fetching events from Magister ({today} to {end_date})...")
    events = src.fetch_events(today, end_date, headed=False)
    print(f"Fetched {len(events)} events.")

    # 4. Perform Sync
    print("Synchronizing with Google Calendar...")
    sync_events(cal_id, events, state)

    print("Sync complete ✅")


if __name__ == "__main__":
    main()