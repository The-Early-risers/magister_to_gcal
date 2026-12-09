# WHAT:    The Magister agenda source: logs in with Playwright, captures the API token, fetches
#          the afspraken for a date range and maps each item to an AgendaEvent.
# WHY:     Magister has no ICS feed (DESIGN.md §2). Mapping lives here so the sync and the
#          calendar never see a raw Magister dict (DESIGN.md §3). Titles and descriptions read
#          like a timetable (brief item 5): subject name with a Cancelled/Homework/Test prefix,
#          plain-text description, no raw JSON dump.
# ASSUMES: The login selectors match accounts.magister.net as of 2026-12 (passkey page with a
#          'Inloggen met wachtwoord' button; the older direct password page also works). The afspraken API
#          returns {"Items": [...]} with the fields named in the brief. Status 4/5 = cancelled;
#          InfoType 1 = homework, 2-5 = a test (Luca D-08; an assumption, see FAILS below).
# BREAKS:  main.py and the sync read fetch_events' (events, skipped). Changing the title or
#          description changes the event hash, so the next run updates every event once.

from __future__ import annotations

import hashlib
import html
import os
import re
import time
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Optional
from zoneinfo import ZoneInfo

from playwright.sync_api import Page, sync_playwright

from magister_to_gcal.agenda_sources.base import AgendaEvent

# FAILS: if Magister's code values differ from these, a lesson is shown without its marker;
# it is never skipped or deleted, because these only choose a title prefix.
CANCELLED_STATUSES = {4, 5}
HOMEWORK_INFO_TYPES = {1}
TEST_INFO_TYPES = {2, 3, 4, 5}


