import pytest
from pathlib import Path
from magister_to_gcal.agenda_sources.magister_browser import (
    _save_auth_header_windows,
    _load_auth_header_windows,
    _delete_cached_auth
)


@pytest.fixture(autouse=True)
def mock_dpapi(monkeypatch, tmp_path):
    """Mocks Windows DPAPI and the token file path for isolated testing."""
    # 1. Mock the file path to a temporary one
    temp_token_file = tmp_path / "auth_token.bin"
    monkeypatch.setattr("magister_to_gcal.agenda_sources.magister_browser.AUTH_TOKEN_FILE", temp_token_file)

    # 2. Mock win32crypt functions (which only exist on Windows)
    # CryptProtectData returns (description, encrypted_data) in real Windows API,
    # but the app only saves the returned bytes directly.
    def fake_protect(data, *args):
        return b"fake_enc_" + data

    def fake_unprotect(data, *args):
        # returns (description, decrypted_data)
        return (None, data.replace(b"fake_enc_", b""))

    # We patch the module where they are imported
    monkeypatch.setattr("magister_to_gcal.agenda_sources.magister_browser.win32crypt.CryptProtectData", fake_protect)
    monkeypatch.setattr("magister_to_gcal.agenda_sources.magister_browser.win32crypt.CryptUnprotectData",
                        fake_unprotect)

    return temp_token_file


def test_save_load_roundtrip():
    """Verify that saving a token and loading it back returns the original string."""
    token = "Bearer secret_token_123"
    _save_auth_header_windows(token)

    loaded = _load_auth_header_windows()
    assert loaded == token


def test_load_missing_returns_none():
    """Verify that loading a non-existent cache returns None."""
    assert _load_auth_header_windows() is None


def test_delete_removes_cache(mock_dpapi):
    """Verify that _delete_cached_auth removes the file from disk."""
    _save_auth_header_windows("some_token")
    assert mock_dpapi.exists()

    _delete_cached_auth()
    assert not mock_dpapi.exists()


def test_load_corrupt_returns_none(monkeypatch):
    """Verify that if decryption fails, the loader handles the exception gracefully."""

    def error_unprotect(*args):
        raise Exception("Decryption failed")

    monkeypatch.setattr(
        "magister_to_gcal.agenda_sources.magister_browser.win32crypt.CryptUnprotectData",
        error_unprotect
    )

    _save_auth_header_windows("token")
    assert _load_auth_header_windows() is None