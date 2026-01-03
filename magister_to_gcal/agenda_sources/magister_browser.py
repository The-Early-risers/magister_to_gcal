import hashlib
import json
import os
import time
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional
from zoneinfo import ZoneInfo

import win32crypt
from playwright.sync_api import sync_playwright, Page, Response

from magister_to_gcal.agenda_sources.base import AgendaEvent

AUTH_TOKEN_CACHE = "auth_token.bin"
AUTH_TOKEN_FILE = Path("auth_token.bin")

def _save_auth_header_windows(auth_value: str) -> None:
    """Encrypts and saves the Authorization header using Windows DPAPI."""
    encrypted = win32crypt.CryptProtectData(auth_value.encode("utf-8"), None, None, None, None, 0)
    AUTH_TOKEN_FILE.write_bytes(encrypted)

def _load_auth_header_windows() -> Optional[str]:
    """Decrypts and loads the Authorization header using Windows DPAPI."""
    if not AUTH_TOKEN_FILE.exists():
        return None
    try:
        encrypted = AUTH_TOKEN_FILE.read_bytes()
        _, decrypted = win32crypt.CryptUnprotectData(encrypted, None, None, None, 0)
        return decrypted.decode("utf-8")
    except Exception:
        return None


def _delete_cached_auth() -> None:
    """Deletes the cached auth token file."""
    try:
        AUTH_TOKEN_FILE.unlink(missing_ok=True)
    except Exception:
        pass



