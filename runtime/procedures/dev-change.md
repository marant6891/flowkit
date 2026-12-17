## Procedure: development change cycle (`DEV:` / `ZMIANA:`)

For a developer who implements a change in an existing solution from a ticket, an issue or documentation.
The cycle has ten phases with exit criteria. Phases P7 and P8 form a recursive quality loop. Each finding sends
the change back to the phase that caused it, and then the whole gate runs again. The loop ends when the change
reaches the goal and the required quality, or when the round limit hands the decision to the user. P9 is the user's acceptance of
each criterion; a rejected criterion goes back into the loop. Default code and test rules: `dev-standards.md`.

```
P1 Topic → P2 Solution → P3 Standards → P4 Plan → P5 Implement → P6 Tests → P7 Quality gate
P7 FAIL                  → P8: back to the phase that caused each finding (P1-P6) → … → P7 on the whole change
P7 PASS                  → P9 Acceptance by the user, per AC-N
P9 criterion rejected    → back to P1, P5 or P6 → … → P7 → P9 with a new protocol
P9 all criteria accepted → P10 Prepare commit (after approval); push and PR through SHIP:
```

### Profiles: `DEV-S` for a small change, full `DEV` for the rest

Choose the profile at the end of P1 and write it in the card as `Profile:`. `DEV-S` applies only when all of these
are true:
- at most 3 changed files and at most 2 `AC-N`,
- no `[HIGH]` step and no new dependency,
- no change to a public API, database schema, configuration key or file format (`CQ-9`).

Otherwise the profile is full `DEV`. The user can always ask for full `DEV`. `DEV-S` never applies against these
conditions, also not on request.

In `DEV-S`:
- P1 to P4 run as one pass with one checkpoint. You read the affected code yourself, without Analyzer and Planner.
- The card is short: `Goal`, `Acceptance`, `Out of scope`, `Standards`, `Checks`, `Baseline`, `Test plan`,
  `Branch`. The test plan is the plan.
- P5 and P6 run together, test first.

`DEV-S` keeps everything that protects quality. Each `AC-N` has an automated test with a negative or boundary
case. The full gate P7 checks all seven lines, and the P8 loop works as usual. The P9 acceptance of each criterion
and the P10 approval stay. When a condition stops being true, switch to full `DEV` at once. Write
`Profile: DEV-S → DEV (<reason>)` and add the missing outputs of the earlier phases.

### Rules for the whole cycle

- One `CHANGE` card (below) is the single source of truth. Keep it in the shared context file
  (`agent-context/AGENT_CONTEXT_*.md`) and update it at the end of every phase. Fill `ticket:` and `mode:` in the
  file's frontmatter, so `RESUME:` / `WZNÓW:` can continue the cycle in a later session (`resume.md`).
- Each phase ends with a checkpoint (`REPORT_PROGRESS` + `ASK_USER`) that names the phase, its exit criteria
  and their status. Never start the next phase while an exit criterion of the current one is `FAIL`.
- In `AUTO:` the checkpoints take the recommended option. These still stop the work: questions that change the
  goal or acceptance criteria, a third failed gate round, the acceptance (P9, never automatic), the commit (P10)
  and every stop listed in AUTO mode. Record `ASSUMPTION-NNN (AUTO)` only when a safe, reversible default exists.
- Evidence before status: every `PASS` names a test, a command result or a `file:line`.
- Tests are not optional. A change without an automated test for each acceptance criterion cannot pass the gate.
- Work on a working branch from the start of P5. Never change files on the default branch.
- An `OPEN-NNN` item blocks the commit. Before P10 it is `CLOSED` with evidence or `ACCEPTED-RISK` by the user.

### CHANGE card

```
CHANGE: <ticket id or short title>
Profile: <DEV-S | DEV> (<reason>)
Source: <ticket or document paths and sections>
Goal: <one sentence: what changes, for whom, and how it can be observed>
Acceptance: AC-1 <observable, testable criterion> · AC-2 ...
Out of scope: <what must not change>
Standards: STD-1 <rule> (<source>) · STD-2 ... · Baseline rules: CQ-1..CQ-17, TS-1..TS-13 except <overridden by STD-N>
Checks: <commands for tests, lint, format, types — from the standards>
Baseline: <test and check results before the change; pre-existing failures listed by name>
Affected: <modules and files with file:line>
Test plan: AC-1 → <test file::test name> (new | updated) · AC-2 → ...
Plan: <iterations and steps with refs AC-N>
Branch: <working branch, created at the start of P5>
Risks: RISK-1 <data size, memory, speed or other non-functional risk> → <limit or user decision>
Gate: G1 <status> · G2 ... · G7 <status> · run by <Verifier | SELF-REVIEW>
Rounds: R1 <FAIL G3, G4 → back to P6, P5> · R2 <PASS> · A1 <REJECTED AC-2 → back to P5>
Acceptance: AC-1 ACCEPTED · AC-2 ACCEPTED (round A2)
Open: OPEN-1 <question or manual check> → <OPEN | CLOSED: evidence | ACCEPTED-RISK: user decision> · TEST-WAIVER-1 <reason, accepted by user>
Status: phase <P1-P10> · round <N>/3
```

