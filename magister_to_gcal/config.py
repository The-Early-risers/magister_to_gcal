# WHAT:    Configuration: the Settings dataclass and load_settings(), which reads and validates
#          the environment.
# WHY:     Every run needs the same validated values, and two misconfigurations must stop the
#          tool before any network call: no MAGISTER_PERSON_ID (the old default was a real
#          child's id, which does not belong in committed code) and half a service-account
#          setup (ADR-004: falling back to OAuth could write to the wrong calendar).
# ASSUMES: Values come from the environment, optionally loaded from .env by python-dotenv.
# BREAKS:  main.py and calendar_targets/google_calendar.py call load_settings(); an exit here
#          is the tool's exit.

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Central configuration for the application. All values from environment.

    MAGISTER_PERSON_ID has no default: the tool exits non-zero with a message
    naming the variable if it is unset, before any network call.

    Service-account auth requires both GCALENDAR_ID and
    SERVICE_ACCOUNT_KEY_FILE. Setting exactly one is a misconfiguration and
    causes an early exit naming both variables (ADR-004).
    """

    # Google Calendar — name used for OAuth path; id used for service-account path
    GCALENDAR_NAME: str = os.getenv("GCALENDAR_NAME", "School - Ella (Magister)")
    GCALENDAR_ID: Optional[str] = os.getenv("GCALENDAR_ID", None)  # type: ignore[assignment]
    TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Amsterdam")

    # Service-account key file path (JSON downloaded from GCP)
    SERVICE_ACCOUNT_KEY_FILE: Optional[str] = os.getenv(
        "SERVICE_ACCOUNT_KEY_FILE", None
    )  # type: ignore[assignment]

    # Magister connection
    MAGISTER_BASE_URL: str = os.getenv("MAGISTER_BASE_URL", "https://zaam.magister.net")
    MAGISTER_PERSON_ID: int = 0  # resolved at load time; exits if unset

    # Magister credentials
    MAGISTER_SCHOOL: str = os.getenv("MAGISTER_SCHOOL", "")
    MAGISTER_USERNAME: str = os.getenv("MAGISTER_USERNAME", "")
    MAGISTER_PASSWORD: str = os.getenv("MAGISTER_PASSWORD", "")

    # Runtime data directory
    DATA_DIR: str = os.getenv("DATA_DIR", ".")

    # Optional Home Assistant webhook URL for run reports
    REPORT_URL: Optional[str] = os.getenv("REPORT_URL", None)  # type: ignore[assignment]


def _env(name: str) -> Optional[str]:
    """An environment value, with an empty string read as unset."""
    value = os.environ.get(name)
    return value if value else None


def load_settings() -> Settings:
    """Load and validate settings from the environment.

    Exits non-zero (sys.exit) with a human-readable message if
    MAGISTER_PERSON_ID is unset or non-integer, or if exactly one of
    GCALENDAR_ID / SERVICE_ACCOUNT_KEY_FILE is set.

    Returns:
        A fully validated Settings instance.
    """
    # PRE:  none. POST: never touches the network; reads the environment as it is now.
    # DECISION: read the environment at call time, not the dataclass defaults (evaluated
    # once at import), so a changed environment, or a test's, is what gets validated.
    raw_id = _env("MAGISTER_PERSON_ID")
    if raw_id is None:
        sys.exit(
            "MAGISTER_PERSON_ID is not set: set it to the child's Magister person id."
        )
    try:
        person_id = int(raw_id)
    except ValueError:
        sys.exit(f"MAGISTER_PERSON_ID must be an integer, got {raw_id!r}.")

    calendar_id = _env("GCALENDAR_ID")
    key_file = _env("SERVICE_ACCOUNT_KEY_FILE")
    if (calendar_id is None) != (key_file is None):
        sys.exit(
            "Service-account auth needs both GCALENDAR_ID and SERVICE_ACCOUNT_KEY_FILE "
            "(ADR-004); only one is set. Set both, or neither to use OAuth."
        )

    return Settings(
        GCALENDAR_NAME=os.environ.get("GCALENDAR_NAME", "School - Ella (Magister)"),
        GCALENDAR_ID=calendar_id,
        TIMEZONE=os.environ.get("TIMEZONE") or "Europe/Amsterdam",
        SERVICE_ACCOUNT_KEY_FILE=os.path.abspath(key_file) if key_file else None,
        MAGISTER_BASE_URL=os.environ.get(
            "MAGISTER_BASE_URL", "https://zaam.magister.net"
        ),
        MAGISTER_PERSON_ID=person_id,
        MAGISTER_SCHOOL=os.environ.get("MAGISTER_SCHOOL", ""),
        MAGISTER_USERNAME=os.environ.get("MAGISTER_USERNAME", ""),
        MAGISTER_PASSWORD=os.environ.get("MAGISTER_PASSWORD", ""),
        DATA_DIR=os.environ.get("DATA_DIR") or ".",
        REPORT_URL=_env("REPORT_URL"),
    )


def __getattr__(name: str) -> Settings:
    """`config.settings`: validated on first use, never at import.

    DECISION: Luca's stub populates `settings` at import, but an import-time exit breaks
    every module that imports this one (tests, the cleanup command) whenever
    MAGISTER_PERSON_ID is unset (Kai K-08). A module __getattr__ keeps `config.settings`
    working for callers and moves the validation to first use. Rejected: an autouse test
    fixture (it only hides the problem from tests). Recorded as a deviation.
    """
    if name == "settings":
        value = load_settings()
        globals()["settings"] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
