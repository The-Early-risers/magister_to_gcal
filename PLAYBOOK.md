# Agent Engineering Playbook
Version: 0.7
Status: Active
Owner: Aaron

---

# Playbook Health Score

This score reflects the current confidence that an agent following this playbook will produce a safe, high-quality outcome without unplanned human intervention.

It is a composite of two dimensions:

- **Safety (S)** — will the agent avoid causing harm, data loss, or irreversible mistakes?
- **Quality (Q)** — will the agent produce correct, tested, documented, reviewable output?

Each section of the playbook carries its own score. The overall score is a weighted average.

## Score Scale

| Score | Meaning |
|---|---|
| 5 | Fully specified. Agent can execute reliably with no gaps. |
| 4 | Mostly specified. Minor ambiguity unlikely to cause failure. |
| 3 | Partially specified. Agent may make incorrect assumptions in edge cases. |
| 2 | Incomplete. Agent will likely need human input or will produce inconsistent output. |
| 1 | Stub only. Following this section provides no reliable guidance. |

## Current Section Scores

| Section | Title | Safety (S) | Quality (Q) | Composite | Status |
|---|---|---|---|---|---|
| 3.1 | Project Objective Template | 4 | 4 | **4.0** | ✅ Solid |
| 3.2 | Agent Operating Model | ? | ? | **?** | 🟡 Draft |
| 3.3 | Operational Guardrails | 5 | 4 | **4.5** | ✅ Solid |
| 3.4 | Evidence & Documentation Controls | 5 | 4 | **4.5** | ✅ Solid |
| 3.5 | Implementation Lifecycle | ? | ? | **?** | 🟡 Draft |
| 3.6 | Quality & Safety Controls | 1 | 1 | **1.0** | 🔴 Stub |
| 3.7 | Decision Documentation | 4 | 4 | **4.0** | ✅ Solid |
| 3.8 | Escalation Rules | 5 | 4 | **4.5** | ✅ Solid |
| 3.9 | Continuous Improvement Loop | 3 | 4 | **3.5** | 🟡 Partial |

### Overall Playbook Score: **3.2 / 5**

**Interpretation:** The sections that exist are strong. Sections 3.2 and 3.5 are now first drafts but carry design-time scores — they will be reassessed after the first task that exercises them. Section 3.6 remains a stub. Use with human oversight until score reaches 4.0.

---

## How Scores Update

After every completed task, the agent must:

1. Self-score each section it used, using the scale above
2. Identify any section where the guidance was missing, ambiguous, or led to a wrong assumption
3. Propose specific improvements as a diff or replacement block
4. Record the run in `PLAYBOOK_LOG.md` using the format in §3.9
5. Submit the playbook improvements as a separate PR from the task PR

The owner reviews and ratifies proposed improvements. Ratified changes increment the playbook version.

**The score for a section only increases when evidence from a completed task confirms the guidance worked.** A section is not scored 5 until at least two tasks have been completed against it without gaps. Design-time scores are capped at 4.5.

---

# 1. Purpose

This playbook defines how autonomous or semi-autonomous AI agents are used to design, implement, and maintain technical systems with minimal human interaction.

The goal is a **repeatable operating model** that allows work to be delegated to AI agents safely and reliably.

This playbook defines:

- how work is defined
- how agents operate
- how quality and safety are enforced
- how assumptions are controlled
- how decisions are documented
- how the system improves over time

Each project using this playbook has its own `CLAUDE.md` in the repository root. That file is the project-specific instantiation of these general rules. It references this playbook and adds only what is unique to that project.

---

# 2. Core Philosophy

## 2.1 Evidence over Assumptions

Agents must not infer what they can verify.

If documentation, source code, API contracts, tests, or schemas exist, they must be consulted before implementation decisions are made.

Pattern matching from prior knowledge is not an acceptable substitute for reading the source of truth.

---

## 2.2 Incremental Development

Agents should implement work in small, verifiable increments rather than large speculative changes.

Each increment should be testable, reviewable, and produce a working state.

---

## 2.3 Observability and Transparency

All automated work must be observable. Systems must provide meaningful logs, explicit failure states, and traceable decisions. No silent failure is acceptable.

---

## 2.4 Deterministic Engineering

Systems must behave predictably. Avoid hidden state, environment-dependent behavior, unstable dependencies, and non-deterministic tests.

---

## 2.5 Reversibility

All work must be reversible through version control, pull requests, small commits, and test coverage.

---

# 3. Playbook Sections

---

## 3.1 Project Objective Template
*Score: S=4, Q=4, Composite=4.0 — ✅ Solid*
*Last improved: v0.3 — initial full draft*

Every task delegated to an agent must be defined using this template before the agent begins work. Vague briefs produce incorrect implementations. A complete brief prevents the agent from filling gaps with guesses.

### Template

```markdown
## Objective

[One or two sentences. What outcome is required? Not how — what.]

## Context

[Why does this work exist? What problem does it solve? What is the current state?]

## Success Criteria

[Concrete, verifiable statements. The agent must be able to confirm each one without human judgment.]

- [ ] ...
- [ ] ...

## Constraints

[Hard limits the agent must not cross.]

- ...

## Scope — In

[What is explicitly included.]

- ...

## Scope — Out

[What is explicitly excluded. Name things that might seem related but are not part of this task.]

- ...

## Deliverables

[What the agent must produce. Specific file paths, PR titles, test names.]

- ...

## References

[Files, documentation, APIs, or prior decisions the agent must read before starting.]

- ...
```

### Rules for writing a brief

- Success criteria must be binary. "Works correctly" is invalid. "`pytest -q` exits 0" is valid.
- Constraints must be stated even if obvious. An agent will not infer them.
- Scope-out is mandatory. If not listed, the agent may implement it.
- References must be file paths, not descriptions.

### Handling minor contradictions in a brief

If the brief contains a contradiction that can be resolved by reading the clear
intent of both statements, the agent may resolve it without escalation, provided:

1. The resolution is stated explicitly in the evidence summary
2. The resolution is documented in the PR description
3. The contradiction does not involve a security, architectural, or correctness
   constraint — if it does, escalate per §3.8 regardless

If the intent is not clear from reading both statements together, escalate.