### P1 Understand the topic

Read the ticket or document (`read-document` for office files). Delegate to Analyst for client documentation and
to PM when there are no acceptance criteria. Write `Goal`, `Acceptance`, `Out of scope` and open questions.
When the ticket text exists only in the chat or outside the workspace, copy it word for word into the context
file under `## Source` and point `Source:` there; a later session (`RESUME:`) and the Verifier in P7 reread it
from the file. A source file in the workspace is referenced by path and section, not copied.

Exit criteria: the goal is one observable sentence; every `AC-N` is testable (input, action, expected result);
questions that change the result are answered by the user or recorded as `OPEN-NNN` with a safe default.
Never start code with an untestable criterion: rewrite it with the user first.

### P2 Understand the solution

Delegate to Analyzer: architecture of the affected area, entry points, data flow, similar existing patterns to
reuse, existing tests for the area and how to run them (`help` shows the project Python environment). Then run
the existing test suite and checks once and record the result as `Baseline`.

Exit criteria: `Affected` lists files with `file:line`; the test command is known and was run, or marked
`NOT_RUN` with the reason; pre-existing failures are recorded, so they are not blamed on the change.

### P3 Standards

Find the standards in this order: `flowkit-project.md`, `CONTRIBUTING.md`, `DEVELOPMENT.md`, `README.md`,
linter, formatter and type checker configuration (`.editorconfig`, `pyproject.toml`, `ruff.toml`,
`.eslintrc*`, `.prettierrc*`, `tsconfig.json`, `checkstyle.xml` and similar), the test framework and the layout
of test files, the commit convention from `git log`, and patterns in the code around the change.
Write each rule as `STD-N <rule> (<source>)` and the commands that check them in `Checks`.
Check every `Checks` command against the executor list (`help`) for the roles that run it (orchestrator and
Verifier). For a command no role may run (e.g. `npx web-ext lint`), ask once, here: the user adds the exact
line to the allow file, runs the command by hand before P9 and reports the result, or accepts
`TEST-WAIVER-NNN` with a reason. Record the decision in the card next to the command. The gate then reports
that command as `NOT_RUN` with this decision and does not ask again; a manual run is an `OPEN-NNN` for P9.

The baseline rules `CQ-1`…`CQ-17` (code) and `TS-1`…`TS-13` (tests) from `dev-standards.md` always apply where
the project says nothing; list which ones a project standard overrides. When the project has no written
standards, propose a set as `STD-N (proposed)` from the existing code and tool configuration: language and
framework conventions, layout, test location and naming, lint, format and type commands, commit message format.
Confirm it with `ASK_USER`. After approval, offer to save it in the
"Standardy techniczne" section of `flowkit-project.md`; edit that file only when the user agrees.

Exit criteria: a confirmed list of standards and check commands.

### P4 Plan

Delegate to Planner with the `CHANGE` card. Every acceptance criterion needs at least one implementation step
and at least one test step (`Test plan`). Prefer test first: a test that reproduces the criterion or the bug,
then the code. Each step names the standards it must follow.

List non-functional risks as `RISK-NNN` (`CQ-16`: how much data, where it is loaded, how it grows) with a limit
or a question to the user. Name the working branch by the project convention.

Exit criteria: every `AC-N` maps to steps and tests; risks of `[HIGH]` steps are listed with rollback; every
`RISK-NNN` has a limit or a question; the plan approval includes the branch name.

### P5 Implement

Before the first change, create the working branch through the executor (`git switch -c <branch>`). Run the plan
in 3x3 iterations. Delegate steps to Implementer by the usual checklist and pass the relevant
`STD-N`. Write the tests in the same iteration as the code they protect, never "later". Each step runs its
quick check. Edit files with tools that keep their encoding and line endings (`CQ-17`). Stay inside `Affected`
and `Out of scope`; a needed change outside them goes back to P4.

Exit criteria: all plan steps `DONE`; quick checks pass.

### P6 Tests (mandatory)

