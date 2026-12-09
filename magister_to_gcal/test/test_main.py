# WHAT:    Tests for main(): the run report and exit code on success and on failure.
# WHY:     main() is what cron runs; its exit code and report are how Aaron hears of a
#          failure (brief criteria 1 and 2, Tess's AC-01/AC-02 exit-code questions).
# ASSUMES: Magister and Google are patched; DATA_DIR is a temp dir; no network.
# BREAKS:  Nothing; tests only.

import json
import os
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

import main as entry
from magister_to_gcal.agenda_sources.base import AgendaEvent
from magister_to_gcal.agenda_sources.magister_browser import MagisterBrowserSource

PASSWORD = "pw-secret-123"


@pytest.fixture
def env(monkeypatch, tmp_path):
    cwd = os.getcwd()
    monkeypatch.setenv("MAGISTER_PERSON_ID", "7")
    monkeypatch.setenv("MAGISTER_PASSWORD", PASSWORD)
    monkeypatch.setenv("GCALENDAR_ID", "cal-1")
    monkeypatch.setenv("SERVICE_ACCOUNT_KEY_FILE", str(tmp_path / "key.json"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")
    monkeypatch.delenv("REPORT_URL", raising=False)
    yield tmp_path
    os.chdir(cwd)


def _event():
    start = datetime.now(ZoneInfo("Europe/Amsterdam")) + timedelta(hours=1)
    return AgendaEvent(uid="u1", title="T", start=start, end=start + timedelta(hours=1))


def test_success_returns_0_and_reports_counts(env):
    with (
        patch.object(
            MagisterBrowserSource, "fetch_events", return_value=([_event()], 1)
        ),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event",
            return_value="g1",
        ),
        patch("magister_to_gcal.calendar_targets.google_calendar.delete_event"),
    ):
        assert entry.main() == 0
    report = json.loads((env / "run_report.json").read_text())
    assert report["status"] == "ok"
    assert (report["fetched"], report["created"], report["skipped"]) == (2, 1, 1)
    assert datetime.fromisoformat(report["timestamp"]).tzinfo is not None


def test_failure_returns_1_and_redacts_password(env, capsys):
    boom = RuntimeError(f"login failed for password {PASSWORD}")
    with (
        patch.object(MagisterBrowserSource, "fetch_events", side_effect=boom),
        patch(
            "magister_to_gcal.calendar_targets.google_calendar.upsert_event"
        ) as upsert,
    ):
        assert entry.main() == 1
    upsert.assert_not_called()
    text = (env / "run_report.json").read_text()
    assert PASSWORD not in text
    assert PASSWORD not in capsys.readouterr().err
    assert json.loads(text)["status"] == "failed"


def test_missing_person_id_exits_before_anything(env, monkeypatch):
    monkeypatch.delenv("MAGISTER_PERSON_ID")
    with patch.object(MagisterBrowserSource, "fetch_events") as fetch:
        with pytest.raises(SystemExit):
            entry.main()
    fetch.assert_not_called()
    assert not (env / "run_report.json").exists()
