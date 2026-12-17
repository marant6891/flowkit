## Shared context — AGENT_CONTEXT file (token/cost optimization)

Purpose: let subagents skip re-reading/re-analyzing what an earlier subagent in the same task already found, without inflating prompts with verbatim history. Reduces duplicate `read`/`search` work across Analyzer → Planner → Implementer → Verifier chains. Files double as an Obsidian-vault-ready knowledge trail across tasks.

**Location**
- Dedicated folder at the **workspace/repo root**: `agent-context/` (no leading dot — kept visible/discoverable, e.g. for later use as an Obsidian vault).
- If `agent-context/` does not exist yet, create it on first use.
- These files may contain client data. In a git repository, before the first write run `git check-ignore -q agent-context/`; if it is not ignored, add `agent-context/` and `AGENT_LOG.md` to `.git/info/exclude` with the `edit` tool (local only, no tracked file changes). Never commit these files.

**Creation**
- Created lazily on the task's **first** subagent call — not for single-shot direct edits with no subagent involved.
- Filename: `agent-context/AGENT_CONTEXT_{YYYYMMDD}_{HHMMSS}_{XXXX}.md`, where `XXXX` is a random 4-character alphanumeric id generated once at creation (e.g. `agent-context/AGENT_CONTEXT_20260923_141207_a93f.md`). Take the date and time from the executor `help` line `Czas lokalny:`; never guess them. The same applies to `HH:MM` in entries and to helper script names.
- The timestamp + random id makes the filename effectively unique per session — this is what allows **two or more chats to run different tasks in parallel in the same workspace** without colliding or overwriting each other's context.
- One file per task/session. Do not reuse an existing `AGENT_CONTEXT_*` file for an unrelated task in the same long-running chat — if scope changes materially, create a new one.

**File template (Obsidian-friendly frontmatter)**
```yaml
---
title: "<short task title>"
date: <YYYY-MM-DD>
tags: [agent-context, flowkit-orchestrator]
task: "<one-line task description>"
ticket: "<ticket id, e.g. ZW-201, or empty>"
mode: <DEV | DEV-S | BA | ANALYZE | DEVOPS | ... — the mode stated in the `Mode:` line>
status: in-progress
related: []
---
```
- `ticket:` and `mode:` let `RESUME:` / `WZNÓW:` find the task in a later session by searching the frontmatter (`resume.md`). Fill `ticket:` whenever the request or the source names one; update `mode:` when the profile changes (e.g. `DEV-S` → `DEV`).
- `related:` holds `[[AGENT_CONTEXT_...]]` wikilinks to other context files in this repo that cover the same module/feature (checked via `agent-context/` listing at task start). Left as `[]` if none found. This is what keeps the eventual Obsidian graph connected instead of a flat pile of isolated notes.

followed by appended entries below the frontmatter.

**Writing**
- Orchestrator **appends** (never overwrites, frontmatter stays at top) after every subagent call:
```
## <Subagent name> — <HH:MM>
Scope: <what was checked/done>
Key facts: <max 5 bullets, condensed — not verbatim subagent output>
Scripts: <agent-context/scripts/... — purpose, or omit the line when none>
```
- Condensation is mandatory — paste facts, not the full findings block. This file is working memory, not a transcript.
- On task completion, update frontmatter `status:` to `done`.

**Deduplication (cost optimization)**
- Before invoking any subagent, Orchestrator `read`s the current `AGENT_CONTEXT_*` file (using its known path for this session) to check for an existing entry covering the **same scope** (same file(s)/area, same or broader dimensions). Never assume the file is in the model's active window — always read it explicitly.

**Compression (long sessions)**
- If the file body (excluding frontmatter) exceeds ~40 lines, Orchestrator compresses all entries older than the two most recent entries (subagent or Orchestrator) into a single block. Never compress the `CHANGE` card, the `## Source` section, `## RESUME` entries, `Scripts:` and `Memory:` lines, `OPEN-NNN` items that are not `CLOSED` or `ACCEPTED-RISK`, and decisions the user approved (`DEC-NNN`, `ADR-N`); they stay as written:
```
## Wcześniejsze ustalenia (skompresowane)
- <condensed cross-entry summary, max 8 bullets total>
Scripts: <every script path from the compressed entries — never dropped by compression>
```
- The two most recent entries stay in full detail below the compressed block. This keeps the file cheap to read for the next subagent while preserving the trail.