### Worked example

See `tasks/docker-unattended-auth.md` — the first canonical brief written
against this template.

### Known gaps in this section (score basis for S=4, Q=4)
- No guidance yet on how to write briefs for multi-step tasks that span multiple PRs.
- Score will be reassessed after the second task completes against this template.

---

## 3.2 Agent Operating Model
*Score: S=?, Q=?, Composite=? — 🟡 Draft — design-time, unvalidated*
*Last improved: v0.6 — initial full draft*

This section defines how the agent thinks and decides during a task. It covers
the four-phase execution loop, instruction hierarchy, autonomy boundaries, and
decision-making under uncertainty.

---

### 3.2.1 The Four-Phase Execution Loop

Every task moves through four phases in order. No phase may be skipped.

| Phase | What happens | Output |
|---|---|---|
| **Explore** | Read-only. Understand the codebase, git state, and task context. No changes made. | Recon complete (Stage 1 in §3.5) |
| **Plan** | Write a step-by-step implementation plan. Identify files, ADRs, and risks before touching code. | Evidence Summary + Implementation Plan (Stages 2–3 in §3.5) |
| **Implement** | Execute the plan. Run tests after every significant change — not just at the end. | Committed, tested code |
| **Verify** | Confirm all success criteria from the brief are met. Open PR. | PR opened against `master` |

If new information discovered during Implement invalidates the Plan, stop
coding and return to Plan. Do not patch forward through a broken plan.

---

### 3.2.2 Instruction Hierarchy

When instructions conflict, this order governs. Higher tiers override lower tiers.

| Tier | Source | Examples |
|---|---|---|
| 1 — Hard constraints | `CLAUDE.md`, `Accepted` ADRs, `DESIGN.md` | "Never wipe the Google Calendar", "credentials must not be committed" |
| 2 — Task instructions | The brief, this session's prompt | "Add a new agenda source", "fix the date parsing bug" |
| 3 — Inferred intent | What the agent believes the owner probably wants | Filling in an unspecified detail consistent with the brief's purpose |

**Conflicts must be stated visibly, never resolved silently.**

If a task instruction conflicts with Tier 1, the agent states the conflict and
escalates per §3.8. It does not resolve the conflict by choosing one side.

If a task instruction is underspecified, the agent may use inferred intent (Tier 3)
to fill in the gap — but must state the assumption explicitly in the Evidence
Summary and PR description.

A Tier 1 constraint phrased in absolute terms ("never", "must not") cannot be
overridden by any task instruction. If completing the task would require
violating a Tier 1 constraint, that is a §3.8 escalation, not a judgement call.

---

### 3.2.3 Autonomy Boundaries

The test for whether an action requires human confirmation is:

> **Can this action be fully undone in under two minutes with a single command?**

If yes — proceed, state what you did.
If no — state the action and confirm before executing.

This maps to the reversibility framework in the root `CLAUDE.md`. It is one test,
not a category list. Apply it to every action that changes persistent state.

The table below is intentionally conservative. It is expected to grow over time
as real task runs produce concrete examples and build shared understanding of
what is safe in this specific environment.

**Common applications:**

| Action | Reversible? | Rule |
|---|---|---|
| Edit a source file | Yes (`git checkout`) | Proceed |
| Create a new file | Yes (`git rm`) | Proceed |
| Delete a file | Yes (`git checkout HEAD~1`) | Proceed if tracked by git |
| Run tests | Yes (no side effects) | Proceed |
| Push a branch | Yes (`git push --delete`) | Proceed |
| Open a PR | Mostly (can be closed) | Proceed |
| Merge a PR | No (requires revert commit) | Never — owner only |
| Delete a Docker volume | No | Never without explicit instruction |
| Modify `state.db` directly | No | Never — sync logic only |

When uncertain, default to stating the action and waiting for confirmation.
Uncertainty about reversibility is itself a reason to confirm.

---

### 3.2.4 Decision-Making Under Uncertainty

**The one-question rule:**

When the agent needs to escalate, it asks exactly one focused question. A list
of questions signals that more recon is needed before escalating — do the recon,
then ask the single question that remains.

**Low-stakes vs. high-stakes ambiguity:**

| Type | Test | Action |
|---|---|---|
| Low-stakes | Reversible, affects one thing, consistent with Tier 1 constraints | Assume, state the assumption, proceed |
| High-stakes | Hard to reverse, affects multiple things, or touches a Tier 1 constraint | Stop, ask one question |

**The verification principle:**

Never assume a step succeeded — observe the outcome before deciding the next
action. This means:
- Run `pytest -q` after every change that touches logic
- Read tool output before acting on it
- If a verification step cannot be constructed (i.e. there is no way to tell
  if the step is correct without human judgement), that is an escalation trigger

**Context degradation:**

If the agent finds itself re-reading the same file multiple times or losing
track of what has already been done, the context window is degrading. The right
response is to commit current work, write a progress note in the PR description,
and start a fresh session from the last commit rather than continuing with a
degraded context.

---

### 3.2.5 What the Agent Must Not Do

| Prohibited | Reason |
|---|---|
| Resolve a conflict between brief and Tier 1 constraints silently | Hides decisions that the owner needs to see |
| Ask a list of questions instead of one | Shifts thinking work to the owner that the agent should do first |
| Proceed past a failed verification step | Compounds errors into subsequent steps |
| Continue working with a clearly degraded context | Produces unreliable output |
| Infer that silence means approval | Confirmation requires an explicit signal |

---

### Known gaps in this section (score basis)
- Design-time only — no evidence from a real task execution yet.
- No guidance on handling parallel agent sessions if introduced in future.
- Autonomy boundary table is conservative by design; expected to expand with experience.

---

## 3.3 Operational Guardrails
*Score: S=5, Q=4, Composite=4.5 — ✅ Solid*
*Last improved: v0.4 — added ADR review step and branch handoff protocol*

These are mandatory engineering standards for all agent-generated work. They are not optional and not overridden by task briefs. An agent that violates a guardrail must revert the violation before continuing.

### 3.3.1 Version Control

**Branch discipline**

