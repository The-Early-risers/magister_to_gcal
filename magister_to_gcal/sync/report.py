# WHAT:    The run report: what one sync run did, written to DATA_DIR and optionally POSTed to
#          a webhook (Home Assistant on the local network).
# WHY:     The sync stopped around 2026-03-20 and nobody knew for nine months: failures went
#          only to a log inside the container. Every run now leaves a report, and a failure
#          reaches Aaron through Home Assistant (brief item 1). Rejected: a cloud monitoring
#          service (local first); retrying the POST (a duplicate could fire the alert twice).
# ASSUMES: data_dir exists. The webhook accepts a JSON POST. `requests` is installed.
# BREAKS:  main.py builds and writes the report; a Home Assistant automation reads the POST.

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import requests

REPORT_FILE = "run_report.json"


@dataclass
class RunReport:
    """The structured result of one sync run.

    Written to DATA_DIR as a JSON file and optionally POSTed to REPORT_URL.

    Args:
        status: 'ok' on success, 'failed' on any exception.
        timestamp: ISO-8601 datetime with UTC offset at which the report was
            written (not when the run started).
        fetched: Number of raw Magister items fetched (0 on early failure).
        created: Number of Google Calendar events created.
        updated: Number of Google Calendar events updated.
        deleted: Number of Google Calendar events deleted.
        skipped: Number of Magister items skipped due to unparsable datetimes.
        window_start: ISO-8601 string of the fetch window start, included for
            audit of boundary deletions.
        window_end: ISO-8601 string of the fetch window end (exclusive).
        error: Error message string on failure, None on success. Must not
            contain the Magister password, any OAuth token, or any service-
            account key material (sanitised before assignment).
    """

    status: str  # 'ok' | 'failed'
    timestamp: str  # ISO-8601 with UTC offset
    fetched: int = 0
    created: int = 0
    updated: int = 0
    deleted: int = 0
    skipped: int = 0
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    error: Optional[str] = None


def sanitise_error(message: str, secrets: list[str]) -> str:
    """Replace each secret value in message with '[REDACTED]'.

    This is a public test seam (ADR-001).

    Args:
        message: The raw exception message or string to sanitise.
        secrets: List of secret strings to redact. Empty strings in the list
            are skipped (guards against redacting everything when a variable
            is unset).

    Returns:
        The message with every non-empty secret replaced by '[REDACTED]'.
        If message itself is empty or None, returns an empty string.
    """
    if not message:
        return ""
    # DECISION: longest secret first, so a secret that contains another is redacted whole.
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        message = message.replace(secret, "[REDACTED]")
    return message


def write_report(
    report: RunReport,
    data_dir: Path,
    report_url: Optional[str],
    *,
    post_timeout_seconds: float = 10.0,
) -> None:
    """Write the run report to disk and optionally POST it to a webhook.

    This is a public test seam (ADR-001).

    The report is written to data_dir/run_report.json (overwriting any
    previous report). The POST is attempted after the file is written;
    a failed POST (connection error, timeout, 5xx) logs the URL to stderr
    and returns normally — it never raises or changes the report's status.

    Args:
        report: The RunReport to serialise and deliver.
        data_dir: Directory where run_report.json is written. Must exist.
        report_url: HTTP(S) URL to POST the report JSON to, or None. When
            None, no POST is attempted.
        post_timeout_seconds: Maximum seconds to wait for the POST response
            before giving up. Defaults to 10.0. The tool always exits within
            this budget after the sync completes.

    Returns:
        None. Never raises; POST failures are logged to stderr only.
    """
    body = asdict(report)
    # FAILS: a file that cannot be written goes to stderr and the POST is still attempted;
    # the POST is the copy that reaches Aaron, so losing the file must not lose it too.
    try:
        Path(data_dir, REPORT_FILE).write_text(
            json.dumps(body, indent=2) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        print(
            f"run report: could not write {Path(data_dir, REPORT_FILE)}: {exc}",
            file=sys.stderr,
        )

    if not report_url:
        return
    try:
        response = requests.post(report_url, json=body, timeout=post_timeout_seconds)
    except requests.RequestException as exc:
        print(f"run report: POST to {report_url} failed: {exc}", file=sys.stderr)
        return
    status_code = getattr(response, "status_code", None)
    if isinstance(status_code, int) and status_code >= 400:
        print(
            f"run report: POST to {report_url} answered {status_code}", file=sys.stderr
        )
