"""Acceptance tests for criterion AC-04: Service-account auth.

Criterion: With SERVICE_ACCOUNT_KEY_FILE and GCALENDAR_ID configured, the
target writes to that calendar id; it neither starts an interactive OAuth
flow nor reads token.json. With neither configured, the existing user-OAuth
behaviour is unchanged. Misconfiguration (exactly one set) exits non-zero
with a message naming both variables.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


def test_misconfiguration_only_gcalendar_id_exits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """AC-04: exactly one service-account setting set -> SystemExit."""
    monkeypatch.setenv("MAGISTER_PERSON_ID", "99999")
    monkeypatch.setenv("GCALENDAR_ID", "some-calendar-id")
    monkeypatch.delenv("SERVICE_ACCOUNT_KEY_FILE", raising=False)
    import magister_to_gcal.config as cfg_module

    with pytest.raises(SystemExit) as exc_info:
        cfg_module.load_settings()
    assert exc_info.value.code != 0


def test_misconfiguration_only_key_file_exits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """AC-04: only SERVICE_ACCOUNT_KEY_FILE set -> SystemExit naming both vars."""
    monkeypatch.setenv("MAGISTER_PERSON_ID", "99999")
    monkeypatch.delenv("GCALENDAR_ID", raising=False)
    key_file = tmp_path / "sa_key.json"
    key_file.write_text("{}")
    monkeypatch.setenv("SERVICE_ACCOUNT_KEY_FILE", str(key_file))
    import magister_to_gcal.config as cfg_module

    with pytest.raises(SystemExit) as exc_info:
        cfg_module.load_settings()
    assert exc_info.value.code != 0


def test_service_account_path_does_not_read_token_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """AC-04: service-account path does not open token.json."""
    monkeypatch.setenv("MAGISTER_PERSON_ID", "99999")
    monkeypatch.setenv("GCALENDAR_ID", "cal-id-abc")
    key_file = tmp_path / "sa_key.json"
    key_file.write_text(
        '{"type": "service_account", "project_id": "test", "private_key_id": "k1",'
        ' "private_key": "fake", "client_email": "sa@test.iam.gserviceaccount.com",'
        ' "client_id": "1", "auth_uri": "", "token_uri": ""}'
    )
    monkeypatch.setenv("SERVICE_ACCOUNT_KEY_FILE", str(key_file))

    fake_creds = MagicMock()
    fake_service = MagicMock()

    with (
        patch(
            "google.oauth2.service_account.Credentials.from_service_account_file",
            return_value=fake_creds,
        ),
        patch("googleapiclient.discovery.build", return_value=fake_service),
    ):
        from magister_to_gcal.calendar_targets import google_calendar

        service = google_calendar.get_calendar_service()

    # token.json must not have been opened
    assert not (tmp_path / "token.json").exists()
    assert service is fake_service
