# WHAT:    The Google Calendar target: authentication, event create/update/delete, and the
#          read side of the duplicate cleanup.
# WHY:     The sync stopped on 2026-03-20, seven days after the first OAuth login: an OAuth
#          app in Google's "testing" mode issues refresh tokens that expire after 7 days, and
#          renewing one needs a person at a browser (unconfirmed cause; brief item 2). A
#          service account has no such expiry (ADR-004). The OAuth path stays for local use.
# ASSUMES: Service-account mode: the calendar named by GCALENDAR_ID is shared with the service
#          account's email with "make changes to events". OAuth mode: credentials.json and
#          token.json in the working directory (main.py chdirs to DATA_DIR).
# BREAKS:  sync/diff.py calls upsert_event, delete_event and _event_hash through this module;
#          cleanup.py calls find_duplicate_groups and delete_event.

from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Optional, Tuple

from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient import discovery
from googleapiclient.discovery import Resource
from googleapiclient.errors import HttpError

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.config import load_settings

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/calendar"]
CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"
_GONE = (404, 410)  # Google answers 410 for an event that was already deleted


@dataclass
class GCalEvent:
    """A Google Calendar event as returned by the events.list API.

    Args:
        gcal_id: The Google Calendar event id string.
        magister_uid: The Magister id stored in extendedProperties.private.uid,
            or None when absent (pre-existing event not created by this tool).
        created: The event's creation timestamp as returned by the API
            (RFC 3339). Used as the tiebreaker when choosing which duplicate
            to keep and the state maps none.
        summary: The event's summary/title field.
    """

    gcal_id: str
    magister_uid: Optional[str]
    created: str  # RFC 3339 string; lexicographic sort is chronological
    summary: str


def get_calendar_service() -> Resource:
    """Return an authenticated Google Calendar API service resource.

    Selects auth method based on config:
    - Both GCALENDAR_ID and SERVICE_ACCOUNT_KEY_FILE set: service-account auth.
      Does not read token.json or start an OAuth flow.
    - Exactly one of the two set: exits non-zero with a message naming both
      required variables (see ADR-004).
    - Neither set: existing user-OAuth path (token.json / credentials.json).

    Returns:
        An authenticated googleapiclient Resource for the calendar v3 API.

    Raises:
        SystemExit: When exactly one of the service-account settings is
            configured (misconfiguration guard).
        FileNotFoundError: When OAuth path is used and credentials.json is
            absent.
    """
    # DECISION: settings are read at call time (load_settings), so the mode always matches
    # the environment the run has; load_settings is where the misconfiguration exit lives.
    settings = load_settings()
    if settings.SERVICE_ACCOUNT_KEY_FILE:
        creds = service_account.Credentials.from_service_account_file(
            settings.SERVICE_ACCOUNT_KEY_FILE, scopes=SCOPES
        )
        # DECISION: discovery.build through the module, so it is looked up at call time.
        return discovery.build("calendar", "v3", credentials=creds)

    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # FAILS: a refresh token Google has expired (OAuth app in testing mode: 7 days)
            # raises RefreshError here; main.py turns it into a failed run report.
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"'{CREDENTIALS_FILE}' not found in {os.getcwd()}. Download OAuth "
                    "Desktop credentials from Google Cloud Console, or configure a "
                    "service account (GCALENDAR_ID and SERVICE_ACCOUNT_KEY_FILE)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return discovery.build("calendar", "v3", credentials=creds)


def list_calendars() -> List[Tuple[str, str]]:
    """Returns a list of (calendar_id, summary) tuples for the authenticated user."""
    service = get_calendar_service()
    calendars = []
    page_token = None
    while True:
        calendar_list = service.calendarList().list(pageToken=page_token).execute()
        for entry in calendar_list.get("items", []):
            calendars.append((entry["id"], entry.get("summary", "No Summary")))
        page_token = calendar_list.get("nextPageToken")
        if not page_token:
            break
    return calendars


def get_or_create_calendar(
    calendar_summary: str, timezone: str = "Europe/Amsterdam"
) -> str:
    """
    OAuth mode: finds the calendar with this exact summary, or creates it, and returns its id.
    Not used in service-account mode, where the calendar is named by GCALENDAR_ID.
    """
    service = get_calendar_service()
    page_token = None
    while True:
        calendar_list = service.calendarList().list(pageToken=page_token).execute()
        for entry in calendar_list.get("items", []):
            if entry.get("summary") == calendar_summary:
                return entry["id"]
        page_token = calendar_list.get("nextPageToken")
        if not page_token:
            break
    created_calendar = (
        service.calendars()
        .insert(body={"summary": calendar_summary, "timeZone": timezone})
        .execute()
    )
    return created_calendar["id"]


