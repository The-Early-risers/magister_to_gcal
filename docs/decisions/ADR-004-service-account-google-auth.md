# ADR-004: Google access through a service account, so it never needs a person

Date proposed: 2026-12-09
Date accepted:
Status: Proposed

## Context

The sync wrote its last events on 2026-03-20, seven days after the first OAuth login on
2026-03-13, and nobody noticed until 2026-12-09. The cause is not confirmed (the container
log will say), but the timing matches Google's rule for OAuth clients whose consent screen
is in **Testing** status: their refresh tokens expire after 7 days. Renewing one needs a
person at a browser on another machine (ADR-003), which is the opposite of unattended.

ADR-003 rejected a service account on the premise that it needs Google Workspace. That is
true only for domain-wide delegation (acting as a user). A service account can write to an
ordinary personal calendar that is **shared with its email address** with permission to
make changes to events. No delegation is involved.

## Decision

When both `GCALENDAR_ID` and `SERVICE_ACCOUNT_KEY_FILE` are set, the tool authenticates
as a service account from that key file and writes to that calendar id. It never reads
`token.json` and never starts an OAuth flow. When neither is set, the OAuth path of
ADR-003 is unchanged (for local use). Setting only one of the two is a configuration
error: the tool exits before any network call and names both variables.

On acceptance this supersedes ADR-003's choice of auth method for the deployed container.
ADR-003's other constraints stay: no credentials in code or committed files.

## Alternatives considered

- **Publish the OAuth consent screen to "In production"**: refresh tokens then stop
  expiring after 7 days. Rejected as the main fix. It still needs the two-machine browser
  step to set up, and a revoked or expired token still needs a person. It remains a valid
  fallback for anyone who keeps OAuth.
- **Keep OAuth and only alert on failure**: rejected. The alert (the run report) is built
  anyway, but an alert every week is not unattended.
- **Silent fallback to OAuth when the service-account setup is incomplete**: rejected. It
  could write to a different calendar without anyone seeing it.

## Consequences

**Easier:**
- No token expiry, and no browser step to deploy or recover.
- The key file is the only Google secret on the volume.

**Harder / constrained:**
- One-time setup in Google Cloud Console: create the service account, create a JSON key,
  share the calendar with the account's email (see `docs/operations/setup.md`).
- The service account cannot list the user's calendars, so the calendar is named by id
  (`GCALENDAR_ID`), not by `GCALENDAR_NAME`.
- The key file is a long-lived secret: keep it on the volume only, never in the image or
  the repository (`.dockerignore`, `.gitignore`).

## References

- `magister_to_gcal/calendar_targets/google_calendar.py`: `get_calendar_service()`
- `magister_to_gcal/config.py`: `load_settings()` (the misconfiguration exit)
- `docs/operations/setup.md`: service-account setup
- ADR-003 (the OAuth decision this supersedes for the container)
