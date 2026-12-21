# GitHub Copilot Instructions for FlowKit

This repository provides reusable **Agent Skills** and **Agents** for Business/Systems Analysts and DevOps Engineers. All skills operate strictly on user-provided source materials and never invent facts, dates, or requirements.

## Repository Structure

**Skills** are located under `skills/<skill-name>/`. Each skill contains:
- `SKILL.md` — main instructions with YAML frontmatter (`name`, `version`, `tags`, `description`).
- `checklists/` — quality-gate checklists to run before delivering output.
- `examples/` — concrete input → output transformations.
- `references/` — supporting guides (formats, terminology, mapping rules).
- `templates/` — fallback output templates when the user has no custom template.
- `CHANGELOG.md` — version history of the skill.

**Agents** are located under `agents/`. Each `*_agent.md` file is a Claude Code agent definition with YAML frontmatter. The main orchestrator is `flowkit-orchestrator_agent.md`.

## When to Activate a Skill

Activate a skill when the user requests an output that matches the skill's `description`. Key triggers:
- User has an **idea, concept or problem** and wants a **guided requirements workshop** up to the target document, or asks to resume a workshop → `flowkit-requirements-workshop` (always interactive, ask and wait at every gate)
- User asks to create, update or review a **PT, PRD, change spec, or requirements document** (including UPDATE and REVIEW CLIENT) → `flowkit-client-pt-prd-writer`
- User provides a **meeting transcript (.vtt, .docx)** and asks for a **summary or email** → `flowkit-client-meeting-recap`
- User asks for **documentation of an existing solution** — **end-user help, user guide, manual, quick start, FAQ, admin guide or technical documentation** — based on its **source code**, for a given audience and Word template → `flowkit-client-solution-docs-writer`
- User pastes a **draft e-mail or chat message to a client** and asks to **improve, soften, shorten or turn it into a written confirmation ("dupokrytka")** → `flowkit-client-message-editor`
- User asks for a **postmortem, RCA, incident report** → `flowkit-devops-incident-postmortem`
- User asks for a **reliability or SRE review, SLO, alerts, probes, resource limits, scaling, backup, GitOps (Argo CD, Flux) or resource cost** → `flowkit-devops-sre-review`
- User points to a repository and asks for a **quick security audit, dependency or vulnerability (CVE) review, outdated or end-of-life (EOL) versions, or what to update** → `flowkit-devops-security-audit` (direct and transitive dependencies checked against OSV.dev by `scripts/osv_check.py`, read-only tools only, no CVEs from memory, missing tool = `NOT_RUN`, never install anything; Markdown report plus HTML from `scripts/render_report.py`)
- User asks for a **SQL query, database or analytical report (KPI, trends, period comparison, ranking, cohorts), data check, INSERT, UPDATE or DELETE** → `flowkit-sql-data-assistant`
- Materials contain **personal data** (clients, patients, employees, PESEL, e-mails, phones, addresses, database exports), or the user writes `PII:`, "dane wrażliwe", "RODO", "zanonimizuj" → `flowkit-pii-guard` first (local anonymization, work only on `dane-anon/` with pseudonyms `PII_TYP_NNN`, real values back with `pii-restore`), then the matching skill. Copilot has no hooks: never open files in `dane-wrazliwe/`; ask the user to run `python .github/flowkit/runtime/pii_guard.py anonymize dane-wrazliwe` when the executor is not available

When activating a skill, read the full `SKILL.md` and all files referenced inside it before generating output.

## Main agent — flowkit-orchestrator

