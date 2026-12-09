# WHAT:    Tests for MagisterBrowserSource's automatic login and session handling.
# WHY:     The login broke twice when Magister changed its page (2026-03, 2026-12); these pin
#          the flow against both page versions.
# ASSUMES: Fully mocked: no browser, no network.
# BREAKS:  Nothing; tests only.
"""
Tests for MagisterBrowserSource automatic login flow.

All tests are fully mocked — no browser is opened, no network calls are made.
"""

import itertools
from datetime import date
from unittest.mock import MagicMock, patch
import pytest

from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource


@pytest.fixture
def source():
    """A MagisterBrowserSource instance with dummy credentials."""
    return MagisterBrowserSource(
        base_url="https://dummy.magister.net",
        person_id=999,
        school="Test School",
        username="testuser",
        password="testpass",
        storage_state_path="/tmp/test_storage.json",
    )


def _make_mock_playwright(
    is_login_page: bool = False,
    token: str = "Bearer tok123",
    request_url: str = "https://dummy.magister.net/api/personen/999/afspraken?x=y",
):
    """
    Returns a (playwright_cm, mock_page, mock_context, mock_browser) tuple
    with enough mocking for fetch_events to complete without a real browser.
    """
    mock_page = MagicMock()
    mock_page.locator.return_value.count.return_value = 1 if is_login_page else 0

    # Simulate the request handler capturing a token by calling the handler
    # when page.on("request", handler) is registered.
    def fake_on(event, handler):
        if event == "request" and token:
            # Simulate one matching request event
            fake_request = MagicMock()
            fake_request.url = request_url
            fake_request.headers = {"authorization": token}
            handler(fake_request)

    mock_page.on.side_effect = fake_on

    # API response
    mock_response = MagicMock()
    mock_response.ok = True
    mock_response.json.return_value = {"Items": []}

    mock_context = MagicMock()
    mock_context.request.get.return_value = mock_response
    mock_context.new_page.return_value = mock_page

    mock_browser = MagicMock()
    mock_browser.new_context.return_value = mock_context

    mock_p = MagicMock()
    mock_p.chromium.launch.return_value = mock_browser

    mock_playwright_cm = MagicMock()
    mock_playwright_cm.__enter__ = MagicMock(return_value=mock_p)
    mock_playwright_cm.__exit__ = MagicMock(return_value=False)

    return mock_playwright_cm, mock_page, mock_context, mock_browser


class TestIsLoginPage:
    def test_returns_true_when_username_field_present(self, source):
        page = MagicMock()
        page.locator.return_value.count.return_value = 1
        assert source._is_login_page(page) is True

    def test_returns_false_when_no_username_field(self, source):
        page = MagicMock()
        page.locator.return_value.count.return_value = 0
        assert source._is_login_page(page) is False


class TestLogin:
    """_login against both versions of the Magister login page (mocked page, no browser)."""

    def _page(self, password_visible_at_first):
        page = MagicMock()
        locators = {
            sel: MagicMock(name=sel)
            for sel in (
                "#username",
                "#username_submit",
                "#password",
                "#password_submit",
            )
        }
        page.locator.side_effect = lambda sel: locators[sel]
        button = MagicMock(name="password button")
        page.get_by_role.return_value = button
        locators["#password"].is_visible.return_value = password_visible_at_first
        return page, locators, button

    def _assert_logged_in(self, source, page, locators):
        locators["#username"].fill.assert_called_once_with("testuser")
        locators["#username_submit"].click.assert_called_once()
        locators["#password"].wait_for.assert_called_once_with(
            state="visible", timeout=15_000
        )
        locators["#password"].fill.assert_called_once_with("testpass")
        locators["#password_submit"].click.assert_called_once()
        page.wait_for_url.assert_called_once_with(
            f"{source.base_url}/**", timeout=30_000
        )

    def test_passkey_page_clicks_the_password_button(self, source):
        """2026-12 page: passkey first, the password behind 'Inloggen met wachtwoord'."""
        page, locators, button = self._page(password_visible_at_first=False)
        source._login(page)
        page.get_by_role.assert_called_once_with(
            "button", name="Inloggen met wachtwoord", exact=True
        )
        button.click.assert_called_once()
        self._assert_logged_in(source, page, locators)

    def test_direct_password_page_still_works(self, source):
        """Older page: the password field appears straight after the username."""
        page, locators, button = self._page(password_visible_at_first=True)
        source._login(page)
        button.click.assert_not_called()
        self._assert_logged_in(source, page, locators)