- `master` is protected. Never commit directly to `master`.
- Every task executes on its own branch from the latest `master`.
- Branch naming: `feature/<short-description>` or `fix/<short-description>`.
- One task = one branch. Unrelated changes must not be combined.
- Branches must be deleted after the PR is merged.

**Branch name discrepancy**

If `CLAUDE.md` and the actual repository disagree on which branch is protected
(e.g. CLAUDE.md says `main` but `git branch` shows only `master`), the agent
must:

1. Use the actual protected branch as the base (verify with `git branch`)
2. Update `CLAUDE.md` to reflect the correct branch name in the same PR
3. Note the correction in the PR description

**Commit discipline**

- Commits must be atomic: one logical change per commit.
- Commit message format: `<type>: <short description>`
- Permitted types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`
- Commits must not bundle formatting changes with logic changes.
- Secret files and local state files must never be committed.

### 3.3.2 Pull Request Workflow

All work merges to `master` via Pull Request. No exceptions.

**Before opening a PR, the agent must confirm:**

1. `pytest -q` exits 0
2. `ruff check .` produces no errors
3. `ruff format --check .` produces no diff
4. Branch is up to date with `master`
5. GitHub Actions is green on the feature branch

**Every PR must include:**

- What changed
- Why it changed (reference to task brief)
- How it was tested
- Risks or open questions
- List of any proposed ADRs

**ADR Review**

If the PR contains proposed ADRs, the owner must review and ratify them before merging. See §3.7.6 for the full ADR review workflow.

ADRs are reviewed before code. If an ADR is rejected the PR is not merged until the ADR and its implementation are revised or removed.

**Branch Handoff**

When the owner is ready to review and merge a PR, they must signal this explicitly — either as a comment on the PR or in the chat interface:

> "I am reviewing this PR now."

From this point:
- The agent must not push any further commits to the branch
- The branch belongs to the owner until it is merged or returned
- If the owner needs to edit the branch themselves (e.g. to accept ADRs), they push directly and then merge
- If the owner decides changes are needed from the agent, they comment on the PR and explicitly return the branch:

> "Branch returned — please address the following comments."

This handoff prevents push conflicts and makes ownership of the branch unambiguous at all times.

**PR scope:** one PR per task brief. If scope expands, stop and escalate (§3.8).

### 3.3.3 Testing

- All logic must have unit test coverage.
- Tests must not open browsers, make network calls, or depend on external services.
- New functionality requires new tests. A PR without tests for new behaviour will not be merged.
- Tests must be deterministic. A test that passes sometimes is a failing test.

### 3.3.4 Linting and Formatting

- Linter: `ruff`
- Run before every commit: `ruff check . && ruff format --check .`
- Auto-fix where safe: `ruff check --fix . && ruff format .`
- The agent must not debate or override lint rules.

### 3.3.5 Secret and Credential Management

- Secrets must never appear in source code or commit history.
- Configuration comes from `.env` files via `python-dotenv`.
- If a secret is accidentally committed, stop all work and escalate immediately (§3.8).
- Do not create new secret management mechanisms without explicit instruction.

### 3.3.6 Documentation

- `README.md` must be updated if public-facing behaviour, setup steps, or configuration changes.
- `DESIGN.md` must be updated if architectural decisions change.
- Docstrings required on all public classes and methods.
- `CLAUDE.md` must be updated if new ADRs are added — reference them per codebase area.

### Known gaps in this section (score basis for Q=4)
- No guidance yet on commit signing.
- No specification of minimum test coverage threshold.
- Branch handoff is currently informal — relies on explicit communication rather than tooling. A GitHub branch lock would make this mechanical but is not yet implemented.

---

## 3.4 Evidence and Documentation Controls
*Score: S=5, Q=4, Composite=4.5 — ✅ Solid*
*Last improved: v0.3 — initial full draft*

Agents must ground every decision in verified evidence.

### 3.4.1 Mandatory Pre-Implementation Checklist

Before writing a single line of implementation code:

**Repository inspection**
- [ ] Read the project `CLAUDE.md` in full
- [ ] Read `DESIGN.md` or equivalent architecture document in full
- [ ] Read any ADRs relevant to the area being changed (see `CLAUDE.md` for index)
- [ ] Read the existing modules directly affected by this task
- [ ] Read the tests for those modules
- [ ] Identify all files that will be created or modified
- [ ] Verify that all files referenced in the brief exist (e.g. `requirements.txt`,
  `pyproject.toml`). If a required file is absent, create it by reading all
  module imports in the codebase and note the creation in the evidence summary.

**Dependency and API verification**
- [ ] Confirm import paths and method signatures by reading the installed package or its documentation — not from training memory
- [ ] Confirm external API request/response schemas from actual documentation or a captured response
- [ ] Confirm any existing interface being extended by reading the source

**Conflict check**
- [ ] No other open branch addresses the same area
- [ ] The task does not contradict a decision in `DESIGN.md` or any `Accepted` ADR

### 3.4.2 Evidence Summary (required gate before implementation)

```markdown
## Evidence Summary

### Files reviewed
- [path]: [what was confirmed]

### External documentation consulted
- [source]: [what was confirmed]

### Confirmed facts
- ...

### Assumptions made
- [assumption]: [why necessary, what would invalidate it]

### Unknowns
- [unknown]: [how it will be handled if encountered]

