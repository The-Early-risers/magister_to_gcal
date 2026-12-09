"""Acceptance tests for criterion AC-01: Run report on success.

Criterion: After a sync whose source and target succeed, the run report in
DATA_DIR has status 'ok', an ISO-8601 time with UTC offset, and integer
counts fetched, created, updated, deleted equal to what the sync did;
when a report URL is configured, exactly one HTTP POST with that same JSON
reaches it; the process exits 0.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from magister_to_gcal.sync.report import RunReport, write_report


def _make_ok_report() -> RunReport:
    return RunReport(
        status="ok",
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
        fetched=5,
        created=3,
        updated=1,
        deleted=0,
        skipped=0,
        window_start="2026-12-09T00:00:00+00:00",
        window_end="2026-12-23T00:00:00+00:00",
        error=None,
    )


def test_run_report_success_file_has_ok_status(tmp_path: Path) -> None:
    """AC-01: report file has status='ok' after a successful sync."""
    report = _make_ok_report()
    write_report(report, tmp_path, report_url=None)
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["status"] == "ok"


def test_run_report_success_file_has_iso8601_timestamp(tmp_path: Path) -> None:
    """AC-01: report timestamp is ISO-8601 with UTC offset."""
    report = _make_ok_report()
    write_report(report, tmp_path, report_url=None)
    data = json.loads((tmp_path / "run_report.json").read_text())
    ts = data["timestamp"]
    # Must parse without error and carry offset info
    parsed = datetime.fromisoformat(ts)
    assert parsed.tzinfo is not None


def test_run_report_success_file_has_integer_counts(tmp_path: Path) -> None:
    """AC-01: report counts are integers matching the sync result."""
    report = _make_ok_report()
    write_report(report, tmp_path, report_url=None)
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["fetched"] == 5
    assert data["created"] == 3
    assert data["updated"] == 1
    assert data["deleted"] == 0


def test_run_report_success_posts_once_to_url(tmp_path: Path) -> None:
    """AC-01: exactly one POST is made to the configured report URL."""
    report = _make_ok_report()
    mock_response = MagicMock()
    mock_response.status_code = 200
    with patch("requests.post", return_value=mock_response) as mock_post:
        write_report(report, tmp_path, report_url="http://homeassistant.local/webhook/sync")
    assert mock_post.call_count == 1
    call_kwargs = mock_post.call_args
    # The POST body must include the same JSON
    posted_json = call_kwargs[1].get("json") or json.loads(call_kwargs[1].get("data", "{}"))
    assert posted_json["status"] == "ok"
    assert posted_json["fetched"] == 5