def target_calendar_id(settings: object) -> str:
    """The calendar to write to: GCALENDAR_ID in service-account mode, else found by name.

    PRE: settings came from load_settings(). OAuth mode may create the calendar.
    """
    if settings.GCALENDAR_ID:  # type: ignore[attr-defined]
        return settings.GCALENDAR_ID  # type: ignore[attr-defined]
    return get_or_create_calendar(settings.GCALENDAR_NAME, settings.TIMEZONE)  # type: ignore[attr-defined]


def _event_hash(ev: AgendaEvent) -> str:
    payload = "|".join(
        [
            ev.uid,
            ev.title,
            ev.start.isoformat(),
            ev.end.isoformat(),
            ev.location or "",
            ev.description or "",
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _body(ev: AgendaEvent) -> dict:
    return {
        "summary": ev.title,
        "start": {"dateTime": ev.start.isoformat()},
        "end": {"dateTime": ev.end.isoformat()},
        "location": ev.location or "",
        "description": ev.description or "",
        "extendedProperties": {"private": {"uid": ev.uid}},
    }


def upsert_event(
    calendar_id: str, ev: AgendaEvent, existing_event_id: Optional[str]
) -> str:
    """Create or update a Google Calendar event.

    Args:
        calendar_id: The Google Calendar id to write to.
        ev: The AgendaEvent to create or update.
        existing_event_id: The Google event id to update, or None to create.

    Returns:
        The Google event id of the created or updated event.
    """
    service = get_calendar_service()
    if existing_event_id:
        try:
            updated = (
                service.events()
                .update(
                    calendarId=calendar_id, eventId=existing_event_id, body=_body(ev)
                )
                .execute()
            )
            return updated["id"]
        except HttpError as e:
            # DECISION: an event someone deleted by hand is created again. Before, its update
            # failed every run and stopped the sync for good. Rejected: failing the run.
            if getattr(e, "status_code", None) not in _GONE:
                raise
    created = service.events().insert(calendarId=calendar_id, body=_body(ev)).execute()
    return created["id"]


def delete_event(calendar_id: str, event_id: str) -> None:
    """Delete a Google Calendar event, ignoring 404 (already gone).

    Args:
        calendar_id: The Google Calendar id containing the event.
        event_id: The Google event id to delete.
    """
    service = get_calendar_service()
    try:
        service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
    except HttpError as e:
        if getattr(e, "status_code", None) in _GONE:
            return
        raise


def list_events_with_magister_uid(calendar_id: str) -> list[GCalEvent]:
    """Return all events in the calendar that carry a Magister uid.

    Paginates through the full event list. Only events with
    extendedProperties.private.uid set are returned.

    Args:
        calendar_id: The Google Calendar id to query.

    Returns:
        List of GCalEvent objects, one per matching Google Calendar event.
    """
    service = get_calendar_service()
    out: list[GCalEvent] = []
    page_token = None
    while True:
        page = (
            service.events()
            .list(calendarId=calendar_id, pageToken=page_token, maxResults=2500)
            .execute()
        )
        for item in page.get("items", []):
            uid = ((item.get("extendedProperties") or {}).get("private") or {}).get(
                "uid"
            )
            if uid:
                out.append(
                    GCalEvent(
                        gcal_id=item["id"],
                        magister_uid=uid,
                        created=item.get("created", ""),
                        summary=item.get("summary", ""),
                    )
                )
        page_token = page.get("nextPageToken")
        if not page_token:
            return out


def find_duplicate_groups(
    calendar_id: str, state: object
) -> dict[str, list[GCalEvent]]:
    """Find groups of events that share the same Magister uid.

    This is a public test seam (ADR-001) for the duplicate-cleanup command.

    Args:
        calendar_id: The Google Calendar id to inspect.
        state: A StateStore instance used to identify which Google event id
            the state maps for each Magister uid. The keep candidate is the
            event the state maps, or when the state maps none, the event with
            the lexicographically smallest `created` timestamp (earliest-created).
            When two events have identical `created` values the one with the
            lexicographically smaller gcal_id is kept (stable tiebreaker).

    Returns:
        A dict mapping each Magister uid that has duplicates (two or more
        Google events) to the list of GCalEvent objects in that group.
        Groups with only one event are excluded. The keep candidate is not
        marked here; callers apply the keep rule themselves.
    """
    groups: dict[str, list[GCalEvent]] = defaultdict(list)
    for event in list_events_with_magister_uid(calendar_id):
        groups[event.magister_uid].append(event)  # type: ignore[index]
    return {uid: events for uid, events in groups.items() if len(events) > 1}


def keep_candidate(uid: str, group: list[GCalEvent], state: object) -> GCalEvent:
    """The event of a duplicate group to keep (Luca D-03).

    The one the state maps for uid; else the earliest `created`, ties broken by the smaller
    gcal_id. PRE: group is non-empty and every event carries uid.
    """
    row = state.get(uid)  # type: ignore[attr-defined]
    if row is not None:
        for event in group:
            if event.gcal_id == row.gcal_event_id:
                return event
    return min(group, key=lambda e: (e.created, e.gcal_id))