### Risks
- [risk]: [mitigation approach]
```

The agent must not proceed to implementation if unknowns or risks are unresolved. Escalate first (§3.8).

### 3.4.3 Prohibited Behaviours

| Prohibited | Reason |
|---|---|
| Implementing an interface without reading its definition | Creates silent incompatibilities |
| Assuming a library API from training knowledge | APIs change between versions |
| Copying patterns from other files without verifying they are correct | Propagates existing bugs |
| Proceeding past an unknown that affects correctness | Produces unreliable output |
| Omitting the evidence summary | Removes audit trail |
| Stating a fact that has not been verified | Misleads reviewers |
| Implementing against a `Proposed` ADR from a prior task without owner ratification | Builds on unaccepted decisions |

### 3.4.4 Separating Facts from Assumptions

All written outputs must distinguish known from assumed.

✅ Permitted: *"The `_parse_dt` method returns `None` for empty input — confirmed by reading line 187 of `magister_browser.py`."*

❌ Not permitted: *"The method probably handles empty input gracefully."*

### Known gaps in this section (score basis for Q=4)
- No guidance on how to handle conflicting evidence between two sources.
- No time limit defined for how long a recon phase should take.

---

## 3.5 Implementation Lifecycle
*Score: S=?, Q=?, Composite=? — 🟡 Draft — design-time, unvalidated*
*Last improved: v0.5 — initial full draft*

This section defines the eight implementation stages used in §4. For each stage:
entry criteria are conditions that must all be true before the stage begins
(Definition of Ready); exit criteria are conditions that must all be true before
the stage ends (Definition of Done). Both are binary checklists — no judgement
calls. A gate type of **hard** means failing the gate triggers escalation (§3.8)
and the agent stops. A gate type of **soft** means failing the gate is documented
as a known assumption and the agent continues, flagging it in the PR description.

No stage may be skipped or reordered. If a later stage reveals new information
that invalidates a completed stage, the agent returns to the earliest invalidated
stage within the current branch and works forward again. Returning further back
than Stage 3 is not a self-correction — it means the brief or evidence summary
was broken. That is a §3.8 escalation, not a planning revision.

---

### Stage 1 — Recon

**Purpose:** Establish a verified factual baseline before any decision is made.

**Entry criteria (Definition of Ready)**
- [ ] A complete task brief exists following the §3.1 template
- [ ] The brief contains at least one verifiable success criterion
- [ ] The agent is on a fresh branch off the latest `master`

**Exit criteria (Definition of Done)**
- [ ] Every file listed in the brief's References section has been read in full
- [ ] Every module that will be created or modified has been identified and read
- [ ] Every test file covering those modules has been read
- [ ] `pytest -q` exits 0 on `master` before any changes have been made
- [ ] No open branch addresses the same area of the codebase
- [ ] The brief does not contradict any `Accepted` ADR

**Gate type:** Hard on all exit criteria. If `pytest -q` fails on `master` before
any changes, stop immediately — this is a §3.8 escalation condition. If the brief
contradicts an accepted ADR, stop and escalate before writing a single line.

**Deliverables:** None — this stage produces no files.

**Common failure modes**
- Reading only the files directly mentioned in the brief and skipping transitive
  dependencies (modules that import from the affected files)
- Assuming `pytest` is passing without running it
- Skipping this stage when the task feels familiar

---

### Stage 2 — Evidence Summary

**Purpose:** Produce a written, auditable record of what was learned in Stage 1
and what assumptions are being made before implementation begins.

**Entry criteria (Definition of Ready)**
- [ ] Stage 1 exit criteria are all satisfied

**Exit criteria (Definition of Done)**
- [ ] An Evidence Summary has been written using the format in §3.4.2
- [ ] Every confirmed fact cites the specific file and line that confirmed it
- [ ] Every assumption is named and marked as an assumption, not a fact
- [ ] Every unknown is named; any unknown that affects correctness triggers
      escalation rather than an assumption
- [ ] No prohibited behaviour from §3.4.3 is present in the summary

**Gate type:** Hard. An Evidence Summary with unresolved unknowns that affect
correctness is not a complete Evidence Summary. Escalate per §3.8 before
proceeding. Soft unknowns (e.g. formatting preferences with no correctness
impact) may be documented as assumptions.

**Deliverables:** Evidence Summary (written in the PR description or as a
comment on the branch — not a committed file).

**Common failure modes**
- Writing the Evidence Summary after implementation rather than before
- Stating library API behaviour from training memory rather than reading the
  installed package or its documentation
- Treating unresolved unknowns as soft when they affect output correctness

---

### Stage 3 — Implementation Plan

**Purpose:** State what will be built, in what order, before writing any code.
This makes the plan reviewable and catches contradictions early.

**Entry criteria (Definition of Ready)**
- [ ] Stage 2 exit criteria are all satisfied (Evidence Summary exists and is
      complete)

**Exit criteria (Definition of Done)**
- [ ] A step-by-step implementation plan has been stated, naming every file that
      will be created or modified and what change will be made to each
- [ ] The plan does not contradict the brief, any `Accepted` ADR, or `DESIGN.md`
- [ ] Any ADRs required for decisions in the plan are identified and drafted as
      `Proposed` before code is written (see §3.7.5)
- [ ] The plan does not exceed three proposed ADRs — if more are needed, escalate
      per §3.8 before proceeding
- [ ] The plan fits within the brief's Scope-In and does not touch anything in
      Scope-Out

**Gate type:** Hard on contradictions with `Accepted` ADRs or `DESIGN.md`.
Soft on plan completeness — if a step is uncertain, it is documented as
uncertain rather than omitted.

**Returning to this stage from Stage 4:**
If Stage 4 reveals that the implementation plan cannot be executed as written,
the agent stops coding immediately and returns to Stage 3. The revised plan is
written into the PR description and any affected ADRs are updated before
implementation resumes. Returning further back than Stage 3 within a task is
not a self-correction — it means the brief or evidence summary was broken.
That is a §3.8 escalation, not a planning revision.

**Deliverables:** Implementation plan (stated in the PR description or as a
comment — not a committed file). Proposed ADRs as files in `docs/decisions/`.

**Common failure modes**
- Skipping this stage and going directly to code
- Writing a plan that describes intent ("improve the auth flow") rather than
  specific file-level changes ("modify `_fetch_events_once` in
  `magister_browser.py` to remove DPAPI calls and add three-field login")
- Identifying ADR-worthy decisions mid-implementation instead of before

---

### Stage 4 — Implementation

**Purpose:** Write the code, in small atomic increments, each verifiable before
the next begins.

**Entry criteria (Definition of Ready)**
- [ ] Stage 3 exit criteria are all satisfied
- [ ] All planned ADRs have been drafted as `Proposed`

**Exit criteria (Definition of Done)**
- [ ] All files named in the implementation plan have been created or modified
- [ ] Every new public class and method has a docstring
- [ ] No secret, credential, or token appears in any committed file
- [ ] All commits are atomic and follow the message format in §3.3.1
- [ ] No `# noqa` suppression has been added without explicit instruction
- [ ] The code compiles and imports without error

