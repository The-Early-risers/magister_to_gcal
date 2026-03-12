# ADR-001: Drop DPAPI, use environment variables for Magister credentials

Date proposed: 2026-03-11
Date accepted: 2026-03-12
Status: Accepted

## Context

The original implementation stored the Magister auth token using Windows DPAPI
(`win32crypt`). This provided encryption at rest without storing credentials in
plaintext. However, DPAPI is a Windows-only OS facility. Moving the tool to a
Docker container running on Linux (Proxmox) makes DPAPI unavailable.

The new deployment target requires fully unattended operation: Playwright must
log in to Magister automatically using school name, username, and password
without any manual step. These credentials must be stored somewhere outside the
codebase.

## Decision

Remove DPAPI entirely. Store the Magister school name, username, and password
as environment variables (`MAGISTER_SCHOOL`, `MAGISTER_USERNAME`,
`MAGISTER_PASSWORD`). Load them at startup via `python-dotenv`. The Playwright
session is persisted in `storage_state.json` on a Docker volume so the full
login sequence is only re-executed when the session expires.

## Alternatives considered

- **Linux keyring (e.g. `keyring` package)** — rejected: requires a running
  D-Bus session and a keyring daemon, which are not available in a minimal
  headless Docker container. Adds significant operational complexity for no
  meaningful security gain in a single-owner personal-use deployment.

- **HashiCorp Vault or similar secrets manager** — rejected: excessive
  operational overhead for a personal-use tool. The deployment is a single
  container on a home server; the threat model does not justify a dedicated
  secrets service.

- **Plaintext file on Docker volume** — rejected: env vars are the established
  convention for container secrets and keep credentials out of the filesystem
  entirely during normal operation. Docker secrets (Swarm) were also considered
  but the deployment does not use Swarm.

- **Replicate DPAPI on Linux via a Python wrapper** — rejected: there is no
  standard Linux equivalent of DPAPI. Third-party wrappers add a dependency
  with no clear security benefit over env vars given the deployment context.

## Consequences

**Easier:**
- The tool runs on any platform that supports Python and Docker
- No OS-specific dependency; CI can run on ubuntu-latest without mocking DPAPI
- Credentials are standard 12-factor app configuration

**Harder / constrained:**
- The `.env` file containing credentials must be protected by filesystem
  permissions on the host. On a trusted home server this is acceptable.
- `storage_state.json` persists the live Playwright session to disk. If the
  Docker volume is compromised, the session could be replayed until it expires.
  This is a pre-existing risk (storage_state was already in .gitignore).

## References

- `magister_to_gcal/agenda_sources/magister_browser.py` — original DPAPI code
- `magister_to_gcal/config.py` — extended with new credential settings
- `docs/operations/setup.md` — documents how to create the `.env` file
- `.env.example` — documents all required environment variables
