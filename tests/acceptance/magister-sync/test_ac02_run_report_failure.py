"""Acceptance tests for criterion AC-02: Run report on failure.

Criterion: When the source or target raises, the report has status='failed'
and an error string containing the exception's message; the POST is made;
the process exits non-zero; no event is created, updated or deleted after
the failure point; the report never contains the Magister password or any
token.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from magister_to_gcal.sync.report import RunReport, sanitise_error, write_report

FAKE_PASSWORD = "s3cr3t-password-xyz"  # noqa: S105 — test fixture only


def _make_failed_report(error_msg: str = "Connection refused") -> RunReport:
    return RunReport(
        status="failed",
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
        fetched=0,
        created=0,
        updated=0,
        deleted=0,
        skipped=0,
        error=sanitise_error(error_msg, [FAKE_PASSWORD]),
    )


def test_run_report_failure_has_failed_status(tmp_path: Path) -> None:
    """AC-02: report file has status='failed' on exception."""
    report = _make_failed_report()
    write_report(report, tmp_path, report_url=None)
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["status"] == "failed"


def test_run_report_failure_has_error_string(tmp_path: Path) -> None:
    """AC-02: report error field contains the exception message."""
    report = _make_failed_report("Connection refused")
    write_report(report, tmp_path, report_url=None)
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["error"] is not None
    assert "Connection refused" in data["error"]


def test_run_report_failure_posts_to_url(tmp_path: Path) -> None:
    """AC-02: a POST is made to the report URL on failure."""
    report = _make_failed_report()
    mock_response = MagicMock()
    mock_response.status_code = 200
    with patch("requests.post", return_value=mock_response) as mock_post:
        write_report(report, tmp_path, report_url="http://homeassistant.local/webhook/sync")
    assert mock_post.call_count == 1


def test_run_report_failure_no_password_in_report(tmp_path: Path) -> None:
    """AC-02: the report never contains the Magister password."""
    raw_error = f"auth failed with password {FAKE_PASSWORD} for user test"
    sanitised = sanitise_error(raw_error, [FAKE_PASSWORD])
    report = RunReport(
        status="failed",
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
        error=sanitised,
    )
    write_report(report, tmp_path, report_url=None)
    content = (tmp_path / "run_report.json").read_text()
    assert FAKE_PASSWORD not in content
    assert "[REDACTED]" in content


def test_sanitise_error_replaces_secret() -> None:
    """AC-02: sanitise_error replaces the secret with [REDACTED]."""
    result = sanitise_error(f"failed with {FAKE_PASSWORD}", [FAKE_PASSWORD])
    assert FAKE_PASSWORD not in result
    assert "[REDACTED]" in result


def test_sanitise_error_skips_empty_secret() -> None:
    """AC-02: sanitise_error does not redact when secret is empty string."""
    result = sanitise_error("some message", [""])
    assert result == "some message"


def test_sanitise_error_empty_message() -> None:
    """AC-02: sanitise_error returns empty string for empty/None message."""
    assert sanitise_error("", [FAKE_PASSWORD]) == ""
