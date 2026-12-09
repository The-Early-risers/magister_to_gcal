# WHAT:    Unit tests for the Google Calendar target with a fake service: auth mode choice,
#          paginated listing, the duplicate keep rule, and gone-event handling.
# WHY:     These paths decide whether the sync survives an expired token, a hand-deleted
#          event and the duplicate cleanup; none may touch the real API in tests.
# ASSUMES: get_calendar_service is patched or its Google calls are; no network.
# BREAKS:  Nothing; tests only.

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from googleapiclient.errors import HttpError

from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.calendar_targets import google_calendar as gc
from magister_to_gcal.sync.state import StateStore


def _http_error(status):
    return HttpError(MagicMock(status=status, reason="x"), b"{}")


def _event():
    start = datetime(2026, 12, 10, 8, tzinfo=timezone.utc)
    return AgendaEvent(uid="u1", title="T", start=start, end=start + timedelta(hours=1))


@pytest.fixture
def oauth_env(monkeypatch, tmp_path):
    monkeypatch.setenv("MAGISTER_PERSON_ID", "1")
    monkeypatch.delenv("GCALENDAR_ID", raising=False)
    monkeypatch.delenv("SERVICE_ACCOUNT_KEY_FILE", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_oauth_mode_uses_token_and_not_service_account(oauth_env):
    (oauth_env / "token.json").write_text("{}")
    creds = MagicMock(valid=True)
    with (
        patch.object(
            gc.Credentials, "from_authorized_user_file", return_value=creds
        ) as from_token,
        patch.object(
            gc.service_account.Credentials, "from_service_account_file"
        ) as from_sa,
        patch("googleapiclient.discovery.build", return_value="svc"),
    ):
        assert gc.get_calendar_service() == "svc"
    from_token.assert_called_once()
    from_sa.assert_not_called()


def test_oauth_mode_without_credentials_names_both_options(oauth_env):
    with pytest.raises(FileNotFoundError, match="SERVICE_ACCOUNT_KEY_FILE"):
        gc.get_calendar_service()


def test_list_events_paginates_and_keeps_only_tagged_events():
    service = MagicMock()
    service.events.return_value.list.return_value.execute.side_effect = [
        {
            "items": [
                {
                    "id": "g1",
                    "created": "c1",
                    "extendedProperties": {"private": {"uid": "u1"}},
                },
                {"id": "g-manual", "created": "c0"},
            ],
            "nextPageToken": "p2",
        },
        {
            "items": [
                {
                    "id": "g2",
                    "created": "c2",
                    "extendedProperties": {"private": {"uid": "u1"}},
                }
            ]
        },
    ]
    with patch.object(gc, "get_calendar_service", return_value=service):
        events = gc.list_events_with_magister_uid("cal")
    assert [e.gcal_id for e in events] == ["g1", "g2"]


def test_keep_candidate_rules(tmp_path):
    state = StateStore(str(tmp_path / "s.db"))
    group = [
        gc.GCalEvent("b", "u1", "2026-03-13T00:00:00Z", "T"),
        gc.GCalEvent("a", "u1", "2026-03-13T00:00:00Z", "T"),
        gc.GCalEvent("z", "u1", "2026-03-20T00:00:00Z", "T"),
    ]
    assert (
        gc.keep_candidate("u1", group, state).gcal_id == "a"
    )  # earliest, then gcal_id
    state.upsert("u1", "z", "h")
    assert gc.keep_candidate("u1", group, state).gcal_id == "z"  # the mapped one


def test_update_of_hand_deleted_event_creates_it_again():
    service = MagicMock()
    service.events.return_value.update.return_value.execute.side_effect = _http_error(
        410
    )
    service.events.return_value.insert.return_value.execute.return_value = {"id": "new"}
    with patch.object(gc, "get_calendar_service", return_value=service):
        assert gc.upsert_event("cal", _event(), "old") == "new"


def test_update_other_error_raises():
    service = MagicMock()
    service.events.return_value.update.return_value.execute.side_effect = _http_error(
        403
    )
    with patch.object(gc, "get_calendar_service", return_value=service):
        with pytest.raises(HttpError):
            gc.upsert_event("cal", _event(), "old")


@pytest.mark.parametrize("status", [404, 410])
def test_delete_of_gone_event_is_ignored(status):
    service = MagicMock()
    service.events.return_value.delete.return_value.execute.side_effect = _http_error(
        status
    )
    with patch.object(gc, "get_calendar_service", return_value=service):
        gc.delete_event("cal", "gone")
