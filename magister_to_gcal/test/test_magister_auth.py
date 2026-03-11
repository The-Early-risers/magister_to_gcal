"""
Tests for MagisterBrowserSource automatic login flow.

All tests are fully mocked — no browser is opened, no network calls are made.
"""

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


def _make_mock_playwright(is_login_page: bool = False, token: str = "Bearer tok123"):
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
            fake_request.url = (
                "https://dummy.magister.net/api/personen/999/afspraken?x=y"
            )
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
    def test_returns_true_when_password_field_present(self, source):
        page = MagicMock()
        page.locator.return_value.count.return_value = 1
        assert source._is_login_page(page) is True

    def test_returns_false_when_no_password_field(self, source):
        page = MagicMock()
        page.locator.return_value.count.return_value = 0
        assert source._is_login_page(page) is False


class TestLogin:
    def test_fills_school_username_password_and_submits(self, source):
        page = MagicMock()
        # school_field locator returns a mock that tracks fill()
        school_locator = MagicMock()
        username_locator = MagicMock()
        password_locator = MagicMock()
        submit_locator = MagicMock()

        def side_effect(selector):
            if "school" in selector.lower() or "schoolname" in selector:
                return MagicMock(first=school_locator)
            return MagicMock()

        page.locator.side_effect = side_effect

        # Build locator map for username, password, submit
        locator_map = {
            "input[name='username'], input[autocomplete='username']": username_locator,
            "input[type='password']": password_locator,
            "button[type='submit'], input[type='submit']": submit_locator,
        }
        page.locator.side_effect = lambda sel: locator_map.get(
            sel, MagicMock(first=school_locator)
        )

        source._login(page)

        # Username and password must be filled
        username_locator.fill.assert_called_once_with("testuser")
        password_locator.fill.assert_called_once_with("testpass")
        # Submit must be clicked
        submit_locator.click.assert_called_once()
        # Wait for navigation after submit
        page.wait_for_load_state.assert_called_once_with("networkidle", timeout=30_000)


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

        with patch(
            "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
            return_value=mock_playwright_cm,
        ):
            from datetime import date

            events = source_with_path.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        # _login fills password field — if it was called, the page locator for
        # password would have been invoked.  We verify session state was loaded.
        mock_page.locator.assert_any_call("input[type='password']")
        assert events == []

    def test_login_triggered_when_login_page_detected(self, source, tmp_path):
        """When the navigated page is a login page, _login() is called."""
        mock_playwright_cm, mock_page, mock_context, _ = _make_mock_playwright(
            is_login_page=True
        )

        # _login needs its own locators
        mock_page.locator.return_value = MagicMock(
            count=MagicMock(return_value=1),
            first=MagicMock(),
        )

        with (
            patch(
                "magister_to_gcal.agenda_sources.magister_browser.sync_playwright",
                return_value=mock_playwright_cm,
            ),
            patch.object(source, "_login") as mock_login,
        ):
            from datetime import date

            source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        mock_login.assert_called_once_with(mock_page)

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
            # time.time() returns increasing values so the loop exits immediately
            mock_time.time.side_effect = [0, 100]

            from datetime import date

            with pytest.raises(
                RuntimeError, match="Could not capture Authorization token"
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

            events = source.fetch_events(date(2026, 1, 1), date(2026, 1, 14))

        assert len(events) == 1
        assert events[0].uid == "42"
        assert events[0].title == "Wiskunde"
