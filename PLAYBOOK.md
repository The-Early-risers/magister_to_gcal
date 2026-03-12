# Agent Engineering Playbook
Version: 0.5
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
| 3.2 | Agent Operating Model | 1 | 1 | **1.0** | 🔴 Stub |
| 3.3 | Operational Guardrails | 5 | 4 | **4.5** | ✅ Solid |
| 3.4 | Evidence & Documentation Controls | 5 | 4 | **4.5** | ✅ Solid |
| 3.5 | Implementation Lifecycle | 1 | 1 | **1.0** | 🔴 Stub |
| 3.6 | Quality & Safety Controls | 1 | 1 | **1.0** | 🔴 Stub |
| 3.7 | Decision Documentation | 1 | 1 | **1.0** | 🔴 Stub |
| 3.8 | Escalation Rules | 5 | 4 | **4.5** | ✅ Solid |
| 3.9 | Continuous Improvement Loop | 2 | 2 | **2.0** | 🟡 Partial |

### Overall Playbook Score: **2.7 / 5**

**Interpretation:** The sections that exist are strong. The overall score is held down by four stub sections (3.2, 3.5, 3.6, 3.7). An agent following this playbook today is well-protected on safety and guardrails, but has insufficient guidance on operating model, CI/CD, and decision documentation. Use with human oversight until score reaches 4.0.

---

## How Scores Update

After every completed task, the agent must:

1. Self-score each section it used, using the scale above
2. Identify any section where the guidance was missing, ambiguous, or led to a wrong assumption
3. Propose specific improvements as a diff or replacement block
4. Record the run in `PLAYBOOK_LOG.md` using the format in §3.9
5. Submit the playbook improvements as a separate PR from the task PR

The owner reviews and ratifies proposed improvements. Ratified changes increment the playbook version.

**The score for a section only increases when evidence from a completed task confirms the guidance worked.** A section is not scored 5 until at least two tasks have been completed against it without gaps.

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
*Score: S=1, Q=1, Composite=1.0 — 🔴 Stub*
*Last improved: v0.2 — placeholder only*

> ⚠️ This section is not yet written. Agents must not rely on it for guidance.
> Planned content: planning before coding, decision-making autonomy levels, incremental delivery rules, how to handle conflicting instructions.

---

## 3.3 Operational Guardrails
*Score: S=5, Q=4, Composite=4.5 — ✅ Solid*
*Last improved: v0.3 — initial full draft*

These are mandatory engineering standards for all agent-generated work. They are not optional and not overridden by task briefs. An agent that violates a guardrail must revert the violation before continuing.

### 3.3.1 Version Control

**Branch discipline**

- `main` is protected. Never commit directly to `main`.
- Every task executes on its own branch from the latest `main`.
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

All work merges to `main` via Pull Request. No exceptions.

**Before opening a PR, the agent must confirm:**

1. `pytest -q` exits 0
2. `ruff check .` produces no errors
3. `ruff format --check .` produces no diff
4. Branch is up to date with `main`

**Every PR must include:**

- What changed
- Why it changed (reference to task brief)
- How it was tested
- Risks or open questions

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

### Known gaps in this section (score basis for Q=4)
- No guidance yet on commit signing.
- No specification of minimum test coverage threshold.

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
- [ ] The task does not contradict a decision in `DESIGN.md`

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

### 3.4.4 Separating Facts from Assumptions

All written outputs must distinguish known from assumed.

✅ Permitted: *"The `_parse_dt` method returns `None` for empty input — confirmed by reading line 187 of `magister_browser.py`."*

❌ Not permitted: *"The method probably handles empty input gracefully."*

### Known gaps in this section (score basis for Q=4)
- No guidance on how to handle conflicting evidence between two sources.
- No time limit defined for how long a recon phase should take.

---

## 3.5 Implementation Lifecycle
*Score: S=1, Q=1, Composite=1.0 — 🔴 Stub*
*Last improved: v0.2 — placeholder only*

> ⚠️ This section is not yet written. Agents must not rely on it for guidance.
> Planned content: full stage definitions with agent-executable entry and exit criteria per stage.

---

## 3.6 Quality and Safety Controls
*Score: S=1, Q=1, Composite=1.0 — 🔴 Stub*
*Last improved: v0.2 — placeholder only*

> ⚠️ This section is not yet written. Agents must not rely on it for guidance.
> Planned content: CI/CD pipeline spec, coverage thresholds, dependency scanning, static analysis tools.

---

## 3.7 Decision Documentation
*Score: S=1, Q=1, Composite=1.0 — 🔴 Stub*
*Last improved: v0.2 — placeholder only*

