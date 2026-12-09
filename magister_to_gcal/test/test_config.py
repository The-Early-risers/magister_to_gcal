# WHAT:    Unit tests for load_settings(): the two early-exit guards and fresh reads.
# WHY:     A missing person id or half a service-account setup must stop the tool before any
#          network call (brief criterion 14, ADR-004).
# ASSUMES: monkeypatch controls the environment; load_settings never touches the network.
# BREAKS:  Nothing; tests only.

import pytest

from magister_to_gcal import config


@pytest.fixture
def env(monkeypatch):
    for name in (
        "MAGISTER_PERSON_ID",
        "GCALENDAR_ID",
        "SERVICE_ACCOUNT_KEY_FILE",
        "REPORT_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_missing_person_id_exits_naming_it(env):
    with pytest.raises(SystemExit) as exc:
        config.load_settings()
    assert "MAGISTER_PERSON_ID" in str(exc.value.code)


def test_non_integer_person_id_exits(env):
    env.setenv("MAGISTER_PERSON_ID", "abc")
    with pytest.raises(SystemExit) as exc:
        config.load_settings()
    assert "MAGISTER_PERSON_ID" in str(exc.value.code)


@pytest.mark.parametrize("name", ["GCALENDAR_ID", "SERVICE_ACCOUNT_KEY_FILE"])
def test_half_service_account_setup_exits_naming_both(env, name):
    env.setenv("MAGISTER_PERSON_ID", "1")
    env.setenv(name, "x")
    with pytest.raises(SystemExit) as exc:
        config.load_settings()
    assert "GCALENDAR_ID" in str(exc.value.code)
    assert "SERVICE_ACCOUNT_KEY_FILE" in str(exc.value.code)


def test_reads_environment_at_call_time(env, tmp_path):
    env.setenv("MAGISTER_PERSON_ID", "42")
    env.setenv("GCALENDAR_ID", "cal")
    env.setenv("SERVICE_ACCOUNT_KEY_FILE", "key.json")
    env.setenv("REPORT_URL", "http://ha.local/hook")
    env.chdir(tmp_path)
    s = config.load_settings()
    assert s.MAGISTER_PERSON_ID == 42
    assert s.GCALENDAR_ID == "cal"
    assert s.SERVICE_ACCOUNT_KEY_FILE == str(tmp_path / "key.json")
    assert s.REPORT_URL == "http://ha.local/hook"


def test_import_does_not_validate(env):
    """Importing the module never exits; only load_settings() validates."""
    import importlib

    importlib.reload(config)
