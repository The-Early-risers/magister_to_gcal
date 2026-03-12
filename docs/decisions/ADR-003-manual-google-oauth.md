# ADR-003: Google OAuth first-run authorisation remains a manual step

Date proposed: 2026-03-11
Date accepted:2026-03-12
Status: Accepted

## Context

The Google Calendar integration uses OAuth 2.0 with a Desktop App client ID.
On the first run `google_calendar.py` calls
`InstalledAppFlow.run_local_server(port=0)`, which opens a browser window for
the user to grant calendar access, then writes `token.json`. Subsequent runs
refresh the token automatically without user interaction.

Automating the initial OAuth grant would require either storing the Google
account password (a higher-risk secret than the Magister password, and
explicitly prohibited by Google's OAuth terms) or using a service account (which
requires G Suite / Workspace and does not work with personal Google accounts).

## Decision

The first-run Google OAuth authorisation remains a manual one-time step
performed on a local machine before deploying the Docker container. The
resulting `token.json` is copied to the Docker data volume. All subsequent
token refreshes are automatic.

## Alternatives considered

- **Service account with domain-wide delegation** — rejected: requires Google
  Workspace (paid), not available for personal Gmail accounts.

- **Headless OAuth with `--no-browser` flag** — rejected: the Desktop OAuth
  flow requires an interactive browser. While there are workarounds using
  redirect URIs and manual token exchange, they are fragile, require Google
  Cloud Console changes, and add significant complexity for a one-time step.

- **Store Google account credentials in env vars** — rejected: explicitly
  violates Google's OAuth terms of service and is a high-risk credential
  pattern. The current OAuth approach is the correct and sanctioned method.

- **Automate the OAuth flow in CI** — rejected: a test Google OAuth token
  in CI would require storing a real Google refresh token as a CI secret,
  coupling test infrastructure to a live Google account. The existing test
  suite mocks all Google API calls and does not require a real token.

## Consequences

**Easier:**
- No Google credentials beyond `credentials.json` need to exist in the codebase
- Google token refresh works automatically in Docker without user interaction
- Complies with Google's OAuth terms of service

**Harder / constrained:**
- Initial deployment requires running `python main.py` locally (with a display)
  to complete the OAuth flow and generate `token.json`
- `token.json` must be securely copied to the Docker data volume before the
  container starts
- If `token.json` is deleted or the refresh token is revoked, the manual step
  must be repeated

## References

- `magister_to_gcal/calendar_targets/google_calendar.py` — OAuth implementation
- `docs/operations/setup.md` — step-by-step first-run instructions
- `.gitignore` — `token.json` and `credentials.json` confirmed ignored
