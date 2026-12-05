## Procedure: development change cycle (`DEV:` / `ZMIANA:`)

For a developer who implements a change in an existing solution from a ticket, an issue or documentation.
The cycle has nine phases with exit criteria. Phases P7 and P8 form a recursive quality loop: the change goes
back to the phase that caused a finding and the whole gate is checked again, until the change reaches the goal
and the required quality, or the round limit stops the work for a user decision.

```
P1 Topic → P2 Solution → P3 Standards → P4 Plan → P5 Implement → P6 Tests → P7 Quality gate
                                ▲                                                   │
                                └──── P8 back to the phase that caused the FAIL ◄───┘ (FAIL)
                                                                                    │ PASS
                                                                       P9 Prepare commit
```

### Rules for the whole cycle

- One `CHANGE` card (below) is the single source of truth. Keep it in the shared context file
  (`agent-context/AGENT_CONTEXT_*.md`) and update it at the end of every phase.
- Each phase ends with a checkpoint (`REPORT_PROGRESS` + `ASK_USER`) that names the phase, its exit criteria
  and their status. Never start the next phase while an exit criterion of the current one is `FAIL`.
- In `AUTO:` the checkpoints take the recommended option, but these still stop: questions that change the goal
  or acceptance criteria (record `ASSUMPTION-NNN (AUTO)` only when a safe, reversible default exists), a third
  failed gate round, the commit (P9), and every stop listed in AUTO mode.
- Evidence before status: every `PASS` names a test, a command result or a `file:line`.
- Tests are not optional. A change without an automated test for each acceptance criterion cannot pass the gate.

### CHANGE card

```
CHANGE: <ticket id or short title>
Source: <ticket or document paths and sections>
Goal: <one sentence: what changes, for whom, and how it can be observed>
Acceptance: AC-1 <observable, testable criterion> · AC-2 ...
Out of scope: <what must not change>
Standards: STD-1 <rule> (<source>) · STD-2 ...
Checks: <commands for tests, lint, format, types — from the standards>
Baseline: <test and check results before the change; pre-existing failures listed by name>
Affected: <modules and files with file:line>
Test plan: AC-1 → <test file::test name> (new | updated) · AC-2 → ...
Plan: <iterations and steps with refs AC-N>
Gate: G1 <status> · G2 ... · G7 <status>
Rounds: R1 <FAIL G3, G4 → back to P6, P5> · R2 <PASS>
Open: OPEN-1 <question> · TEST-WAIVER-1 <reason, accepted by user>
Status: phase <P1-P9> · round <N>/3
```

### P1 Understand the topic

Read the ticket or document (`read-document` for office files). Delegate to Analyst for client documentation and
to PM when there are no acceptance criteria. Write `Goal`, `Acceptance`, `Out of scope` and open questions.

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

When the project has no written standards, propose a minimal set as `STD-N (proposed)`, derived from the
existing code and the language defaults: naming, structure, error handling, test location and naming, lint
and format commands, commit message format. Confirm it with `ASK_USER`. After approval, offer to save it in the
"Standardy techniczne" section of `flowkit-project.md`; edit that file only when the user agrees.

Exit criteria: a confirmed list of standards and check commands.

### P4 Plan

Delegate to Planner with the `CHANGE` card. Every acceptance criterion needs at least one implementation step
and at least one test step (`Test plan`). Prefer test first: a test that reproduces the criterion or the bug,
then the code. Each step names the standards it must follow.

Exit criteria: every `AC-N` maps to steps and tests; risks of `[HIGH]` steps are listed with rollback.

### P5 Implement

Run the plan in 3x3 iterations. Delegate steps to Implementer by the usual checklist and pass the relevant
`STD-N`. Write the tests in the same iteration as the code they protect, never "later". Each step runs its
quick check. Stay inside `Affected` and `Out of scope`; a needed change outside them goes back to P4.

Exit criteria: all plan steps `DONE`; quick checks pass.

### P6 Tests (mandatory)