class _TextExtractor(HTMLParser):
    """HTML to plain text: tags dropped, <br> and block ends become line breaks."""

    _BREAKS = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._BREAKS and tag != "br":
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(value: str) -> str:
    """Plain text from Magister's lesson HTML, in the canonical form (Luca D-09).

    Tags removed, entities decoded (&nbsp; becomes a space), <br> and paragraph ends
    become line breaks, trailing spaces trimmed per line, no run of more than one blank
    line, and the whole stripped.
    """
    parser = _TextExtractor()
    parser.feed(value)
    parser.close()
    text = html.unescape("".join(parser.parts)).replace("\xa0", " ")
    # DECISION: a leftover "<" or ">" in the text (an unclosed tag the parser kept as data)
    # is removed too: the description must never carry markup (criterion 11).
    text = text.replace("<", "").replace(">", "")
    lines = [line.rstrip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _names(value: object, *keys: str) -> list[str]:
    """Names from a Magister list of dicts ([{"Naam": ...}]); [] for anything else."""
    if not isinstance(value, list):
        return []
    out = []
    for entry in value:
        if isinstance(entry, dict):
            name = next((entry[k] for k in keys if entry.get(k)), None)
            if name:
                out.append(str(name))
        elif entry:
            out.append(str(entry))
    return out


class MagisterBrowserSource:
    """Fetches agenda events from Magister using Playwright browser automation.

    Authentication is fully automatic: if the persisted session
    (storage_state.json) is missing or expired, the two-step Magister login
    form is filled using credentials supplied at construction time.
    """

    def __init__(
        self,
        base_url: str,
        person_id: int,
        school: str,
        username: str,
        password: str,
        storage_state_path: str = "storage_state.json",
        timezone: str = "Europe/Amsterdam",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.person_id = person_id
        self.school = school
        self.username = username
        self.password = password
        self.storage_state_path = storage_state_path
        # DECISION: the timezone comes from TIMEZONE via main.py (brief), not hard-coded.
        self.timezone = ZoneInfo(timezone)
        # The captured API token, so main.py can redact it from an error (Luca D-06).
        self.captured_token: Optional[str] = None

    def fetch_events(
        self, date_from: date, date_to: date
    ) -> tuple[list[AgendaEvent], int]:
        """Fetch events for the given date range.

        Args:
            date_from: First day of the fetch window (inclusive), local date.
            date_to: Last day of the fetch window (exclusive), local date.
                     Corresponds to today + 14 days in normal operation.

        Returns:
            A tuple of (events, skipped_count) where events is the list of
            successfully mapped AgendaEvent objects and skipped_count is the
            number of API items that could not be mapped due to unparsable
            start or end. Cancelled lessons (Status 4 or 5) are included in
            events, not skipped.
        """
        api_url = (
            f"{self.base_url}/api/personen/{self.person_id}/afspraken"
            f"?status=1&van={date_from.isoformat()}&tot={date_to.isoformat()}"
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            storage_kwargs: dict = {}
            if os.path.exists(self.storage_state_path):
                storage_kwargs["storage_state"] = self.storage_state_path

            context = browser.new_context(**storage_kwargs)
            page = context.new_page()

            captured: dict = {"token": None}
            api_prefix = f"{self.base_url}/api/"

            # DECISION: take the token from the first call the app makes to its own API, not
            # only from its afspraken call. Since 2026-12 Magister's new agenda fetches
            # afspraken without an Authorization header, while its other calls still send
            # one; the afspraken API itself still accepts that token (probed 2026-12-09:
            # 200, items returned). Other hosts (attendance., opp., calendar.magister.net)
            # are ignored: their tokens are for other APIs.
            def handle_request(request: object) -> None:
                url = getattr(request, "url", "")
                if captured["token"] or not url.startswith(api_prefix):
                    return
                auth = request.headers.get("authorization")  # type: ignore[union-attr]
                if auth:
                    captured["token"] = auth

            page.on("request", handle_request)

            page.goto(f"{self.base_url}/magister/")

            # DECISION: wait for one of the two outcomes instead of checking once. goto()
            # returns before Magister's redirect to accounts.magister.net has always finished,
            # so a single check could see neither the login form nor the app, skip the login
            # and then wait in vain for a token (intermittent, seen live 2026-12-09).
            # FAILS: after 15 s with neither, falls through; the token wait below then raises.
            deadline = time.time() + 15
            while (
                not captured["token"]
                and not self._is_login_page(page)
                and time.time() < deadline
            ):
                page.wait_for_timeout(500)

            if not captured["token"] and self._is_login_page(page):
                self._login(page)
                # Persist session immediately after login
                context.storage_state(path=self.storage_state_path)

            # The app's start page calls the API straight away; give it up to 15 s.
            deadline = time.time() + 15
            while not captured["token"] and time.time() < deadline:
                page.wait_for_timeout(500)

            # Fallback: visit the agenda views, which call the API too.
            if not captured["token"]:
                for route in ["/magister/#/agenda", "/magister/#/rooster"]:
                    page.goto(f"{self.base_url}{route}")
                    page.wait_for_timeout(5000)
                    if captured["token"]:
                        break

            # Always persist the latest session state
            context.storage_state(path=self.storage_state_path)

            if not captured["token"]:
                browser.close()
                raise RuntimeError(
                    "Could not capture an Authorization token from the Magister app's API "
                    "calls. Check that MAGISTER_USERNAME/PASSWORD are correct and that "
                    "the login selectors in _login() still match the Magister UI."
                )

            self.captured_token = captured["token"]
            try:
                return self._try_api_call(api_url, captured["token"], context.request)
            finally:
                browser.close()

    def _is_login_page(self, page: Page) -> bool:
        """Returns True if the current page shows a Magister login form.

        The Magister login flow (as of 2026) is hosted on accounts.magister.net
        and starts with a username-only step — no password field on page 1.
        Checking for the username field is the reliable signal.
        """
        return page.locator("#username").count() > 0

    def _login(self, page: Page) -> None:
        """
        Completes the Magister login flow on accounts.magister.net.

        Step 1: Enter username, click #username_submit.
        Step 2: Magister shows either the password field (until 2026-12) or a passkey choice
                with a separate "Inloggen met wachtwoord" button (seen 2026-12-09). Click that
                button when it is there, then wait for #password.
        Step 3: Enter password, click #password_submit, wait for the redirect to the app.

        PRE:  page shows the username step (_is_login_page returned True).
        FAILS: raises playwright TimeoutError if neither the password field nor the button
               appears within 15 s, or the redirect does not happen within 30 s. main() turns
               that into a failed run report.
        """
        page.locator("#username").fill(self.username)
        page.locator("#username_submit").click()

        # DECISION: wait for whichever of the two pages appears, rather than always clicking the
        # button — the old page (password field straight away) keeps working. Role + exact name
        # because "Inloggen met wachtwoordsleutel" (passkey) also starts with the same words;
        # a CSS :text-is() selector list did not match on the live page (probe 2026-12-09).
        password = page.locator("#password")
        password_button = page.get_by_role(
            "button", name="Inloggen met wachtwoord", exact=True
        )
        password.or_(password_button).first.wait_for(state="visible", timeout=15_000)
        if not password.is_visible():
            password_button.click()
        password.wait_for(state="visible", timeout=15_000)

        password.fill(self.password)
        page.locator("#password_submit").click()
        page.wait_for_url(f"{self.base_url}/**", timeout=30_000)

    def _try_api_call(
        self, url: str, token: str, context_request: object
    ) -> tuple[list[AgendaEvent], int]:
        """Call the afspraken API and map its items.

        POST: (events, skipped). FAILS: raises RuntimeError on a non-2xx answer (an API-level
        failure, which fails the run); an unmappable item is counted, not raised (Kai K-01).
        """
        headers = {
            "Authorization": token,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.base_url}/magister/",
        }
        response = context_request.get(url, headers=headers)  # type: ignore[union-attr]
        if not response.ok:
            raise RuntimeError(
                f"Magister API answered {response.status} for the agenda request."
            )

        data = response.json()
        items = data.get("Items", []) if isinstance(data, dict) else data
        events: list[AgendaEvent] = []
        skipped = 0
        for item in items:
            ev = self.map_item_to_event(item) if isinstance(item, dict) else None
            if ev is None:
                skipped += 1
            else:
                events.append(ev)
        return events, skipped

    def map_item_to_event(self, item: dict) -> Optional[AgendaEvent]:
        """Map a single raw Magister API item to an AgendaEvent.

        This is a public test seam (ADR-001). Called by fetch_events for each
        item in the API response.

        Args:
            item: A single dict from the Magister afspraken API Items array.
                  Expected fields: Id, Start (UTC ISO-8601 ending in Z), Einde,
                  Vakken (list of {Naam}), Docenten (list of {Naam}),
                  Lokalen (list of {Naam}), Status (int), InfoType (int),
                  Inhoud (HTML string or None), Omschrijving (string).

        Returns:
            An AgendaEvent with:
            - uid: str(item['Id'])
            - title: subject name with Cancelled/Homework/Test prefix as
              applicable (see ADR-005 prefix rules)
            - start/end: converted from UTC to TIMEZONE
            - description: plain text (subject, teachers, room, then Inhoud
              as text with HTML stripped)
            Returns None when Start or Einde cannot be parsed; the caller
            increments the skipped counter.
        """
        # PRE: self.timezone is set; nothing else on self is read (tests build the source
        # without __init__).
        start = self._parse_dt(item.get("Start"))
        end = self._parse_dt(item.get("Einde"))
        if start is None or end is None:
            return None

        uid = item.get("Id")
        if uid in (None, ""):
            # FAILS: no Id: a content hash stands in, so an edit to the lesson reads as a
            # delete and a create. Kept from the old mapping; Magister items carry an Id.
            raw = f"{item.get('Start')}{item.get('Einde')}{item.get('Omschrijving')}"
            uid = hashlib.md5(raw.encode()).hexdigest()

        subjects = _names(item.get("Vakken"), "Naam")
        subject = (
            subjects[0] if subjects else str(item.get("Omschrijving") or "").strip()
        )
        subject = subject or "Lesson"

        prefix = ""
        if item.get("Status") in CANCELLED_STATUSES:
            prefix += "Cancelled: "
        if item.get("InfoType") in HOMEWORK_INFO_TYPES:
            prefix += "Homework: "
        elif item.get("InfoType") in TEST_INFO_TYPES:
            prefix += "Test: "

        teachers = _names(item.get("Docenten"), "Naam", "Docentcode")
        rooms = _names(item.get("Lokalen"), "Naam")
        room = ", ".join(rooms) if rooms else str(item.get("Lokatie") or "").strip()

        lines = [subject]
        if teachers:
            lines.append(", ".join(teachers))
        if room:
            lines.append(room)
        content = html_to_text(item["Inhoud"]) if item.get("Inhoud") else ""
        description = "\n".join(lines)
        if content:
            description += "\n\n" + content

        return AgendaEvent(
            uid=str(uid),
            title=prefix + subject,
            start=start,
            end=end,
            location=room or None,
            description=description.strip(),
        )

    def _parse_dt(self, value: object) -> Optional[datetime]:
        """An ISO-8601 string as an aware datetime in self.timezone; None if unparsable."""
        if not isinstance(value, str) or not value:
            return None
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=self.timezone)
        return dt.astimezone(self.timezone)
