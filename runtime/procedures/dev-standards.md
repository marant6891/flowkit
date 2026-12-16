## Baseline standards for development changes (`DEV:`)

Default code quality rules (`CQ-N`) and test rules (`TS-N`) for the development change cycle (`dev-change.md`).
They apply when the project has no written rule on the topic. A project standard (`STD-N` from
`flowkit-project.md`, project docs or tool configuration) always wins over a baseline rule it contradicts.
In P3 list the baseline rules that apply next to the project standards, so the user sees the full set.

Severity: `[FAIL]` blocks the quality gate; `[WARN]` passes only with a reason the user accepts.

### Code quality (`CQ-N`), checked in gate `G4 Standards` and `G5 Quality`

| Rule | Requirement | Severity |
|---|---|---|
| `CQ-1` Patterns | Follow the patterns, layers and libraries already used in the affected area. No new framework, library or architectural pattern without user approval. | `[FAIL]` |
| `CQ-2` Minimal diff | Change only what the goal needs. No unrelated refactoring, renaming or reformatting. | `[FAIL]` |
| `CQ-3` Size | One responsibility per function or method. Over about 50 lines or nesting deeper than 3 levels needs a reason. | `[WARN]` |
| `CQ-4` Naming | Names describe intent and follow the project and language conventions. No unexplained abbreviations or magic numbers: use named constants. | `[WARN]` |
| `CQ-5` Errors | No swallowed exceptions or empty `catch`/`except`. Catch specific errors, keep the cause, give messages with context. Errors on expected paths have a defined result. | `[FAIL]` |
| `CQ-6` Input | Validate input at boundaries (API, user input, files, external services, configuration) before use. | `[FAIL]` |
| `CQ-7` Secrets and configuration | No passwords, tokens, keys, hosts or environment-specific values in code. Use the project configuration mechanism. | `[FAIL]` |
| `CQ-8` Logging | Use the project logger at a fitting level. No debug prints left (`print`, `console.log`, `dump`). No secrets or personal data in logs. | `[FAIL]` |
| `CQ-9` Compatibility | Public API, database schema, configuration keys and file formats stay compatible unless an `AC-N` requires a change. A breaking change needs a migration or upgrade note and is a `[HIGH]` step. | `[FAIL]` |
| `CQ-10` Dependencies | No new dependency without user approval. Versions follow the project lock or pinning. Check known vulnerabilities with `osv-scanner` when available. | `[FAIL]` |
| `CQ-11` Leftovers | No dead code, commented-out code or `TODO` without a ticket id. | `[WARN]` |
| `CQ-12` Comments and docs | Comments explain why, not what. Public functions follow the project docstring convention. Docs (README, API docs, changelog) are updated when public behaviour changes. | `[WARN]` |
| `CQ-13` Resources | Files, connections and locks are released (`with`, `try-with-resources`, `using`, `defer`). No unbounded loops or full data loads on external data; no N+1 queries. | `[FAIL]` |
| `CQ-14` Security | Parameterized queries, no string-built SQL or shell commands, output encoding for HTML, permission checks on new endpoints and actions. | `[FAIL]` |
| `CQ-15` Tools | The project formatter, linter and type checker pass on changed files with no new warnings. Never disable a rule inline without a comment that gives the reason. | `[FAIL]` |
| `CQ-16` Data size and speed | New stored, sent or loaded data has a size limit. Estimate growth: size per record times the expected count, and every place that loads the data (memory per process, tab or request, backups, sync). Record unbounded growth as `RISK-NNN` in the `CHANGE` card. | `[FAIL]` without a size limit, otherwise `[WARN]` |
| `CQ-17` File format | Keep the encoding, line endings and final newline of each changed file (`.gitattributes`, `.editorconfig`). The diff has no whole-file changes from line endings or whitespace. Edit with tools that keep the file format. | `[FAIL]` |

### Tests (`TS-N`), checked in gate `G3 Tests` and `G7 Regression`

| Rule | Requirement | Severity |
|---|---|---|
| `TS-1` Criterion | Each `AC-N` has at least one automated test that asserts its expected result (value, state, response, error). "Runs without an exception" is not an assertion. | `[FAIL]` |
| `TS-2` Negative and boundary | Each criterion with input or conditions has at least one negative or boundary case: empty, missing, too long, wrong format, min and max, no permission, error from a dependency. | `[FAIL]` when the criterion or a risk names the case, otherwise `[WARN]` |
| `TS-3` Regression for a bug | A bugfix test reproduces the bug and fails without the fix. Show both results or explain why that is impossible. | `[FAIL]` |
| `TS-4` Determinism | No real network, external services, real clock or unseeded randomness. Replace them at the boundary with the project's fakes, fixtures or mocks. | `[FAIL]` |
| `TS-5` Independence | Tests pass alone and in any order, clean up files and data they create and share no mutable state. | `[FAIL]` |
| `TS-6` Structure and name | Arrange, act, assert; one behaviour per test. The name states behaviour, condition and expected result (for example `test_returns_400_when_email_is_empty`). | `[WARN]` |
| `TS-7` Level | Unit tests for logic, integration tests for boundaries (database, API, files) when the project has them. Never mock the unit under test. | `[WARN]` |
| `TS-8` Framework and place | Use the project's test framework, layout and helpers. No new framework without user approval. | `[FAIL]` |
| `TS-9` Test data | Synthetic data only: no real personal data, secrets or production dumps. | `[FAIL]` |
| `TS-10` Behaviour | Assert observable behaviour, not private details. Snapshot tests alone do not prove logic. | `[WARN]` |
| `TS-11` Existing tests | Do not delete, skip, mark as expected failure or weaken existing tests to make the change pass. A changed existing test needs a reason in the `CHANGE` card, tied to an `AC-N`. | `[FAIL]` |
| `TS-12` Full run | The full relevant suite and all `Checks` ran after the last change, with no new failures against `Baseline`. | `[FAIL]` |
| `TS-13` Coverage | When the project has a coverage tool, report coverage of changed lines. Below the project threshold is `[FAIL]`; with no threshold, changed lines left uncovered need a reason. | `[FAIL]` / `[WARN]` |