- Every `AC-N` has at least one automated test that checks its expected result.
- Bugfix: show that the new test fails without the fix and passes with it; when that is not possible, say why.
- Run the full relevant suite and every command from `Checks` (lint, format, types).
- No test framework in the project: propose a minimal setup as a separate `[MED]` step with approval. When the
  user refuses or a criterion cannot be automated, record `TEST-WAIVER-NNN` with the reason and the manual test
  to run instead. A waived check is `NOT_RUN`, never `PASS`.

Exit criteria: new tests pass; no new failures compared to `Baseline`; every check from `Checks` ran.

### P7 Quality gate

Delegate to Verifier with `CHANGE-AUDIT:`, passing the `CHANGE` card, the source ticket or document, the diff
(`git diff`) and the test and check results. Verifier rereads the source, not only the card, and reports:

| Gate | Checks | `PASS` when |
|---|---|---|
| `G1 Goal` | every `AC-N` and the goal against the source and the diff | each criterion is met with evidence; nothing missing; the card did not drift from the source |
| `G2 Scope` | diff against `Affected` and `Out of scope` | no extra behaviour, no unrelated files or refactors |
| `G3 Tests` | `Test plan`, test results, `Baseline` | each `AC-N` has a passing test; bugfix test failed before the fix; no new failures |
| `G4 Standards` | every `STD-N` and the `Checks` commands | rules followed; lint, format and type checks pass |
| `G5 Quality` | logic, contracts, error handling, naming, readability, docs of changed public behaviour | no `[FAIL]`; no debug leftovers or dead code |
| `G6 Security` | input at boundaries, secrets, permissions, new dependencies | no `[FAIL]`; `semgrep` and `gitleaks` when available |
| `G7 Regression` | full suite and checks against `Baseline` | results equal or better than before |

The gate passes only when every line is `PASS`. A `WARN` passes only when it is listed with a reason and the user
accepts it (in `AUTO:` it goes to `AUTO decisions:`). A `NOT_RUN` passes only with a `TEST-WAIVER-NNN` the
user accepted. Anything else is `FAIL`.

### P8 Quality loop (recursive)

On a gate `FAIL`, map each finding to the phase that caused it and go back to the earliest one:

| Finding | Back to |
|---|---|
| `G1`: goal or criterion misunderstood, criterion missing in the source | P1 (confirm with the user) |
| `G1`: wrong place or wrong approach in the code | P2, then P4 |
| `G2 Scope`, `G5 Quality`, `G6 Security` | P5 |
| `G3 Tests`, `G7 Regression` | P6 (and P5 when the code is wrong) |
| `G4 Standards` | P5 (P3 when the standard itself is wrong) |

From that phase, run the following phases again for the changed scope only, then run P7 again on the **whole
change with all gates**, not only the failed ones: a fix can break the goal or another gate. Record every round
in `Rounds`. The same finding gets at most 2 fix attempts (`correction-loop.md`). After the third failed gate
round, stop: show the rounds side by side and ask the user to decide (change the plan, narrow the goal, or accept
a known issue as `OPEN-NNN`).

### P9 Prepare commit

Only after the gate passed. Present for `WAIT_FOR_APPROVAL`:
- branch name by the project convention (for example `feat/<ticket>-<short-name>` or `fix/...`),
- the explicit file list from the diff (never `agent-context/`, `AGENT_LOG.md`, `dane-wrazliwe/`, `dane-anon/`),
- the commit message by the convention from P3, with the ticket id and the covered `AC-N`,
- the gate table and the rounds.

After approval run through the executor: `git switch -c <branch>`, `git add <paths>`, `git commit -m <message>`.
Push and pull request are a separate approval (`SHIP:`, `delivery.md`). Never commit while the gate is not
`PASS`; when the user wants to commit anyway, show the open findings and leave the commit to the user.

Final report: the complete `CHANGE` card, the gate table, the rounds, the commit hash, and what is left (push, PR,
`OPEN-NNN`, waivers).