The `flowkit-orchestrator` agent is the single entry point. It coordinates subagents using a strict 3-step iteration loop:
- Each iteration: ≤3 steps → summarize → ask user → repeat
- Supported prefixes: `ANALYZE:` `VERIFY:` `PLAN:` `SPEC:` `DRY:` `LOG:` `DEVOPS:` `DIAG:` `BA:` `QA:` `TEST:` `UAT:` `GRILL:`/`PRZEPYTAJ:` `WORKSHOP:`/`WARSZTAT:` `SQL:` `PII:` `DEV:`/`ZMIANA:` `RESUME:`/`WZNÓW:` `SHIP:` `AUTO:` (whole task on recommendations, no checkpoint stops except high-risk actions; not combinable with `GRILL:` or the workshop) `FAST:` `STRICT:`. Prefixes are optional: without one the orchestrator selects the action from the request
- Testing: `TEST:` writes test cases linked to requirements and has them reviewed by the verifier (`TEST-AUDIT:` — coverage, case quality, missing negative and boundary cases); `UAT:` prepares user acceptance testing
- `DEV:` runs the development change cycle from a ticket or documentation (`runtime/procedures/dev-change.md`): topic, solution, standards (found or proposed and confirmed), plan, implementation, a mandatory automated test per acceptance criterion, a quality gate by the verifier (`CHANGE-AUDIT:` G1 Goal to G7 Regression) that sends each failure back to the phase that caused it and re-checks the whole change, baseline code and test rules `CQ-N`/`TS-N` where the project has none (`runtime/procedures/dev-standards.md`), user acceptance of each criterion (never automatic), and a commit prepared only after acceptance and approval
- `RESUME:` continues an interrupted task from its `agent-context/AGENT_CONTEXT_*` file: shows the state, checks what changed since the last entry (branch, files in scope; a stale `DEV:` baseline, gate or acceptance is redone) and continues in the same file from the first unmet phase (`runtime/procedures/resume.md`)
- Project memory `agent-context/PROJECT_MEMORY.md` keeps decisions (`PDEC-NNN`), open items (`POPEN-NNN`) and patterns (`PAT-NNN`) between tasks: matching entries are read at task start, new ones are written only with the user's consent, entries are never deleted (`runtime/procedures/project-memory.md`)
- `GRILL:` questions the user about a plan, decision or document in dependency-ordered rounds with recommendations, looks facts up instead of asking, and ends with confirmed decisions (`runtime/procedures/grilling.md`)
- Subagents (hidden from the agent picker, called by the orchestrator): `flowkit-code-analyzer`, `flowkit-verifier`, `flowkit-planner`, `flowkit-implementer`, `flowkit-devops`, `flowkit-product-owner`, `flowkit-diagnostics`, `flowkit-analyst`, `flowkit-validator`

See [`agents/flowkit-orchestrator_agent.md`](../agents/flowkit-orchestrator_agent.md) for full protocol.

## Core Rules (All Skills & AI Agents)

- **No direct push to `main` or `develop`:** All changes must be developed on feature branches (`feat/*`, `fix/*`, `docs/*`) and merged into `develop` through Pull Requests after CI validation passes; `develop` is tested in a real install and released to `main` through a release Pull Request (see `DEVELOPMENT.md` 1.4).
- **No hallucination:** Every fact in output must come from user-provided materials. Missing data → mark as `DO POTWIERDZENIA` (w skillach z rejestrem tematów także `OPEN-NNN`), or `Brak danych`.
- **User's template takes priority** over the skill's fallback template.
- **Plain language (PL and EN):** client-facing text follows [`runtime/procedures/plain-language.md`](../runtime/procedures/plain-language.md): key point first, short sentences (PL ≤ 20 words, EN ≤ 25), verbs instead of nominalizations (*„zmienić”*, not *„dokonać zmiany”*), no corporate jargon or syntactic calques, no Polish-English false friends. Check with `python runtime/plain_language.py <file>` (`--strict` for final versions).
- **No sensitive data in commits:** No client names, credentials, tokens, or production hostnames.
- **Always validate before PR:** Run `python scripts/validate_skills.py` to ensure all skills meet structure and frontmatter requirements.

## Detailed Engineering Guidelines

See [`DEVELOPMENT.md`](../DEVELOPMENT.md) for full branch strategy, conventional commits, quality standards, and security policies.

## Contributing a New Skill

Copy `skills/_template/`, rename `SKILL.template.md` to `SKILL.md`, fill in its frontmatter, and add the skill to the catalog table in `README.md`. The CI pipeline validates frontmatter on every push and PR.
