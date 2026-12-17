## Project memory — `agent-context/PROJECT_MEMORY.md`

Goal: keep what one task settled for the next ones: decisions, open items and proven patterns. A task's
`AGENT_CONTEXT` file stays the working memory of that task (`shared-context.md`); project memory holds only
what outlives it. Both are plain Markdown that the user can read and correct by hand.

Contents: 1. What goes where · 2. File · 3. Reading at task start · 4. Writing (user consent) · 5. Updating ·
6. Size · 7. Do not.

### 1. What goes where

| Kind | Place |
|---|---|
| Rules that always hold: terminology, standards, commands, what agents must not do, client preferences | `flowkit-project.md` (edited only with the user's consent) |
| Decision that outlives the task (`PDEC-NNN`): architecture, scope, data, an accepted risk with its reason | `PROJECT_MEMORY.md` |
| Open item between tasks (`POPEN-NNN`): question without an answer, manual check, known limitation, `ACCEPTED-RISK` to revisit | `PROJECT_MEMORY.md` |
| Proven pattern (`PAT-NNN`): how something is done in this project, checked in a task, with a `file:line` example; also a lesson from a repeated failure or a rejected criterion (`from:`) | `PROJECT_MEMORY.md` |
| Findings, plans, gate results of one task | the task's `AGENT_CONTEXT_*.md` only |

### 2. File

- Path: `agent-context/PROJECT_MEMORY.md`, created on the first approved write. The `agent-context/` git
  exclusion covers it: it is local to this user and never committed. Sharing it with the team is the user's
  decision; shared rules belong in `flowkit-project.md`.
- Template:

```markdown
---
title: "Pamięć projektu"
tags: [agent-context, project-memory]
updated: <YYYY-MM-DD>
---

## Decisions
- PDEC-001 · <YYYY-MM-DD> · tags: <module>, <ticket> · <decision in one sentence> · why: <reason> · who: <person or role> · source: [[AGENT_CONTEXT_...]] · status: active

## Open
- POPEN-001 · <YYYY-MM-DD> · tags: <module>, <ticket> · <what is missing> · owner: <person or "unknown"> · blocks: <what> · source: [[AGENT_CONTEXT_...]] · status: open

## Patterns
- PAT-001 · <YYYY-MM-DD> · tags: <module> · <rule in one sentence> · example: <file:line> · source: [[AGENT_CONTEXT_...]] · status: active
- PAT-002 · <YYYY-MM-DD> · tags: <module> · <rule in one sentence> · example: <file:line of the fix> · from: <R2 G4 | A1 AC-2> · source: [[AGENT_CONTEXT_...]] · status: active
```

- One entry per line. Tags are lowercase words: module or folder, ticket id, topic (`billing`, `zw-201`,
  `auth`). Numbers never repeat and are never reused; the next number is one above the highest in the file.
- Status values: `active` or `superseded by PDEC-NNN` (decisions, patterns); `open`, `closed: <evidence>` or
  `accepted-risk: <who>` (open items).

### 3. Reading at task start

- After `flowkit-project.md`, when `agent-context/PROJECT_MEMORY.md` exists, search it for the task's ticket id,
  module and folder names, file paths in scope and topic words. Read only the matching entries and every
  `POPEN-NNN` with status `open` whose tags touch the scope. Do not load the whole file into a subagent prompt.
- Say in one line what applies: `Memory: PDEC-003, PAT-002, POPEN-004 (open)` or `Memory: none`. Pass the
  matching entries, not the file, to the subagents that need them.
- Memory is a lead, not proof. A pattern or decision about code is checked against the current code before use;
  a stale one (file or symbol gone, behaviour changed) is reported as `STALE: PAT-NNN <why>` and proposed for
  update in step 5. A conflict between memory and the user's request or the current sources is shown as
  `CONFLICT:` at the next checkpoint and decided by the user; never resolve it silently.
- `RESUME:` reads the matching memory in the same way after it finds the task (`resume.md`).

### 4. Writing (user consent)

- Never write without the user's explicit yes. At the end of a task (final report, `DEV:` final report after P10,
  `GRILL:` summary after confirmation, an ADR from PM), list the candidates:
  - `DEC-NNN` and `ADR-N` that apply beyond this task → `PDEC`,
  - `OPEN-NNN` still open or `ACCEPTED-RISK` at task end → `POPEN`,
  - a way of working that the gate or the user confirmed in this task → `PAT` (only with a `file:line` example),
  - a lesson from a failure in `DEV:` → `PAT` with `from:`: a gate line that failed in two or more rounds for the
    same reason (`Rounds:` in the `CHANGE` card, e.g. `from: R1-R2 G4`), or a criterion the user rejected in P9
    with a reason (e.g. `from: A1 AC-2`). The rule says what to do next time, in the project's terms, and the
    example points to the `file:line` of the fix. Only what the card, a gate finding or the user's own words show;
    never a general best practice. One failure in one round, or a rejection without a reason, is not a candidate.
- Ask through the question window, one question per candidate or small group: `Zapisz` (recommended only when the
  item outlives the task) · `Pomiń` · `Popraw treść`. Show the exact line that will be written.
- In `AUTO:` do not write: list the candidates under `AUTO decisions` as `MEMORY-CANDIDATE` for the user.
- Write only approved lines, with the next free number, `source:` linking the task's context file, and update
  `updated:`. In the task's context file add `Memory: <ids written>`.

### 5. Updating

- Never delete an entry. A changed decision or pattern gets a new entry; the old one gets
  `status: superseded by <new id>`. A closed open item gets `status: closed: <evidence>`.
- Updates need the user's yes like new entries. When a task closes or answers a `POPEN-NNN`, propose the status
  change at the end of that task.
- The user may edit the file by hand at any time. Treat its current content as the truth; never revert a manual
  edit. An entry that breaks the format is reported once, not repaired silently.

### 6. Size

- Keep the file under ~200 lines. Above that, propose moving `superseded` and `closed` entries to
  `agent-context/PROJECT_MEMORY_ARCHIVE.md` (same format, same ids). Move only with the user's yes.

### 7. Do not

- No secrets, passwords, tokens, keys or connection strings. No real personal data: with `FLOWKIT_PII=strict`
  only `PII_TYP_NNN` pseudonyms.
- No copies of findings, logs, code or documents: one sentence per entry and a link to the source.
- No automatic learning: nothing is written, changed or archived without the user's yes.
- No external database, vector store or embeddings: search is a text search in this file.
