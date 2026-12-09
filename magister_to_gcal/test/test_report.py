# WHAT:    Unit tests for the run report beyond the frozen acceptance tests.
# WHY:     The report is how a failure reaches Aaron; losing the file must not lose the POST,
#          and a secret that contains another must be redacted whole.
# ASSUMES: requests.post is patched; no network.
# BREAKS:  Nothing; tests only.

from unittest.mock import MagicMock, patch

from magister_to_gcal.sync.report import RunReport, sanitise_error, write_report


def test_unwritable_dir_still_posts(tmp_path, capsys):
    missing = tmp_path / "no-such-dir"
    with patch("requests.post", return_value=MagicMock(status_code=200)) as post:
        write_report(
            RunReport(status="failed", timestamp="t"), missing, "http://ha/hook"
        )
    assert post.call_count == 1
    assert "could not write" in capsys.readouterr().err


def test_post_uses_timeout(tmp_path):
    with patch("requests.post", return_value=MagicMock(status_code=200)) as post:
        write_report(RunReport(status="ok", timestamp="t"), tmp_path, "http://ha/hook")
    assert post.call_args.kwargs["timeout"] == 10.0


def test_overlapping_secrets_redacted_whole():
    out = sanitise_error("token abc123xyz and abc", ["abc", "abc123xyz"])
    assert "abc" not in out
    assert out == "token [REDACTED] and [REDACTED]"