class MagisterBrowserSource:
    def __init__(
            self,
            base_url: str,
            person_id: int,
            storage_state_path: str = "storage_state.json",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.person_id = person_id
        self.storage_state_path = storage_state_path
        self.timezone = ZoneInfo("Europe/Amsterdam")

        if not os.path.exists(self.storage_state_path):
            raise FileNotFoundError(
                f"Storage state file '{self.storage_state_path}' not found. "
                "Call login_interactive() first."
            )

    # ... existing login_interactive ...

    def open_authenticated_page(self, playwright_context=None) -> Page:
        """
        Opens a browser context using the saved storage state.
        If playwright_context is provided, uses it; otherwise starts a new one (not recommended for cleanup).
        """
        if not os.path.exists(self.storage_state_path):
            raise FileNotFoundError(
                f"Storage state file '{self.storage_state_path}' not found. "
                "Call login_interactive() first."
            )

        p = playwright_context or sync_playwright().start()
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=self.storage_state_path)
        page = context.new_page()
        page.goto(self.base_url)
        return page

    def capture_afspraken_headers(self, out_path: str = "afspraken_headers.json", headed: bool = True, timeout_seconds: int = 120) -> None:
        """
        Intercepts an outgoing 'afspraken' API request and saves sanitized headers to JSON.
        Used to debug 403 Forbidden errors by identifying required header patterns.
        """
        captured = {"found": False}

        def handle_request(request):
            url = request.url
            if "/api/personen/" in url and "/afspraken?" in url:
                headers = dict(request.headers)
                
                # Check for sensitive headers without saving them
                auth_present = any(k.lower() == "authorization" for k in headers.keys())
                
                # Remove sensitive values
                sanitized_headers = {
                    k: v for k, v in headers.items() 
                    if k.lower() not in ["cookie", "authorization"]
                }

                result = {
                    "url": url,
                    "headers": sanitized_headers,
                    "authorization_present": auth_present
                }

                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(result, f, indent=2)
                
                print(f"✅ Captured afspraken headers from: {url}")
                captured["found"] = True

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not headed)
            context = browser.new_context(storage_state=self.storage_state_path)
            page = context.new_page()
            
            page.on("request", handle_request)
            
            print(f"Navigating to {self.base_url}...")
            page.goto(self.base_url)

            if headed:
                print("\n>>> INSTRUCTIONS <<<")
                print("1. Click into the Agenda view.")
                print("2. Switch to week view.")
                print("3. Click Next/Previous week to trigger loading.")
                print(f"Waiting up to {timeout_seconds} seconds...")

            start_time = time.time()
            while not captured["found"] and (time.time() - start_time) < timeout_seconds:
                page.wait_for_timeout(500)

            browser.close()

        if not captured["found"]:
            raise RuntimeError(
                f"Timed out after {timeout_seconds}s without capturing an 'afspraken' request."
            )

    def fetch_events(self, date_from: date, date_to: date, headed: bool = False) -> List[AgendaEvent]:
        """
        Public entry point. Tries cached token, then automated capture, then interactive fallback.
        """
        try:
            return self._fetch_events_once(date_from, date_to, headed=headed)
        except Exception as e:
            if headed:
                raise e
            print(f"Automated sync failed ({e}). Retrying with interactive browser...")
            return self._fetch_events_once(date_from, date_to, headed=True)

    def _fetch_events_once(self, date_from: date, date_to: date, headed: bool) -> List[AgendaEvent]:
        """Internal logic to fetch events with DPAPI caching support."""
        if not os.path.exists(self.storage_state_path):
            raise FileNotFoundError(f"Missing '{self.storage_state_path}'. Run login_interactive() first.")

        api_url = (
            f"{self.base_url}/api/personen/{self.person_id}/afspraken"
            f"?status=1&van={date_from.isoformat()}&tot={date_to.isoformat()}"
        )

        # 1. Try cached token first (if not in a forced headed/interactive run)
        cached_token = _load_auth_header_windows()
        if cached_token and not headed:
            events = self._try_api_call(api_url, cached_token)
            if events is not None:
                return events
            # If we're here, cached token failed
            if os.path.exists(AUTH_TOKEN_CACHE):
                os.remove(AUTH_TOKEN_CACHE)

        # 2. Capture fresh token via Browser
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not headed)
            context = browser.new_context(storage_state=self.storage_state_path)
            page = context.new_page()

            captured = {"token": None}
            def handle_request(request):
                if "/api/personen/" in request.url and "/afspraken?" in request.url:
                    auth = request.headers.get("authorization")
                    if auth: captured["token"] = auth
            page.on("request", handle_request)

            page.goto(f"{self.base_url}/magister/")
            if headed:
                print("\n>>> INTERACTIVE SESSION REQUIRED <<<")
                print("1. Please log in if prompted. \n2. Click 'Agenda' to trigger load.")
            else:
                try:
                    for route in ["/magister/#/agenda", "/magister/#/rooster"]:
                        page.goto(f"{self.base_url}{route}")
                        page.wait_for_timeout(2000)
                        if captured["token"]: break
                except Exception: pass

            start_time = time.time()
            timeout = 60 if headed else 15
            while not captured["token"] and (time.time() - start_time) < timeout:
                page.wait_for_timeout(500)

            if not captured["token"]:
                browser.close()
                raise RuntimeError("Could not capture Authorization token.")

            # Cache the successful token for next time
            _save_auth_header_windows(captured["token"])
            
            events = self._try_api_call(api_url, captured["token"], context_request=context.request)
            browser.close()
            
            if events is None:
                raise RuntimeError("API request failed even with fresh token.")
            return events

    def _try_api_call(self, url: str, token: str, context_request=None) -> Optional[List[AgendaEvent]]:
        """Helper to make the API call and handle 401/403 errors."""
        headers = {
            "Authorization": token,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.base_url}/magister/"
        }
        
        # If we have an active browser context request, use it; else use standalone requests/playwright logic
        if context_request:
            response = context_request.get(url, headers=headers)
        else:
            # Standalone check (one-off)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                resp = browser.new_context().request.get(url, headers=headers)
                ok, status, text = resp.ok, resp.status, resp.text()
                json_data = resp.json() if ok else None
                browser.close()
                if not ok:
                    if "OngeldigeSessieStatus" in text or status in [401, 403]:
                        return None
                    raise RuntimeError(f"API Error {status}")
                return [self._map_item_to_event(i) for i in (json_data.get("Items", []) if isinstance(json_data, dict) else json_data) if self._map_item_to_event(i)]

        if not response.ok:
            if "OngeldigeSessieStatus" in response.text() or response.status in [401, 403]:
                return None
            return None
            
        data = response.json()
        items = data.get("Items", []) if isinstance(data, dict) else data
        return [self._map_item_to_event(i) for i in items if self._map_item_to_event(i)]

    def _get_authorization_header(self, page: Page, timeout_seconds: int = 60) -> str:
        """
        Intercepts network traffic to capture the 'Authorization' header.
        """
        captured = {"token": None}

        def handle_request(request):
            if "/api/personen/" in request.url and "/afspraken?" in request.url:
                auth = request.headers.get("authorization")
                if auth:
                    captured["token"] = auth

        page.on("request", handle_request)

        start_time = time.time()
        while not captured["token"] and (time.time() - start_time) < timeout_seconds:
            page.wait_for_timeout(500)

        if not captured["token"]:
            raise RuntimeError(
                f"Failed to capture Authorization header within {timeout_seconds}s. "
                "Ensure you navigated to the Agenda/Week view in the opened browser."
            )

        return captured["token"]
    def _map_item_to_event(self, item: dict) -> AgendaEvent:
        """
        Maps a raw Magister API item to an AgendaEvent object with a rich description.
        """
        # 1. Determine UID
        uid = str(item.get("Id") or item.get("AfspraakId"))
        if not uid or uid == "None":
            raw_id = f"{item.get('Start')}{item.get('Einde')}{item.get('Omschrijving')}"
            uid = hashlib.md5(raw_id.encode()).hexdigest()

        # 2. Determine Title (Best short label)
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

        # 3. Parse Datetimes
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
        
        # Helper to extract names from list of objects (e.g. Docenten, Vakken, Groepen)
        def get_names(key):
            val = item.get(key)
            if not val: return None
            if isinstance(val, list):
                return ", ".join(str(i.get("Naam") or i.get("Docentcode") or i) for i in val)
            return str(val)

        teachers = get_names("Docenten")
        groups = get_names("Groepen")
        subjects = get_names("Vakken")

        # 5. Build Multi-line Description
        desc_parts = []
        # Header line
        header = f"{subjects or 'Les'} | {teachers or '?'}"
        if groups: header += f" | {groups}"
        if location: header += f" | {location}"
        desc_parts.append(header)
        desc_parts.append("-" * len(header))

        # Content/Homework
        content = item.get("Inhoud") or item.get("Aantekening") or item.get("Notitie")
        if content:
            desc_parts.append(f"\n{content}")

        # Compact JSON dump (removing noisy binary/HTML fields)
        clean_item = {k: v for k, v in item.items() if not isinstance(v, str) or len(v) < 1000}
        desc_parts.append("\n---\nFull Data:")
        desc_parts.append(json.dumps(clean_item, indent=2, ensure_ascii=False))

        return AgendaEvent(
            uid=uid,
            title=title,
            start=start,
            end=end,
            location=str(location) if location else None,
            description="\n".join(desc_parts)
        )

    def _parse_dt(self, value: str) -> Optional[datetime]:
        """
        Parses an ISO datetime string into a timezone-aware datetime object.
        Forces conversion to Europe/Amsterdam.
        """
        if not value:
            return None
        try:
            # Handle 'Z' suffix for UTC if present
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))

            if dt.tzinfo is None:
                # If naive, assume it's already in the target timezone
                dt = dt.replace(tzinfo=self.timezone)
            else:
                # If aware (e.g. UTC), convert it to the target timezone
                dt = dt.astimezone(self.timezone)

            return dt
        except (ValueError, TypeError):
            return None