class TestFetchEvents:
    def test_no_login_when_session_exists(self, source, tmp_path):
        """When storage_state.json exists and session is valid, _login is not called."""
        state_path = tmp_path / "storage_state.json"
        state_path.write_text("{}")
        source_with_path = MagisterBrowserSource(
            base_url="https://dummy.magister.net",
            person_id=999,
            school="Test School",
            username="testuser",
            password="testpass",
            storage_state_path=str(state_path),
        )

        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=False
        )

        with (
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
                return_value=mock_playwright_cm,
            ),
            patch.object(source_with_path, "_login") as mock_login,
        ):
            from datetime import date

            events, skipped = source_with_path.fetch_events(
                date(2026, 1, 1), date(2026, 1, 14)
            )

        mock_login.assert_not_called()
        assert events == []

    def test_login_triggered_when_login_page_detected(self, source, tmp_path):
        """When the navigated page is a login page, _login() is called; the app's first
        authenticated API call after the login provides the token."""
        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=True, token=""
        )
        mock_page.locator.return_value = MagicMock(
            count=MagicMock(return_value=1),
            first=MagicMock(),
        )
        handlers = {}
        mock_page.on.side_effect = lambda event, handler: handlers.setdefault(
            event, handler
        )

        def fake_login(page):
            request = MagicMock()
            request.url = "https://dummy.magister.net/api/account"
            request.headers = {"authorization": "Bearer after-login"}
            handlers["request"](request)

        with (
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
                return_value=mock_playwright_cm,
            ),
            patch.object(source, "_login", side_effect=fake_login) as mock_login,
        ):
            source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        mock_login.assert_called_once_with(mock_page)
        assert source.captured_token == "Bearer after-login"

    def test_session_saved_after_successful_fetch(self, source, tmp_path):
        """storage_state is saved to disk after a successful fetch."""
        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=False
        )

        with patch(
            "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
            return_value=mock_playwright_cm,
        ):
            from datetime import date

            source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        # context.storage_state must be called with the configured path
        mock_context.storage_state.assert_called_with(path=source.storage_state_path)

    def test_raises_when_no_token_captured(self, source):
        """fetch_events raises RuntimeError if no auth token is intercepted."""
        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=False, token=""
        )
        # Ensure the wait loop ends quickly
        mock_page.wait_for_timeout = MagicMock()

        with (
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
                return_value=mock_playwright_cm,
            ),
            patch("magister_to_gcal.agenda_sources.magister_browser.time") as mock_time,
        ):
            # time.time() jumps 100 s per call, so every wait loop exits at once
            mock_time.time.side_effect = itertools.count(0, 100)

            from datetime import date

            with pytest.raises(
                RuntimeError, match="Could not capture an Authorization token"
            ):
                source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

    def test_returns_events_from_api_response(self, source):
        """fetch_events returns AgendaEvent objects from the API JSON."""
        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=False
        )

        api_item = {
            "Id": 42,
            "Start": "2026-01-05T08:30:00Z",
            "Einde": "2026-01-05T09:15:00Z",
            "Omschrijving": "Wiskunde",
        }
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Items": [api_item]}
        mock_context.request.get.return_value = mock_response

        with patch(
            "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
            return_value=mock_playwright_cm,
        ):
            from datetime import date

            events, skipped = source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        assert len(events) == 1
        assert events[0].uid == "42"
        assert events[0].title == "Wiskunde"


class TestTokenCapture:
    """Since 2026-12 the new agenda's afspraken call has no token; others still do."""

    def _fetch(self, source, tmp_path, url):
        source.storage_state_path = str(tmp_path / "state.json")
        cm, _, context, _ = _make_mock_playwright(request_url=url)
        clock = iter(
            range(0, 10_000, 5)
        )  # each time.time() call moves 5 s: no real wait
        with (
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
                return_value=cm,
            ),
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.time.time",
                side_effect=lambda: next(clock),
            ),
        ):
            try:
                source.fetch_events(date(2026, 1, 5), date(2026, 1, 19))
            except RuntimeError as exc:
                return None, str(exc), context
        return source.captured_token, None, context

    def test_token_from_any_app_api_call_is_used(self, source, tmp_path):
        token, error, context = self._fetch(
            source, tmp_path, "https://dummy.magister.net/api/personen/999/kinderen"
        )
        assert error is None and token == "Bearer tok123"
        url = context.request.get.call_args.args[0]
        assert "/api/personen/999/afspraken?" in url
        headers = context.request.get.call_args.kwargs["headers"]
        assert headers["Authorization"] == "Bearer tok123"

    def test_token_from_another_magister_host_is_ignored(self, source, tmp_path):
        token, error, _ = self._fetch(
            source, tmp_path, "https://attendance.magister.net/api/v2"
        )
        assert token is None
        assert "Could not capture an Authorization token" in error