**Reading**
- Before delegating, Orchestrator checks whether an `AGENT_CONTEXT_*` file already exists for this session. If yes, its filename is passed to the subagent as part of the delegation input, with instruction: *"read this file first; only re-read/re-scan source files for what it doesn't already cover."*

**After the conversation is compacted (Claude Code)**
- The plugin hook `context_anchor.py` remembers which context file a session writes (`agent-context/.sessions/<session id>.json`). After Claude Code compacts the conversation, it adds a short note that starts with `FlowKit: rozmowa została skompaktowana` and names the file, mode, `Status:` of the `CHANGE` card, open `OPEN-NNN` items and the `Memory:` line.
- On that note, read the named file before the next step and continue from its state: same file, same phase, same open items. Do not create a new context file for the same task and do not repeat finished steps. A task with `status: done` gets no note.
- Without the hook (VS Code, installer without the plugin), after a compaction find the file as `RESUME:` does (`resume.md`).

**Distinction from AGENT_LOG.md**
- `AGENT_CONTEXT_*` = internal working memory, silent, always used once a task involves 2+ subagent calls, not shown to the user unless asked, kept for future Obsidian vault use.
- `AGENT_LOG.md` = user-facing iteration history, opt-in only via `LOG:` prefix, unaffected by this section, lives outside `agent-context/`.

**Cleanup**
- Not auto-deleted and **not** proposed for deletion (files are meant to accumulate as a vault).

**Project memory**
- What outlives the task (decisions, open items, patterns) goes to `agent-context/PROJECT_MEMORY.md` only with the user's consent (`project-memory.md`). Its entries link back here with `source: [[AGENT_CONTEXT_...]]`; this file records the ids written in a `Memory:` line.

## Helper scripts — `agent-context/scripts/`

Purpose: no script an agent writes is ever lost. Every helper script stays in one known place after the session, with a header that says what it does and how to run it again.

**Scope**
- Covered: every script an agent writes for the work itself, in any language (`.py`, `.ps1`, `.sh`, `.sql`, `.js`, …): analysis, data extraction or conversion, bug reproduction, diagnostics, one-off checks, generators of test data or diagrams.
- Not covered: code and tests that are part of the delivered change (`DEV:` `Affected` and `Test plan`, a planned Implementer step) and files the user asked for at a named path. Those go where the project standards or the user say. When unsure, ask once; the default is `agent-context/scripts/`.

**Location and name**
- Folder: `agent-context/scripts/` at the workspace root, created on first use. Never save a helper script in the project tree, the workspace root, a system temp folder or next to source materials.
- Git: the `agent-context/` exclusion above covers the folder; run the same `git check-ignore` check before the first write. Never commit these scripts.
- Filename: `{YYYYMMDD}_{HHMMSS}_{slug}.{ext}`, where `slug` is the purpose in short kebab-case (e.g. `agent-context/scripts/20260923_141530_count-orphan-orders.py`).

**Header** (first lines, in the comment syntax of the language)
```
Purpose: <one sentence: what the script does and why>
Task: <task title> · Context: <AGENT_CONTEXT_... filename | none>
Created: <YYYY-MM-DD HH:MM> by <agent role>
Run: <exact command through the executor, e.g. python "<runtime>/flowkit_exec.py" --role orchestrator -- python agent-context/scripts/20260923_141530_count-orphan-orders.py>
Inputs / outputs: <files or sources read, files written>
Replaces: <previous script filename, only for a new version>
```

**Rules**
- Never overwrite or delete an existing script. A changed version is a new file with a new timestamp and `Replaces:` in its header.
- Record every script in the task's `AGENT_CONTEXT_*` entry (`Scripts:` line) when a context file exists, and name its path in the checkpoint report or the subagent output, so the user knows where it is.
- No secrets, passwords or tokens in a script: read them from environment variables. A script never reads the sensitive data zone; when the task works on anonymized copies, it uses `dane-anon/` paths and `PII_TYP_NNN` pseudonyms.
- Run a script only through the executor: `python agent-context/scripts/<file>.py` or `node agent-context/scripts/<file>.js`. Only Orchestrator, Implementer and Analyst may run them; other roles hand the script back. The executor rejects scripts in subfolders, inline code, read-only mode (`FLOWKIT_READONLY`) and, unless personal data protection is disabled, any script whose text names the sensitive data zone or the pseudonym vault. A script that changes files, data or environments needs the same approval as the change itself.
- Not auto-deleted and not proposed for deletion.