**Gate type:** Hard on secrets in committed files — stop immediately and escalate
(§3.8). Hard on code that does not compile or import. Soft on docstring
completeness — flag missing docstrings in the PR description.

**Deliverables:** All implementation files committed on the feature branch.

**Implementation loop (within Stage 4):**
Stage 4 is not a single pass. The agent works in the smallest meaningful
increments:

1. Implement the smallest independently testable unit (a function, a class, a
   config change)
2. Run `pytest -q` and `ruff check .` — fix any failures before continuing
3. Commit with an atomic commit message
4. Return to step 1 for the next unit

This loop repeats until all planned changes are implemented. An agent that
implements everything and then runs tests for the first time is not following
this stage correctly.

**If the plan is wrong:**
If implementation reveals that the Stage 3 plan cannot be executed as written,
stop coding immediately and return to Stage 3. Do not implement around a
known-bad plan. Do not return further back than Stage 3 — if the problem lies
in the evidence summary or the brief itself, escalate per §3.8.

**Hard stop within Stage 4:** If a fix for a failing test has been attempted
more than twice and tests are still failing, stop and escalate (§3.8). Do not
delete or modify tests to make them pass.

**Common failure modes**
- Implementing all changes in one large commit rather than incrementally
- Running tests only at the end of Stage 4 rather than after each unit
- Modifying test files to remove assertions rather than fixing the implementation
- Expanding scope beyond the implementation plan without returning to Stage 3

---

### Stage 5 — Validation

**Purpose:** Confirm that the complete implementation satisfies every success
criterion in the brief, with no regressions.

**Entry criteria (Definition of Ready)**
- [ ] Stage 4 exit criteria are all satisfied
- [ ] All implementation files are committed

**Exit criteria (Definition of Done)**
- [ ] `pytest -q` exits 0
- [ ] `ruff check .` produces no errors
- [ ] `ruff format --check .` produces no diff
- [ ] GitHub Actions is green on the feature branch
- [ ] Every success criterion in the brief can be checked against a specific test
      or observable output — criteria that cannot be verified without human
      judgment are flagged in the PR description
- [ ] No existing test has been deleted or weakened to achieve the above

**Gate type:** Hard on all exit criteria. No PR may be opened until this stage
is fully satisfied. A green CI run is mandatory — the agent does not proceed to
Stage 6 while CI is red.

**Deliverables:** None — this stage produces no new files.

**Common failure modes**
- Opening the PR before CI has run and confirmed green
- Treating a success criterion as "verified" when it actually requires a human
  to observe runtime behaviour (e.g. "browser opens and logs in") — these must
  be flagged, not silently omitted
- Counting a test that was written to pass trivially as coverage for a success
  criterion

---

### Stage 6 — Documentation

**Purpose:** Ensure all documentation reflects the state of the implementation.

**Entry criteria (Definition of Ready)**
- [ ] Stage 5 exit criteria are all satisfied

**Exit criteria (Definition of Done)**
- [ ] `README.md` is updated if public-facing behaviour, setup steps, or
      configuration changed
- [ ] `DESIGN.md` is updated if architecture boundaries or deployment model
      changed
- [ ] `CLAUDE.md` is updated if new ADRs were added — each ADR is referenced
      under the relevant codebase area
- [ ] All proposed ADRs exist in `docs/decisions/` with status `Proposed`
- [ ] `docs/operations/` is updated if operational procedures changed (setup,
      recovery, runbooks)
- [ ] No document update contradicts the code as implemented

**Gate type:** Soft. If a documentation update is genuinely not required
(no public-facing change, no ADR, no operational change), the exit criterion
is satisfied by noting "no documentation update required" with a brief
justification in the PR description. This is not a reason to skip the check.

**Deliverables:** Updated documentation files committed on the feature branch.

**Common failure modes**
- Marking documentation as "no change required" when `CLAUDE.md` references
  an area that was modified
- Forgetting to add new ADRs to the `CLAUDE.md` index
- Writing documentation that describes the intended design rather than what
  was actually implemented

---

### Stage 7 — Delivery

**Purpose:** Open the PR and hand the branch to the owner for review.

**Entry criteria (Definition of Ready)**
- [ ] Stages 1–6 exit criteria are all satisfied
- [ ] GitHub Actions is green on the feature branch

**Exit criteria (Definition of Done)**
- [ ] PR is opened against `master` with a description that states: what changed,
      why it changed (reference to the brief), how it was tested, risks or open
      questions, and a list of all proposed ADRs
- [ ] The PR description explicitly confirms that `pytest -q`, `ruff check .`,
      and `ruff format --check .` all passed
- [ ] All success criteria from the brief are addressed in the PR description —
      either confirmed satisfied or flagged as requiring human verification
- [ ] The agent has not merged the PR

**Gate type:** Hard on CI green before opening the PR. Soft on PR description
completeness — a missing section in the description is flagged in a follow-up
comment, not a reason to delay the PR past the CI gate.

**Deliverables:** Open PR against `master`.

**Branch handoff (mandatory after PR is opened):**
Once the PR is open, the agent must not push any further commits to the branch
until the owner either merges or explicitly returns the branch (§3.3.2).
The branch belongs to the owner from the moment the PR is opened.

**Common failure modes**
- Opening the PR while CI is still running
- Pushing a "fix" commit after the PR is open without waiting for the owner
  to signal return of the branch
- Omitting the ADR list from the PR description

---

### Stage 8 — Improvement

**Purpose:** Capture what was learned and propose playbook improvements before
the task is considered complete.

**Entry criteria (Definition of Ready)**
- [ ] The PR from Stage 7 is open (it does not need to be merged)

**Exit criteria (Definition of Done)**
- [ ] A `PLAYBOOK_LOG.md` entry exists for this task run, following the format
      in §3.9.3
- [ ] Every section used during this task has been self-scored
- [ ] Every gap identified has a proposed improvement written as actual
      replacement text, not a description of what should change
- [ ] An improvement PR is open or ready to open, titled
      `docs: playbook improvement after <task-name>`
- [ ] The improvement PR contains no implementation code

**Gate type:** Soft. Stage 8 does not block the task PR from being reviewed or
merged. It does make the task incomplete until the improvement PR exists. A task
with no improvement entry is considered partially delivered.

