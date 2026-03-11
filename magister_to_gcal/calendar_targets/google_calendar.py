from __future__ import annotations
import os.path
from typing import List, Tuple
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build, Resource
import hashlib
from typing import Optional

from googleapiclient.errors import HttpError

from magister_to_gcal.agenda_sources.base import AgendaEvent

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/calendar"]
CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"


def get_calendar_service() -> Resource:
    """
    Authenticates the user and returns a Google Calendar API service instance.
    The flow uses a local server to handle the OAuth2 callback.
    """
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first time.
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"'{CREDENTIALS_FILE}' not found in project root. "
                    "Please download OAuth Desktop credentials from Google Cloud Console."
                )

            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        # Save the credentials for the next run
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


def list_calendars() -> List[Tuple[str, str]]:
    """
    Returns a list of (calendar_id, summary) tuples for the authenticated user.
    """
    service = get_calendar_service()

    # Iterate through all pages of the calendar list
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
    Searches for a calendar with the exact matching summary.
    If found, returns its ID. If not, creates a new one and returns the new ID.
    """
    service = get_calendar_service()

    # Search for existing calendar
    page_token = None
    while True:
        calendar_list = service.calendarList().list(pageToken=page_token).execute()
        for entry in calendar_list.get("items", []):
            if entry.get("summary") == calendar_summary:
                return entry["id"]

        page_token = calendar_list.get("nextPageToken")
        if not page_token:
            break

    # Not found, create new calendar
    calendar_body = {"summary": calendar_summary, "timeZone": timezone}
    created_calendar = service.calendars().insert(body=calendar_body).execute()
    return created_calendar["id"]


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


def upsert_event(
    calendar_id: str, ev: AgendaEvent, existing_event_id: Optional[str]
) -> str:
    """
    Create or update an event. Returns the Google event id.
    We store the source uid in extendedProperties.private.uid for traceability.
    """
    service = get_calendar_service()

    body = {
        "summary": ev.title,
        "start": {"dateTime": ev.start.isoformat()},
        "end": {"dateTime": ev.end.isoformat()},
        "location": ev.location or "",
        "description": ev.description or "",
        "extendedProperties": {"private": {"uid": ev.uid}},
    }

    if existing_event_id:
        updated = (
            service.events()
            .update(
                calendarId=calendar_id,
                eventId=existing_event_id,
                body=body,
            )
            .execute()
        )
        return updated["id"]

    created = (
        service.events()
        .insert(
            calendarId=calendar_id,
            body=body,
        )
        .execute()
    )
    return created["id"]


def delete_event(calendar_id: str, event_id: str) -> None:
    service = get_calendar_service()
    try:
        service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
    except HttpError as e:
        # If it's already gone, ignore
        if getattr(e, "status_code", None) == 404:
            return
        raise
