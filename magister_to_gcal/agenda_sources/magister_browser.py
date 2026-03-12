import hashlib
import json
import os
import time
from datetime import date, datetime
from typing import List, Optional
from zoneinfo import ZoneInfo

from playwright.sync_api import Page, sync_playwright

from magister_to_gcal.agenda_sources.base import AgendaEvent


class MagisterBrowserSource:
    """
    Fetches agenda events from Magister using Playwright browser automation.

    Authentication is fully automatic: if the persisted session
    (storage_state.json) is missing or expired, the three-field Magister login
    form is filled using credentials supplied at construction time.

    NOTE: The CSS selectors in _login() target the Magister login form as of
    early 2026. If Magister changes their login UI, update the selectors there.
    """

    def __init__(
        self,
        base_url: str,
        person_id: int,
        school: str,
        username: str,
        password: str,
        storage_state_path: str = "storage_state.json",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.person_id = person_id
        self.school = school
        self.username = username
        self.password = password
        self.storage_state_path = storage_state_path
        self.timezone = ZoneInfo("Europe/Amsterdam")

    def fetch_events(self, date_from: date, date_to: date) -> List[AgendaEvent]:
        """
        Fetches events for the given date range.

        Loads the persisted Playwright session if available. If the session is
        absent or expired the login form is filled automatically using the
        credentials provided at construction time. The updated session is saved
        to storage_state_path after every successful run.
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

            def handle_request(request: object) -> None:
                url = getattr(request, "url", "")
                if "/api/personen/" in url and "/afspraken?" in url:
                    auth = request.headers.get("authorization")  # type: ignore[union-attr]
                    if auth:
                        captured["token"] = auth

            page.on("request", handle_request)

            page.goto(f"{self.base_url}/magister/")

            if self._is_login_page(page):
                self._login(page)
                # Persist session immediately after login
                context.storage_state(path=self.storage_state_path)

            # Navigate to the agenda view to trigger the API request
            for route in ["/magister/#/agenda", "/magister/#/rooster"]:
                page.goto(f"{self.base_url}{route}")
                page.wait_for_timeout(2000)
                if captured["token"]:
                    break

            deadline = time.time() + 15
            while not captured["token"] and time.time() < deadline:
                page.wait_for_timeout(500)

            # Always persist the latest session state
            context.storage_state(path=self.storage_state_path)

            if not captured["token"]:
                browser.close()
                raise RuntimeError(
                    "Could not capture Authorization token after navigation. "
                    "Check that MAGISTER_USERNAME/PASSWORD are correct and that "
                    "the login selectors in _login() still match the Magister UI."
                )

            events = self._try_api_call(api_url, captured["token"], context.request)
            browser.close()

            if events is None:
                raise RuntimeError("API call failed even with a fresh token.")

            return events

    def _is_login_page(self, page: Page) -> bool:
        """Returns True if the current page shows a Magister login form."""
        return page.locator("input[type='password']").count() > 0

    def _login(self, page: Page) -> None:
        """
        Fills the three-field Magister login form (school, username, password)
        and submits it.

        Selectors target the Magister login page as of early 2026. If the login
        UI changes, update the selectors below.
        """
        # School name autocomplete — type the name and wait for the suggestion
        school_field = page.locator(
            "input[placeholder*='school' i], "
            "input[id*='school' i], "
            "input[name*='school' i], "
            "[data-id='schoolname']"
        ).first
        school_field.fill(self.school)
        # Allow the autocomplete dropdown to populate
        page.wait_for_timeout(1500)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.wait_for_timeout(500)

        # Username and password fields
        page.locator("input[name='username'], input[autocomplete='username']").fill(
            self.username
        )
        page.locator("input[type='password']").fill(self.password)
        page.locator("button[type='submit'], input[type='submit']").click()

        # Wait for navigation to the authenticated app
        page.wait_for_load_state("networkidle", timeout=30_000)

    def _try_api_call(
        self, url: str, token: str, context_request: object
    ) -> Optional[List[AgendaEvent]]:
        """Makes an authenticated API call and returns parsed AgendaEvent objects."""
        headers = {
            "Authorization": token,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.base_url}/magister/",
        }
        response = context_request.get(url, headers=headers)  # type: ignore[union-attr]

        if not response.ok:
            return None

        data = response.json()
        items = data.get("Items", []) if isinstance(data, dict) else data
        return [
            ev for item in items if (ev := self._map_item_to_event(item)) is not None
        ]

    def _map_item_to_event(self, item: dict) -> Optional[AgendaEvent]:
        """
        Maps a raw Magister API item to an AgendaEvent object with a rich
        description.
        """
        # 1. Determine UID
        uid = str(item.get("Id") or item.get("AfspraakId"))
        if not uid or uid == "None":
            raw_id = f"{item.get('Start')}{item.get('Einde')}{item.get('Omschrijving')}"
            uid = hashlib.md5(raw_id.encode()).hexdigest()

        # 2. Determine Title (best short label)
        title = "Afspraak"
        for key in ["Omschrijving", "Titel", "Vakken", "Vak"]:
            val = item.get(key)
            if val:
                if isinstance(val, list):
                    names = [str(i.get("Naam", i)) for i in val if i]
                    title = ", ".join(names) if names else str(val)
                else:
                    title = str(val)
                break

        # 3. Parse datetimes
        start = None
        for key in ["Start", "Begin", "Van", "StartDatumTijd", "BeginDatumTijd"]:
            if item.get(key):
                start = self._parse_dt(item[key])
                break

        end = None
        for key in ["Einde", "Eind", "Tot", "EindDatumTijd", "EindeDatumTijd"]:
            if item.get(key):
                end = self._parse_dt(item[key])
                break

        if not start or not end:
            raise RuntimeError(f"Could not determine start/end for item: {item}")

        # 4. Extract rich metadata for description
        location = item.get("Lokatie") or item.get("Locatie") or item.get("Lokaal")

        def get_names(key: str) -> Optional[str]:
            val = item.get(key)
            if not val:
                return None
            if isinstance(val, list):
                return ", ".join(
                    str(i.get("Naam") or i.get("Docentcode") or i) for i in val
                )
            return str(val)

        teachers = get_names("Docenten")
        groups = get_names("Groepen")
        subjects = get_names("Vakken")

        # 5. Build multi-line description
        desc_parts = []
        header = f"{subjects or 'Les'} | {teachers or '?'}"
        if groups:
            header += f" | {groups}"
        if location:
            header += f" | {location}"
        desc_parts.append(header)
        desc_parts.append("-" * len(header))

        content = item.get("Inhoud") or item.get("Aantekening") or item.get("Notitie")
        if content:
            desc_parts.append(f"\n{content}")

        clean_item = {
            k: v for k, v in item.items() if not isinstance(v, str) or len(v) < 1000
        }
        desc_parts.append("\n---\nFull Data:")
        desc_parts.append(json.dumps(clean_item, indent=2, ensure_ascii=False))

        return AgendaEvent(
            uid=uid,
            title=title,
            start=start,
            end=end,
            location=str(location) if location else None,
            description="\n".join(desc_parts),
        )

    def _parse_dt(self, value: str) -> Optional[datetime]:
        """
        Parses an ISO datetime string into a timezone-aware datetime in
        Europe/Amsterdam.
        """
        if not value:
            return None
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=self.timezone)
            else:
                dt = dt.astimezone(self.timezone)

            return dt
        except (ValueError, TypeError):
            return None
