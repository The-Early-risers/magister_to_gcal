# Task Brief: Migrate to Docker with Unattended Authentication

**File:** `tasks/docker-unattended-auth.md`
**Branch:** `feature/docker-unattended-auth`
**Playbook version:** 0.4

---

## Objective

Migrate the magister_to_gcal sync tool from a Windows-local execution model to a Docker container running on Proxmox, with fully automatic Magister authentication using stored credentials, a daily 6am cron schedule, and a basic GitHub Actions CI pipeline.

---

## Context

The tool currently runs manually on a Windows PC and relies on Windows DPAPI to cache a Magister auth token between runs. In practice the session keeps requiring re-authentication, making unattended operation unreliable. DPAPI is Windows-only and cannot move to Docker.

The goal is a clean replacement: store credentials in environment variables, have Playwright log in automatically using the three-field Magister login form (school name, username, password), and persist session state to a Docker volume. A basic GitHub Actions workflow is added so CI runs automatically on every PR, giving the human reviewer an objective signal before merging.

This brief is the first worked example for the playbook. Executing it validates sections 3.1, 3.3, 3.4, 3.7, 3.8, and 3.9.

---

## Success Criteria

- [ ] `docker compose up` starts the container with no errors
- [ ] The sync runs automatically at 6am daily without any human interaction
- [ ] If the Magister session has expired, Playwright logs in automatically using credentials from environment variables — no manual step required
- [ ] `storage_state.json`, `token.json`, and `state.db` all persist across container restarts via a named Docker volume
- [ ] The fetch window is 14 days from today
- [ ] `pytest -q` exits 0
- [ ] `ruff check .` produces no errors
- [ ] `ruff format --check .` produces no diff
- [ ] GitHub Actions workflow runs on every PR and push to `main`, executing pytest and ruff on ubuntu-latest Python 3.12
- [ ] GitHub Actions is green on the feature branch before the PR is opened
- [ ] No credentials appear in any committed file
- [ ] The container runs fully headless — no display server required
- [ ] All ADRs for decisions made during this task exist in `docs/decisions/` with status `Proposed`
- [ ] `PLAYBOOK_LOG.md` entry exists for this task run
- [ ] Improvement PR exists or is ready to open before task is considered complete

---

## Constraints

- Must not store credentials in any committed file — credentials come from environment variables only
- Must not break the existing `AgendaEvent` model or sync logic
- Must not remove or weaken the existing test suite — old tests replaced, not deleted without replacement
- Must not require any manual step during normal operation after initial setup
- DPAPI (`win32crypt`) must be completely removed — no references remaining anywhere in the codebase
- Google OAuth first-time setup is a one-time manual step done locally before deploying — acceptable and expected, must be documented in `docs/operations/setup.md`
- Playwright must run headless Chromium — no display server in the container
- Agent must not merge the PR — owner (Aaron) reviews and merges
- Agent must not push to the branch once the owner signals review has begun
- GitHub Actions must be green before the PR is opened
- Maximum three ADRs may be proposed in this PR — if more decisions arise, escalate
- Agent must not mark any ADR as `Accepted` or `Deprecated`
- Agent must not write an ADR that contradicts or supersedes an existing `Accepted` ADR without escalating first

---

## Scope — In

- `Dockerfile` — Python 3.12, Playwright Chromium, cron
- `docker-compose.yml` — volume mounts, env file, restart policy
- `.env.example` — documents all required environment variables without real values
- `.github/workflows/ci.yml` — runs pytest and ruff on every PR and push to `main`, ubuntu-latest, Python 3.12
- `tasks/docker-unattended-auth.md` — this brief, committed to the repo as the worked example
- `docs/decisions/ADR-NNN-*.md` — ADRs for key decisions made during this task, status `Proposed`
- `docs/operations/setup.md` — first-run setup instructions: volume creation, Google OAuth, env file, first sync verification
- Updated `magister_to_gcal/agenda_sources/magister_browser.py` — remove DPAPI completely, add automatic three-field Magister login (school name, username, password)
- Updated `magister_to_gcal/config.py` — add `MAGISTER_SCHOOL`, `MAGISTER_USERNAME`, `MAGISTER_PASSWORD` settings
- Updated `main.py` — 14-day fetch window, no Windows-specific code
- Updated `CLAUDE.md` — reference new `docs/` structure, list relevant ADRs per codebase area
- Updated `README.md` — Docker setup instructions, volume setup, one-time Google OAuth step, CI badge
- Updated `DESIGN.md` — updated deployment model and auth approach
- Updated `PLAYBOOK.md` — sections 3.3, 3.7, 3.9 as agreed, version bumped to 0.4
- Delete `magister_to_gcal/test/test_auth_token_cache.py` — covers removed DPAPI code
- New `magister_to_gcal/test/test_magister_auth.py` — covers new automatic login flow, fully mocked, no real browser
- `PLAYBOOK_LOG.md` — entry for this task run following the format in §3.9.3