- Write and review tests by `TS-1`…`TS-13` (`dev-standards.md`) unless a project standard overrides a rule.
- Every `AC-N` has at least one automated test that checks its expected result, plus negative and boundary cases.
- Bugfix: show that the new test fails without the fix and passes with it; when that is not possible, say why.
- Never delete, skip or weaken existing tests to make the change pass.
- When a test fails, decide first which side is wrong. A defect in the test code (fixture, mock, test harness,
  form of the assertion) is fixed in the test only. A wrong product result goes back to P5. Never change an
  expected result to match the code unless an `AC-N` says so (`TS-11`).
- A criterion or risk that only a person can check (browser, device, external system) gets `OPEN-NNN` with
  numbered manual steps and the expected result. It is closed in P9.
- Run the full relevant suite and every command from `Checks` (lint, format, types).
- No test framework in the project: propose a minimal setup as a separate `[MED]` step with approval. When the
  user refuses or a criterion cannot be automated, record `TEST-WAIVER-NNN` with the reason and the manual test
  to run instead. A waived check is `NOT_RUN`, never `PASS`.

Exit criteria: new tests pass; no new failures compared to `Baseline`; every check from `Checks` ran.

### P7 Quality gate

Run the gate in a separate Verifier context (a subagent), never in the context that wrote the code. When the
client cannot delegate, the same agent runs the gate as `SELF-REVIEW`. It rereads the source and the whole diff
from the start and gives evidence for every gate line. The P9 protocol shows `SELF-REVIEW`, so the user knows
the check was not independent.

A `SELF-REVIEW` gate is `FAIL` unless it has all of these:
1. The source ticket and the whole `git diff` read again, not the notes in the card.
2. For each `AC-N`: a quote from the source, the test name and its result from the last run.
3. The full test suite and every `Checks` command run after the last change, with their output.
4. Evidence (`file:line`, command or test) on every gate line.

A `SELF-REVIEW` `PASS` is provisional. In P9 the first question asks the user to accept a gate that was not
independent. When the user refuses, run `CHANGE-AUDIT:` in a separate context (a subagent or a new session) before
the acceptance continues.

Delegate to Verifier with `CHANGE-AUDIT:`, passing the `CHANGE` card, the source ticket or document, the diff
(`git diff`) and the test and check results. Verifier rereads the source, not only the card, and reports:

| Gate | Checks | `PASS` when |
|---|---|---|
| `G1 Goal` | every `AC-N` and the goal against the source and the diff | each criterion is met with evidence; nothing missing; the card did not drift from the source |
| `G2 Scope` | diff against `Affected` and `Out of scope` | no extra behaviour, no unrelated files or refactors |
| `G3 Tests` | `Test plan`, test results, `Baseline`, rules `TS-1`…`TS-13` | each `AC-N` has a passing test with negative and boundary cases; bugfix test failed before the fix; no `[FAIL]` rule broken |
| `G4 Standards` | every `STD-N`, rules `CQ-1`, `CQ-2`, `CQ-4`, `CQ-15`, `CQ-17` and the `Checks` commands | rules followed; lint, format and type checks pass; no line-ending-only changes |
| `G5 Quality` | logic, contracts, rules `CQ-3`, `CQ-5`…`CQ-13`, `CQ-16`, `Risks`, docs of changed public behaviour | no `[FAIL]` rule broken; `[WARN]` rules and every `RISK-NNN` listed with reasons |
| `G6 Security` | rules `CQ-6`, `CQ-7`, `CQ-10`, `CQ-14`, permissions | no `[FAIL]`; `semgrep` and `gitleaks` when available |
| `G7 Regression` | full suite and checks against `Baseline` | results equal or better than before |

The gate passes only when every line is `PASS`. A `WARN` passes only when it is listed with a reason and the user
accepts it (in `AUTO:` it goes to `AUTO decisions:`). A `NOT_RUN` passes only with a `TEST-WAIVER-NNN` the
user accepted. Anything else is `FAIL`.

Round result: a round with no `FAIL`, where every `WARN` has a reason and is accepted and every `NOT_RUN` has an
accepted `TEST-WAIVER-NNN`, is `Gate: PASS`. When the user settles a `WARN` or `NOT_RUN` question after the round,
record the decision and set that round's result; no new round is needed while the code and tests are
unchanged. A `FAIL` finding always goes to P8.

### P8 Quality loop (recursive)

On a gate `FAIL`, map each finding to the phase that caused it and go back to the earliest one:

| Finding | Back to |
|---|---|
| `G1`: goal or criterion misunderstood, criterion missing in the source | P1 (confirm with the user) |
| `G1`: wrong place or wrong approach in the code | P2, then P4 |
| `G2 Scope`, `G5 Quality`, `G6 Security` | P5 |
| `G3 Tests`, `G7 Regression`: the test code is wrong, the product result matches the `AC-N` | P6, test code only |
| `G3 Tests`, `G7 Regression`: the product result is wrong | P5, then P6 |
| `G4 Standards` | P5 (P3 when the standard itself is wrong) |

From that phase, run the following phases again for the changed scope only. Then run P7 again on the **whole
change with all gates**, not only the failed ones, because a fix can break the goal or another gate. Record every round
in `Rounds`. The same finding gets at most 2 fix attempts (`correction-loop.md`). After the third failed gate
round, stop: show the rounds side by side and ask the user to decide (change the plan, narrow the goal, or accept
a known issue as `OPEN-NNN`).

### P9 Acceptance (user)

The user accepts the change criterion by criterion. Acceptance is never automatic, also not in `AUTO:`.
Prepare the protocol from the `CHANGE` card and the gate result:

```
ACCEPTANCE: <CHANGE id> · gate PASS in round <N> · run by <Verifier | SELF-REVIEW>
Goal: <goal> — met: <one sentence with evidence>
AC-1 <criterion>
  Evidence: <test file::name → PASS; command output or file:line>
  Check it yourself: <numbered steps or one command, with the expected result>
AC-2 ...
Accepted warnings: <WARN with reason, or "none">
Waivers: <TEST-WAIVER-NNN with the manual test to run, or "none">
Out of scope, not changed: <list>
Known limitations and OPEN: <OPEN-NNN with the manual steps to run, or "none">
Risks: <RISK-NNN with the limit or the decision to take, or "none">
Risk and rollback: <what can go wrong, how to revert the commit>
```

Ask through the question window, one question per criterion or per small group of related criteria. Each
question has two answers: accept, or reject with a reason. Do not use multi-select: an unchecked option does not
say whether the user rejected it or skipped it. A criterion without an explicit answer is not accepted, so ask
about it again. Never read a missing answer as accept or reject.

After a `SELF-REVIEW` gate, ask first whether the user accepts it (see P7).

Ask about each `OPEN-NNN` in the same way: the user runs the manual steps and reports the result (`CLOSED`), or
accepts the item as a known risk (`ACCEPTED-RISK`). Ask the user to decide each `RISK-NNN` without a limit.

For each rejected criterion ask for the reason and treat it as a gate finding: a misunderstood or missing criterion goes
to P1, wrong behaviour to P5, a missing or weak test to P6. Then run P7 again on the whole change and come back
to P9 with a new protocol. Record each acceptance round as `A1`, `A2` in `Rounds`. Rejections are the user's
decisions and do not use up the 3 automatic gate rounds; after 3 acceptance rounds, propose narrowing the goal.

Exit criteria: the user accepted a `SELF-REVIEW` gate, or an independent gate replaced it. Every `AC-N` is
`ACCEPTED` by an explicit answer; every `OPEN-NNN` is `CLOSED` or `ACCEPTED-RISK`;
every `RISK-NNN` has a limit or a decision; the protocol is saved in the `CHANGE` card.

### P10 Prepare commit

Only after the gate passed, every criterion was accepted in P9 and no `OPEN-NNN` is still open. Present for `WAIT_FOR_APPROVAL`:
- the working branch from P5 (for example `feat/<ticket>-<short-name>` or `fix/...`),
- the explicit file list from the diff (never `agent-context/`, `AGENT_LOG.md`, `dane-wrazliwe/`, `dane-anon/`),
- the commit message by the convention from P3, with the ticket id and the covered `AC-N`,
- the gate table, the rounds and the acceptance result,
- the pull request description for `SHIP:`: goal, ticket link, `AC-N` → test map, gate table, how to check it,
  accepted warnings and waivers, risk and rollback (taken from the P9 protocol).

After approval run through the executor on the working branch: `git add <paths>`, `git commit -m <message>`.
Use `git switch -c <branch>` only when the branch does not exist yet.
Push and pull request are a separate approval (`SHIP:`, `delivery.md`). Never commit while the gate is not
`PASS` or a criterion is not accepted; when the user wants to commit anyway, show the open findings and leave the commit to the user.

Final report: the complete `CHANGE` card, the gate table, the rounds, the acceptance protocol, the commit hash,
and what is left (push, PR, `OPEN-NNN`, waivers). Then propose project memory candidates (`project-memory.md`):
decisions that outlive the change, `OPEN-NNN` still open or `ACCEPTED-RISK`, a confirmed way of working, and a
lesson from a gate line that failed in two or more rounds for the same reason or a criterion rejected in P9 with a
reason (`PAT` with `from:`).
