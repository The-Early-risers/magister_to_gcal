"""Acceptance tests for criterion AC-03: Report delivery cannot mask result.

Criterion: A report URL that refuses the connection or answers 5xx leaves
the run's status and exit code as they were, and a line naming the URL goes
to stderr. With no URL configured, no POST is attempted.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from magister_to_gcal.sync.report import RunReport, write_report


def _ok_report() -> RunReport:
    return RunReport(
        status="ok",
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
    )


def test_5xx_response_does_not_raise(tmp_path: Path) -> None:
    """AC-03: a 5xx POST response does not raise and report file is still written."""
    mock_response = MagicMock()
    mock_response.status_code = 500
    with patch("requests.post", return_value=mock_response):
        # Must not raise
        write_report(_ok_report(), tmp_path, report_url="http://homeassistant.local/webhook/sync")
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["status"] == "ok"


def test_connection_error_does_not_raise(tmp_path: Path) -> None:
    """AC-03: a connection error on POST does not raise."""
    import requests

    with patch("requests.post", side_effect=requests.ConnectionError("refused")):
        write_report(_ok_report(), tmp_path, report_url="http://homeassistant.local/webhook/sync")
    data = json.loads((tmp_path / "run_report.json").read_text())
    assert data["status"] == "ok"


def test_failed_post_logs_url_to_stderr(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,  # type: ignore[type-arg]
) -> None:
    """AC-03: a failed POST logs a line naming the URL to stderr."""
    import requests

    url = "http://homeassistant.local/webhook/sync"
    with patch("requests.post", side_effect=requests.ConnectionError("refused")):
        write_report(_ok_report(), tmp_path, report_url=url)
    captured = capsys.readouterr()
    assert url in captured.err


def test_no_url_no_post_attempted(tmp_path: Path) -> None:
    """AC-03: when no URL is configured, no POST is attempted."""
    with patch("requests.post") as mock_post:
        write_report(_ok_report(), tmp_path, report_url=None)
    mock_post.assert_not_called()
