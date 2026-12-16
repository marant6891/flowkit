## Resume an interrupted task (`RESUME:` / `WZNÓW:`)

Goal: continue a task started in an earlier session from its last confirmed point, without redoing finished work
and without trusting state that is no longer true. Orchestrator runs it itself. The state lives in the task's
`agent-context/AGENT_CONTEXT_*.md` file (`shared-context.md`); for `DEV:` it is the `CHANGE` card (`dev-change.md`).

Contents: 1. Find the task · 2. Read the state · 3. Freshness check · 4. Resume point · 5. Continue.

### 1. Find the task

- The text after the prefix names the task: a ticket id (`ZW-201`), words from the title, or a context filename.
  No text means the newest unfinished task.
- List `agent-context/AGENT_CONTEXT_*.md` and read only the frontmatter of each file. A candidate has `status:`
  other than `done` and matches the text in `ticket:`, `title:`, `task:` or the filename (case-insensitive).
- A requirements workshop (`warsztat/*-warsztat.md`, or the user says "warsztat") is resumed by the skill
  `flowkit-requirements-workshop` with its own rules; route it there.
- One candidate: go to step 2.
- More than one: ask through the question window, newest first. Each option shows title, ticket, mode, phase and
  the date of the last entry.
- None: say where you looked and what you matched. Offer up to 3 newest unfinished tasks and "start as a new
  task". Never start a new task or create a new context file without the user's answer.
- Only a `done` file matches: say the task is closed and show its result. A follow-up is a new task with a new
  context file whose `related:` links the old one.
- A task that never had a context file (single-shot `FAST:` work) cannot be resumed: say so.

### 2. Read the state

- Read the whole chosen file. In `DEV:` read the `CHANGE` card: `Status: phase · round`, `Branch`, `Affected`,
  `Gate`, `Rounds`, `Acceptance`, `Open`. In other modes read the last entries and the last checkpoint `Next:`.
- Read the matching project memory entries (`project-memory.md`, section 3) and add the `Memory:` line.
- Show the state in at most 5 lines: task and ticket, mode and profile, last confirmed phase or iteration, what is
  still open (`OPEN-NNN`, unanswered questions), date of the last entry.

### 3. Freshness check (before any work)

The context file describes the code as it was. Check what changed since the last entry, through the executor:
`git branch --show-current`, `git status`, `git log --oneline --since=<date of the last entry>`, and
`git diff --stat` for the files in scope (`Affected` in `DEV:`).

| Check | Stale when | Effect |
|---|---|---|
| Branch | current branch differs from `Branch:` | stop and ask: the user switches to the recorded branch, or confirms work on the current one |
| Files in scope | commits or uncommitted changes in scope files that no entry records | every finding about those files is stale: re-read them before use |
| `Baseline` (`DEV:`) | scope files or tests changed | run the `Checks` again before the next code change |
| `Gate` (`DEV:`) | code or tests changed after the last gate round | gate result becomes `NOT_RUN`; the work resumes at P7 at the latest |
| `Acceptance` (`DEV:`) | code or tests changed after a criterion was accepted | that acceptance is void; P9 asks again |
| `Open` | an `OPEN-NNN` blocks the next phase | ask about it in the first checkpoint |

- Report each check as `PASS`, `STALE: <what changed>` or `UNKNOWN` (no git repository, command rejected). Never
  reuse a stale or unchecked finding as if it were current.
- Two sessions must not write to one context file. When the user says another chat still works on the task,
  stop and let them finish it there.

### 4. Resume point

- `DEV:` the first phase whose exit criteria are not all met, after the freshness effects above. A
  `SELF-REVIEW` gate and `TEST-WAIVER-NNN` keep their rules from `dev-change.md`.
- Other modes: the `Next:` option the user chose at the last checkpoint; when no choice was recorded, that
  checkpoint again.
- Counters carry over: gate rounds, attempts per finding and iterations continue from the recorded values. A new
  session does not reset the limit of 3 gate rounds or 2 attempts per finding.
- Decisions stay valid only for unchanged scope: `DEC-NNN`, `ACCEPTED-RISK` and waivers whose files or criteria
  changed go back to the user.

### 5. Continue

- Keep the same context file and its numbering (`OPEN-NNN`, `ASSUMPTION-NNN`, `RISK-NNN`, rounds). Never create a
  second file for the same task.
- Append an entry `## RESUME — <YYYY-MM-DD HH:MM>` (time from the executor `help` line `Czas lokalny:`) with the state found, the freshness results and the resume
  point; set `status: in-progress`.
- The first checkpoint shows the state, the freshness table and the resume point. `Next:` 1. continue from
  `<point>` (recommended) · 2. go back to an earlier phase · 3. close the task as it is. Then the normal 3x3 loop
  or `DEV:` cycle runs.
- `AUTO: RESUME: <task>` takes option 1 and keeps every stop of AUTO mode; P9 acceptance is never automatic.