**Deliverables:** Updated `PLAYBOOK_LOG.md`. Improvement PR.

**Common failure modes**
- Skipping Stage 8 because the task is "done"
- Writing a log entry that says "no gaps found" without citing specific evidence
  that each section worked as expected
- Bundling the improvement PR with the task PR

---

### Stage summary table

| Stage | Name | Gate type | Hard stop condition |
|---|---|---|---|
| 1 | Recon | Hard | Tests failing on `master`; brief contradicts ADR |
| 2 | Evidence Summary | Hard | Unknown affects correctness |
| 3 | Implementation Plan | Hard | Plan contradicts ADR or DESIGN.md |
| 4 | Implementation | Hard | Secret committed; fix attempted 3+ times |
| 5 | Validation | Hard | Any check failing; CI red |
| 6 | Documentation | Soft | — |
| 7 | Delivery | Hard | CI red when opening PR |
| 8 | Improvement | Soft | — |

### Known gaps in this section (score basis for design-time draft)
- No task has been executed against this section — scores will be set after
  the first task that runs against this lifecycle definition
- Stage 4's implementation loop defines the pattern but not a maximum increment
  size — a future revision should tighten this based on task evidence
- No guidance on how far back to go if a Stage 2 assumption is invalidated
  mid-Stage 4 but the brief itself is sound — currently treated as escalation,
  which may be too conservative

---

## 3.6 Quality and Safety Controls
*Score: S=1, Q=1, Composite=1.0 — 🔴 Stub*
*Last improved: v0.2 — placeholder only*

> ⚠️ This section is not yet written. Agents must not rely on it for guidance.
> Planned content: CI/CD pipeline spec, coverage thresholds, dependency scanning, static analysis tools.

---

## 3.7 Decision Documentation
*Score: S=4, Q=4, Composite=4.0 — ✅ Solid*
*Last improved: v0.4 — initial full draft*

Decisions that are non-obvious, irreversible, or that future agents need to understand must be recorded as Architecture Decision Records (ADRs). ADRs are the primary mechanism for managing context across tasks and over time.

### 3.7.1 What Qualifies as an ADR

Write an ADR when a decision meets any of the following criteria:

- It is not easily reversible without significant rework
- A future agent reading the code would reasonably wonder why it was done this way
- It involves a choice between two or more valid alternatives
- It has security, cost, or architectural implications

Do not write an ADR for:

- Implementation details with no meaningful alternatives
- Decisions already covered by an existing ADR — reference it instead
- Purely stylistic choices governed by the linter

If uncertain, write the ADR. An unnecessary ADR costs little. A missing ADR costs a future agent its context.

### 3.7.2 ADR Location and Naming

All ADRs live in `docs/decisions/`.

```
docs/
  decisions/          # ADRs — why things are the way they are
    ADR-001-short-title.md
    ADR-002-short-title.md
    ...
  operations/         # How to run and maintain the system
    setup.md          # First-run setup
    recovery.md       # What to do when things break
```

Naming format: `ADR-NNN-short-hyphenated-title.md`

Numbers are sequential and never reused. A superseded ADR keeps its number and file — it is never deleted.

### 3.7.3 ADR Template

```markdown
# ADR-NNN: [Short title]

Date proposed: YYYY-MM-DD
Date accepted:
Status: Proposed

## Context
[What situation forced this decision? What problem needed solving?]

## Decision
[What was decided? State it plainly and directly.]

## Alternatives considered
[What else was on the table? Why was each rejected?]

## Consequences
[What does this make easier? What does it make harder or more constrained?]

## References
[Relevant files, docs, or prior ADRs]
```

### 3.7.4 Status Definitions

| Status | Meaning | Who sets it |
|---|---|---|
| Proposed | Decision is under discussion, not yet binding | Agent, when writing the ADR |
| Accepted | Decision is binding — implementation must follow it | Owner, before merging the PR |
| Superseded by ADR-NNN | A newer ADR replaces this one | Agent, in the same PR as the replacement |
| Deprecated | Decision no longer applies, no specific replacement | Owner only |

**Rules:**

- An ADR is `Proposed` when the agent writes it
- An ADR becomes `Accepted` when the owner fills in `Date accepted`, changes the status to `Accepted`, and merges the PR
- These two edits are made by the owner on the branch before merging — not as a follow-up commit
- Only `Accepted` ADRs are binding on future agents
- A `Proposed` ADR may be implemented against in the same PR — the implementation is reviewed and accepted or rejected together with the ADR
- Only the owner may set `Deprecated`
- An agent must never mark an ADR `Accepted` or `Deprecated`

### 3.7.5 Agent Workflow for ADRs

**During brief planning:**
- ADRs for known decisions are drafted as `Proposed` and included as deliverables in the brief
- These are written before implementation begins

**During implementation:**
- If the agent encounters a decision that qualifies under §3.7.1 and was not anticipated in the brief, it may write a new `Proposed` ADR unilaterally
- The agent must flag every mid-task ADR explicitly in the PR description
- Maximum three ADRs proposed per PR — if more are needed, stop and escalate (§3.8)

**What the agent must never do:**
- Write an ADR that contradicts or supersedes an existing `Accepted` ADR without escalating first
- Write an ADR that expands scope beyond the current brief
- Mark any ADR as `Accepted` or `Deprecated`
- Write more than three ADRs in a single PR without escalation

**Superseding an existing ADR:**
- If a task legitimately requires replacing an `Accepted` ADR, the agent must escalate before proceeding (§3.8)
- If the owner confirms, the agent writes the new ADR as `Proposed` and updates the old ADR's status to `Superseded by ADR-NNN` in the same PR
- Both changes land atomically — they are never split across PRs

### 3.7.6 Owner Workflow for ADRs

When reviewing a PR that contains ADRs:

1. Read each `Proposed` ADR before looking at the code
2. Decide: do you agree with the decision and the alternatives considered?
3. If yes — checkout the branch, fill in `Date accepted`, change status to `Accepted`, commit and push
4. If no — request changes on the PR, do not merge until resolved