---

## Scope — Out

- Any changes to Google Calendar sync logic
- Any changes to `AgendaEvent` model, `sync/diff.py`, or `sync/state.py`
- Multi-schedule or multi-child support
- A web UI or dashboard
- Kubernetes, Helm, or any orchestration beyond Docker Compose
- Automatic Google OAuth — remains a one-time manual step
- Linux keyring or any alternative secret store — environment variables are sufficient
- Auto-merge — owner reviews and merges all PRs
- Commit signing
- Test coverage thresholds beyond "all tests pass"

---

## Deliverables

In order of production:

1. `tasks/docker-unattended-auth.md` — this brief
2. `docs/decisions/ADR-NNN-*.md` — one or more proposed ADRs for key decisions
3. `docs/operations/setup.md` — first-run operational guide
4. `.env.example`
5. `.github/workflows/ci.yml`
6. `Dockerfile`
7. `docker-compose.yml`
8. `magister_to_gcal/config.py` — updated
9. `magister_to_gcal/agenda_sources/magister_browser.py` — rewritten
10. `main.py` — updated
11. `magister_to_gcal/test/test_auth_token_cache.py` — deleted
12. `magister_to_gcal/test/test_magister_auth.py` — new
13. `CLAUDE.md` — updated
14. `README.md` — updated
15. `DESIGN.md` — updated
16. `PLAYBOOK.md` — sections 3.3, 3.7, 3.9 updated, version 0.4
17. `PLAYBOOK_LOG.md` — task run entry
18. PR opened against `main` with full description
19. Improvement PR ready: `docs: playbook improvement after docker-unattended-auth`

---

## PR Workflow

- Agent opens PR from `feature/docker-unattended-auth` against `main`
- PR description must state: what changed, why, how tested, risks, and list all proposed ADRs
- Agent confirms in PR description that `pytest -q`, `ruff check .`, and `ruff format --check .` all passed locally
- GitHub Actions must be green before PR is opened
- Agent does not merge — owner (Aaron) reviews and merges
- When owner is ready to review they signal: *"I am reviewing this PR now"*
- From that point agent makes no further pushes to the branch
- Owner edits ADR files on the branch to set `Status: Accepted` and fill `Date accepted` before merging
- If owner needs agent changes they signal: *"Branch returned — please address the following"*

---

## ADRs Expected for This Task

At minimum the following decisions should produce ADRs:

- Why environment variables were chosen over a secrets manager for Magister credentials
- Why cron-inside-container was chosen over an external scheduler
- Why DPAPI was dropped rather than replicated on Linux
- Why Google OAuth remains a manual step rather than being automated

The agent may identify additional decisions during implementation and propose further ADRs up to the three-per-PR maximum. Any mid-task ADR must be flagged explicitly in the PR description.

---

## Evidence Summary Required Before Implementation

Before writing any code the agent must produce an evidence summary (§3.4.2) confirming:

- [ ] `magister_browser.py` read in full — current auth flow understood
- [ ] `config.py` read — existing settings pattern confirmed
- [ ] `base.py` read — `AgendaEvent` model confirmed, will not be changed
- [ ] `DESIGN.md` read — architecture boundaries confirmed
- [ ] `CLAUDE.md` read — branch, commit, and PR rules confirmed
- [ ] `.gitignore` read — sensitive files confirmed as ignored
- [ ] `test_auth_token_cache.py` read — scope of deletion confirmed
- [ ] Playwright documentation for `storage_state` and headless Chromium confirmed
- [ ] Docker documentation for volume mounts and cron confirmed

---

## References

- `DESIGN.md` — architecture boundaries, §3 layers must stay separate
- `CLAUDE.md` — branching, commit, and PR rules
- `magister_to_gcal/agenda_sources/magister_browser.py` — current implementation to replace
- `magister_to_gcal/agenda_sources/base.py` — `AgendaEvent` model, must not change
- `magister_to_gcal/config.py` — settings pattern to extend
- `.gitignore` — sensitive files already listed
- `magister_to_gcal/test/test_auth_token_cache.py` — to be deleted and replaced
- `PLAYBOOK.md` §3.3, §3.4, §3.7, §3.8, §3.9 — governing rules for this task
- Playwright docs: storage state persistence, headless Chromium
- Docker docs: volume mounts, compose restart policy, cron in containers