> ⚠️ This section is not yet written. Agents must not rely on it for guidance.
> Planned content: ADR template, when to write one, where to store them, how agents reference prior decisions.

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
- Existing tests are failing on `main` before any changes have been made
- The repository structure does not match what `DESIGN.md` or `CLAUDE.md` describes
- A dependency is missing or pinned to an incompatible version

**Architectural boundaries**
- The task would require modifying architecture boundaries defined in `DESIGN.md`
- The task would require adding a dependency not already in the project
- The task would require changing a public interface used by more than one module

**Capacity and confidence**
- A fix has been attempted more than twice and tests are still failing
- A complete evidence summary cannot be produced because critical documentation is unavailable
- A risk has been identified that the agent does not know how to mitigate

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

- Merge or push to `main`
- Delete or overwrite existing tests to make the build pass
- Silence a lint error with `# noqa` without explicit instruction
- Proceed past a stop condition with intent to "clean it up later"
- Ask a clarifying question and then proceed before receiving an answer
- Make a best-guess implementation for an unspecified requirement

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
*Score: S=2, Q=2, Composite=2.0 — 🟡 Partial*
*Last improved: v0.3 — initial partial draft*

The playbook improves through use. Every completed task is an opportunity to strengthen it.

### After every task, the agent must:

1. **Self-score** each section of the playbook that was used, using the scale at the top of this document
2. **Identify gaps** — any section where guidance was missing, ambiguous, or produced a wrong assumption
3. **Propose improvements** — written as a concrete replacement block or addition, not vague feedback
4. **Record the run** in `PLAYBOOK_LOG.md` using the format below
5. **Submit improvements** as a separate PR titled `docs: playbook improvement after <task-name>`

### Score update rules

- A section score may only increase if a completed task confirms the guidance worked without gaps
- A section score must decrease if a task reveals that following the guidance led to an incorrect outcome
- A section reaches score 5 only after at least two tasks have been completed against it with no guidance gaps
- Score changes must be justified in the log entry — not applied silently

### PLAYBOOK_LOG.md entry format

```markdown
---
## Run: <task-name>
Date: YYYY-MM-DD  
Playbook version used: x.x  
Agent: Claude Code  
Outcome: success | partial | escalated | failed  

### Summary
[2–3 sentences. What was done, what was the outcome.]

### Section scores used this run

| Section | Score used | Proposed new score | Reason |
|---|---|---|---|
| 3.1 | 4.0 | 4.0 | No gaps encountered |
| 3.3 | 4.5 | 4.5 | Guardrails worked as expected |
| ... | | | |

### Gaps identified
- [Section X.X]: [description of gap and what the agent had to assume]

### Proposed playbook improvements
- [Section X.X]: [specific proposed change — quote the section and the replacement]

### Escalations raised
- [None | description of what triggered escalation and how it was resolved]

### Notes for owner
[Anything the owner should be aware of that does not fit above categories]
```

### Known gaps in this section (score basis for S=2, Q=2)
- No tooling yet to enforce that agents actually produce a log entry.
- No process defined for what happens when owner disagrees with a proposed score change.
- No versioning strategy defined for when a score decrease should trigger a playbook freeze.

---

# 4. Agent Execution Workflow

Agents must follow this workflow on every task. Steps must not be skipped or reordered.

| Step | Name | Gate to next step |
|---|---|---|
| 1 | Recon | All listed files have been read |
| 2 | Evidence Summary | Summary is written and contains no unresolved unknowns |
| 3 | Implementation Plan | Plan has been stated and does not contradict the brief |
| 4 | Implementation | Code is written incrementally with atomic commits |
| 5 | Validation | All checks pass: tests, lint, format |
| 6 | Documentation | README/DESIGN updated where required |
| 7 | Delivery | PR opened with full description |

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

---

# 6. Open Questions

- How to enforce the evidence summary step in automated pipelines
- How to structure multi-agent collaboration when two agents work on dependent branches
- Whether ADRs should live in the repo or in this playbook
- What score threshold should gate unsupervised execution (proposed: 4.0 overall)
- How to handle playbook versioning when a project CLAUDE.md pins to a specific playbook version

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

---

# 8. Next Sections to Write

Ordered by impact on overall playbook score:

| Priority | Section | Current score | Expected score after writing |
|---|---|---|---|
| 1 | 3.5 Implementation Lifecycle | 1.0 | 4.0 |
| 2 | 3.6 Quality & Safety Controls | 1.0 | 4.0 |
| 3 | 3.7 Decision Documentation | 1.0 | 4.0 |
| 4 | 3.2 Agent Operating Model | 1.0 | 4.0 |

Completing all four would bring the overall playbook score from **2.7 to approximately 4.1**, crossing the proposed threshold for unsupervised agent execution.

---