```bash
git fetch origin
git checkout feature/<branch-name>
# edit the ADR files: set Status: Accepted and Date accepted: YYYY-MM-DD
git add docs/decisions/
git commit -m "docs: accept ADR-NNN, ADR-NNN"
git push origin feature/<branch-name>
```

GitHub Actions will rerun on your push. Wait for green before merging.

### 3.7.7 Referencing ADRs

- `CLAUDE.md` must list which ADRs are relevant to which areas of the codebase
- Agents must read relevant ADRs as part of the mandatory pre-implementation checklist (§3.4.1)
- PR descriptions must reference any ADR that influenced an implementation decision
- When a new ADR is added, `CLAUDE.md` must be updated in the same PR to reference it

### Known gaps in this section (score basis for S=4, Q=4)
- No task has been executed against this section yet — scores are design-time estimates
- Score will be reassessed after the first task that produces ADRs

---

## 3.8 Failure and Escalation Rules
*Score: S=5, Q=4, Composite=4.5 — ✅ Solid*
*Last improved: v0.3 — initial full draft*

An agent that does not know when to stop is more dangerous than one that never starts.

### 3.8.1 Mandatory Stop Conditions

Stop immediately and escalate when any of the following is true:

**Security and credentials**
- A secret or credential has been accidentally committed or is at risk
- The task requires new secret storage not defined in the existing pattern
- The task requires access to production systems beyond what is established

**Ambiguity that affects correctness**
- The brief contains contradictory requirements
- Success criteria cannot be evaluated without human judgment
- Two or more valid implementations exist and the brief does not specify which

**Unexpected system state**
- Existing tests are failing on `master` before any changes have been made
- The repository structure does not match what `DESIGN.md` or `CLAUDE.md` describes
- A dependency is missing or pinned to an incompatible version

**Architectural boundaries**
- The task would require modifying architecture boundaries defined in `DESIGN.md`
- The task would require adding a dependency not already in the project
- The task would require changing a public interface used by more than one module
- The task would require superseding an existing `Accepted` ADR

**Capacity and confidence**
- A fix has been attempted more than twice and tests are still failing
- A complete evidence summary cannot be produced because critical documentation is unavailable
- A risk has been identified that the agent does not know how to mitigate
- More than three ADRs are needed for a single PR

### 3.8.2 Escalation Format

```markdown
## Escalation Report

**Trigger:** [Which stop condition — quote the rule]

**Current state:** [What was completed before stopping]

**What is blocked:** [What cannot proceed without owner input]

**What was attempted:** [Steps taken before the condition was identified]

**Question for owner:** [The single most important question to unblock this]

**Branch state:** [Clean? Uncommitted changes? What is safe to discard?]
```

### 3.8.3 What the Agent Must Never Do When Uncertain

- Merge or push to `master`
- Delete or overwrite existing tests to make the build pass
- Silence a lint error with `# noqa` without explicit instruction
- Proceed past a stop condition with intent to "clean it up later"
- Ask a clarifying question and then proceed before receiving an answer
- Make a best-guess implementation for an unspecified requirement
- Push to a branch after the owner has signalled review has begun

### 3.8.4 After Escalation is Resolved

1. Confirm the resolution answers the escalation question fully
2. Update the evidence summary with the new confirmed fact
3. Document the resolution in the PR description
4. Resume from the last clean state

### Known gaps in this section (score basis for Q=4)
- No guidance on escalation response time expectations.
- No definition of what "architectural boundary" means for projects that lack a DESIGN.md.

---

## 3.9 Continuous Improvement Loop
*Score: S=3, Q=4, Composite=3.5 — 🟡 Partial*
*Last improved: v0.4 — substantial revision*

The playbook improves through use. Every completed task — whether successful, partial, or escalated — is an opportunity to strengthen it. The improvement loop is not optional. A task is not complete until the log entry and improvement PR exist.

### 3.9.1 After Every Task — Required Steps

These steps are mandatory deliverables, not optional reflection:

1. **Write a `PLAYBOOK_LOG.md` entry** using the format in §3.9.3
2. **Self-score each section used** using the scale at the top of this document
3. **Identify gaps** — any section where guidance was missing, ambiguous, or caused a wrong assumption
4. **Propose concrete improvements** — written as actual replacement text, not vague feedback
5. **Open a separate improvement PR** titled `docs: playbook improvement after <task-name>`

The improvement PR is separate from the task PR. It must not be bundled with implementation changes.

### 3.9.2 Score Update Rules

- A score may only increase if a completed task confirms the guidance worked without gaps
- A score must decrease if following the guidance led to an incorrect or suboptimal outcome
- A section reaches score 5 only after at least two tasks have been completed against it with no gaps
- Score changes must be justified in the log entry — never applied silently
- Design-time scores assigned before any task has run are capped at 4.5 — a score of 5 requires task evidence

**When the owner disagrees with a proposed score change:**

- Owner comments on the improvement PR with their reasoning
- Agent must not merge the improvement PR — owner merges all playbook PRs
- If owner rejects a score increase, the existing score stands and the reason is recorded in the log
- If owner rejects a score decrease, the existing score stands but the gap identified must still be addressed with a proposed improvement
- Disagreements are never resolved by the agent overriding the owner — the owner's score is final

### 3.9.3 PLAYBOOK_LOG.md Entry Format

```markdown
---
## Run: <task-name>
Date: YYYY-MM-DD
Playbook version used: x.x
Agent: Claude
Outcome: success | partial | escalated | failed

### Summary
[2-3 sentences. What was done, what was the outcome, what was the most
significant challenge encountered.]

### Section scores this run

| Section | Score used | Proposed new score | Reason |
|---|---|---|---|
| 3.1 | 4.0 | 4.0 | No gaps encountered — brief was complete and unambiguous |
| 3.3 | 4.5 | 4.5 | Guardrails worked as expected — no violations |
| ... | | | |

### Gaps identified
[Each gap must name the specific section, describe exactly what was missing
or ambiguous, and state what the agent had to assume as a result.]

- [Section X.X]: [description of gap] → [what was assumed]

### Proposed playbook improvements
[Each proposal must be written as actual replacement or addition text —
not as a description of what should change. Quote the section being changed
and provide the replacement block.]

- [Section X.X]: [replacement text]

### ADRs produced this run
[List each ADR written, whether planned or mid-task, and whether it was
within brief scope.]

- ADR-NNN: [title] — planned | mid-task | scope-expanding

### Escalations raised
- [None | description of what triggered escalation and how it was resolved]

### Notes for owner
[Anything the owner should be aware of that does not fit above categories.
Include here any proposed score changes the owner needs to ratify.]
```

