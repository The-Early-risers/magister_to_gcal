import pytest
from zoneinfo import ZoneInfo
from pathlib import Path


@pytest.fixture
def tmp_db_path(tmp_path: Path) -> Path:
    """Returns a temporary sqlite file path for testing state logic."""
    return tmp_path / "state.db"


@pytest.fixture
def tz() -> ZoneInfo:
    """Returns the default project timezone for event comparisons."""
    return ZoneInfo("Europe/Amsterdam")