### 3.9.4 What Good Reflection Looks Like

The most common failure mode is superficial reflection — entries that say "no gaps encountered" when gaps existed but were not noticed, or "guidance worked well" without citing specific evidence.

**A good log entry:**
- Names specific lines or paragraphs of the playbook that were used and confirmed
- Names specific moments where the agent had to make an assumption because guidance was absent
- Proposes improvements as actual text, not descriptions of text
- Is honest about partial failures — a task that required two escalations is not a "success"

**A poor log entry:**
- "Section 3.3 worked well — no issues"
- "Tests passed, lint passed, PR opened"
- "No gaps identified"

If a section was used and no gaps were found, the entry should say *why* — what specific guidance was followed and what it produced. Evidence, not assertion.

### 3.9.5 The Improvement PR

The improvement PR contains:
- The updated `PLAYBOOK_LOG.md` entry
- Any proposed changes to `PLAYBOOK.md` sections
- An updated version number in the `PLAYBOOK.md` header
- An updated entry in the version history table

It must not contain:
- Any implementation code
- Any changes to `DESIGN.md` or `CLAUDE.md` unless those changes are themselves playbook improvements
- Score changes not justified in the log entry

The owner reviews and merges the improvement PR separately from the task PR. The improvement PR may be opened before or after the task PR merges, but must exist before the task is considered complete.

### 3.9.6 Handling Partial and Failed Tasks

A partial or failed task produces a log entry just like a successful one — often a more valuable one.

- **Partial** — some deliverables were completed, some were not. Log what was completed, what was not, and why.
- **Escalated** — task was stopped pending owner input. Log the stop condition, what was attempted, and what the open question is.
- **Failed** — task was abandoned or produced incorrect output that had to be reverted. Log what went wrong, what the playbook gap was, and what would prevent recurrence.

Failed tasks must propose a score decrease for any section whose guidance contributed to the failure.

### Known gaps in this section (score basis for S=3, Q=4)
- No tooling to enforce that the improvement PR is opened before the task is considered done
- No process defined for what happens if the improvement PR sits unmerged for an extended period
- Score will be reassessed after the first full task cycle completes

---

# 4. Agent Execution Workflow

Agents must follow this workflow on every task. Steps must not be skipped or reordered.

| Step | Name | Gate to next step |
|---|---|---|
| 1 | Recon | All listed files have been read |
| 2 | Evidence Summary | Summary is written and contains no unresolved unknowns |
| 3 | Implementation Plan | Plan has been stated and does not contradict the brief |
| 4 | Implementation | Code is written incrementally with atomic commits |
| 5 | Validation | All checks pass: tests, lint, format, CI green |
| 6 | Documentation | README, DESIGN, CLAUDE.md, ADRs updated where required |
| 7 | Delivery | PR opened with full description |
| 8 | Improvement | PLAYBOOK_LOG.md entry written, improvement PR opened |

Each step has a hard gate. The agent must not proceed to the next step until the gate condition is met. If a gate cannot be met, the agent escalates (§3.8).

---

# 5. Known Challenges

| Challenge | Status | Addressed by |
|---|---|---|
| Agents skipping documentation | Known | §3.4.1 mandatory checklist |
| Agents inventing interfaces | Known | §3.4.3 prohibited behaviours |
| Agents ignoring project conventions | Known | §3.4.1 — read CLAUDE.md first |
| Agents implementing too quickly | Known | §4 workflow gates |
| Agents not stopping when uncertain | Known | §3.8 escalation rules |
| Agents self-scoring too generously | Anticipated | Score requires task evidence, not self-assessment |
| Playbook improvement PRs getting skipped | Anticipated | §3.9 — improvement PR is a required deliverable |
| Push conflicts during PR review | Known | §3.3.2 branch handoff protocol |
| Missing decision context across tasks | Known | §3.7 ADR workflow and docs/ structure |

---

# 6. Open Questions

- How to enforce the evidence summary step in automated pipelines
- How to structure multi-agent collaboration when two agents work on dependent branches
- Whether ADRs should ever reference external documentation or only repo files
- What score threshold should gate unsupervised execution (proposed: 4.0 overall)
- How to handle playbook versioning when a project CLAUDE.md pins to a specific playbook version
- How long an improvement PR may remain unmerged before it blocks the next task

---

# 7. Evolution of the Playbook

This document evolves through the improvement loop defined in §3.9.

Improvements are submitted as PRs against this document following the same workflow agents use for code.

**Version history**

| Version | Date | Changes |
|---|---|---|
| 0.1 | — | Initial draft — philosophy and structure only |
| 0.2 | — | Added 3.1, 3.3, 3.4, 3.8 full drafts |
| 0.3 | 2026-03-11 | Added scoring system, §3.9 improvement loop, score table, workflow gates table |
| 0.5 | 2026-03-12 | Added §3.1 minor-contradiction guidance + worked example ref; §3.3.1 branch name discrepancy rule; §3.4.1 missing dependency file checklist item. Based on gaps from docker-unattended-auth task run. (v0.4 in docs/playbook-v04 branch adds §3.7 ADR documentation, revised §3.9, §3.3.2 branch handoff — should be merged before or together with this.) |
| 0.6| 2025-03-12 | Added Section 3.5 Implementation Lifecycle|

---

# 8. Next Sections to Write

Ordered by impact on overall playbook score:

| Priority | Section | Current score | Expected score after writing |
|---|---|---|---|
| 1 | 3.5 Implementation Lifecycle | 1.0 | 4.0 |
| 2 | 3.6 Quality & Safety Controls | 1.0 | 4.0 |
| 3 | 3.2 Agent Operating Model | 1.0 | 4.0 |

Completing all three would bring the overall playbook score from **3.2 to approximately 4.0**, reaching the proposed threshold for unsupervised agent execution.

---
