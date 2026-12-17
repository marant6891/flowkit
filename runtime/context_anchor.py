"""Kotwica kontekstu: po kompaktacji rozmowy agent wraca do swojego pliku AGENT_CONTEXT.

Dwa tryby, oba jako hook wtyczki Claude Code:

- `record` (PostToolUse dla Write/Edit/MultiEdit): gdy zapis dotyczy `agent-context/AGENT_CONTEXT_*.md`,
  zapamiętuje powiązanie sesji z tym plikiem w `agent-context/.sessions/<session_id>.json`.
- `anchor` (SessionStart z matcherem `compact`): gdy sesja ma powiązanie, a plik ma `status: in-progress`,
  dodaje do kontekstu kilka linii: ścieżkę pliku, tryb, fazę z karty CHANGE, otwarte `OPEN-NNN` i linię
  `Memory:`. Sesja bez FlowKit nie dostaje nic.

Hook nie blokuje narzędzi, nie zmienia plików projektu i zawsze kończy się kodem 0. Treść pliku kontekstu
nie trafia do dziennika ani poza projekt.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

CONTEXT_DIR = "agent-context"
SESSIONS_DIR = ".sessions"
CONTEXT_FILE = re.compile(r"^AGENT_CONTEXT_[\w-]+\.md$")
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
EDIT_TOOLS = {"Write", "Edit", "MultiEdit"}
MAX_AGE_DAYS = 14
MAX_READ_BYTES = 512 * 1024
MAX_OPEN_ITEMS = 5
MAX_LINE_CHARS = 300
OPEN_ITEM = re.compile(r"\b(OPEN-\d+)\b([^·\n]*)")
CLOSED_MARK = re.compile(r"\b(CLOSED|ACCEPTED-RISK)\b")


def context_root(file_path: str) -> Path | None:
    """Katalog projektu, gdy ścieżka wskazuje plik `agent-context/AGENT_CONTEXT_*.md`, inaczej None."""
    path = Path(re.sub(r"^/([a-zA-Z])/", r"\1:/", file_path)).expanduser()
    if not CONTEXT_FILE.match(path.name) or path.parent.name != CONTEXT_DIR:
        return None
    return path.parent.parent


def sessions_dir(root: Path) -> Path:
    return root / CONTEXT_DIR / SESSIONS_DIR


def prune(directory: Path, now: float) -> None:
    for old in directory.glob("*.json"):
        try:
            if now - old.stat().st_mtime > MAX_AGE_DAYS * 86400:
                old.unlink()
        except OSError:
            pass


def record(data: dict, now: float | None = None) -> Path | None:
    """Zapisuje powiązanie sesji z plikiem kontekstu. Zwraca ścieżkę wpisu albo None."""
    if data.get("tool_name") not in EDIT_TOOLS:
        return None
    session = str(data.get("session_id") or "")
    tool_input = data.get("tool_input") or {}
    raw = str(tool_input.get("file_path") or "")
    if not SESSION_ID.match(session) or not raw:
        return None
    path = Path(re.sub(r"^/([a-zA-Z])/", r"\1:/", raw)).expanduser()
    if not path.is_absolute():
        path = Path(str(data.get("cwd") or ".")) / path
    root = context_root(str(path))
    if root is None:
        return None
    now = time.time() if now is None else now
    directory = sessions_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    prune(directory, now)
    entry = directory / f"{session}.json"
    relative = f"{CONTEXT_DIR}/{path.name}"
    try:
        current = json.loads(entry.read_text(encoding="utf-8")) if entry.exists() else {}
    except (OSError, ValueError):
        current = {}
    if isinstance(current, dict) and current.get("context") == relative:
        entry.touch()
        return entry
    entry.write_text(json.dumps({"context": relative}, ensure_ascii=False), encoding="utf-8")
    return entry


def find_entry(cwd: Path, session: str) -> tuple[Path, Path] | None:
    """Szuka wpisu sesji w katalogu roboczym i jego katalogach nadrzędnych. Zwraca (projekt, plik kontekstu)."""
    for root in (cwd, *cwd.parents):
        entry = sessions_dir(root) / f"{session}.json"
        if not entry.is_file():
            continue
        try:
            data = json.loads(entry.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        name = Path(str(data.get("context") or "")).name if isinstance(data, dict) else ""
        if not CONTEXT_FILE.match(name):
            return None
        context = root / CONTEXT_DIR / name
        return (root, context) if context.is_file() else None
    return None


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    block = text.split("---", 2)[1] if text.count("---") >= 2 else ""
    fields: dict[str, str] = {}
    for line in block.splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() and not key.startswith((" ", "\t", "-")):
            fields[key.strip()] = value.strip().strip("\"'")
    return fields


def last_line(text: str, prefix: str) -> str | None:
    found = None
    for line in text.splitlines():
        if line.strip().startswith(prefix):
            found = line.strip()
    return found[:MAX_LINE_CHARS] if found else None


def open_items(text: str) -> list[str]:
    """Najnowszy stan każdego `OPEN-NNN`: późniejsza wzmianka zastępuje wcześniejszą."""
    state: dict[str, str] = {}
    for match in OPEN_ITEM.finditer(text):
        state[match.group(1)] = match.group(2).strip(" :→-")
    items = [f"{key} {value}".strip() for key, value in state.items() if not CLOSED_MARK.search(value)]
    return [item[:MAX_LINE_CHARS] for item in items]


def anchor_text(root: Path, context: Path) -> str | None:
    try:
        with context.open("rb") as handle:
            text = handle.read(MAX_READ_BYTES).decode("utf-8", "replace")
    except OSError:
        return None
    meta = frontmatter(text)
    if meta.get("status", "in-progress") != "in-progress":
        return None
    relative = context.relative_to(root).as_posix()
    lines = [
        "FlowKit: rozmowa została skompaktowana. Zanim zrobisz kolejny krok, przeczytaj plik kontekstu zadania "
        f"`{relative}` i kontynuuj od zapisanego stanu. Nie zakładaj nowego pliku kontekstu dla tego zadania.",
    ]
    task = meta.get("title") or meta.get("task")
    if task:
        lines.append(f"Zadanie: {task[:MAX_LINE_CHARS]}" + (f" · tryb: {meta['mode']}" if meta.get("mode") else ""))
    status = last_line(text, "Status: phase")
    if status:
        lines.append(f"Karta CHANGE: {status}")
    items = open_items(text)
    if items:
        more = f" (+{len(items) - MAX_OPEN_ITEMS})" if len(items) > MAX_OPEN_ITEMS else ""
        lines.append("Otwarte: " + " · ".join(items[:MAX_OPEN_ITEMS]) + more)
    memory = last_line(text, "Memory:")
    if memory:
        lines.append(memory)
    return "\n".join(lines)


def anchor(data: dict) -> str | None:
    session = str(data.get("session_id") or "")
    if not SESSION_ID.match(session):
        return None
    found = find_entry(Path(str(data.get("cwd") or ".")).resolve(), session)
    return anchor_text(*found) if found else None


def main(argv: list[str]) -> int:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(data, dict):
            return 0
        mode = argv[1] if len(argv) > 1 else ""
        if mode == "record":
            record(data)
        elif mode == "anchor":
            text = anchor(data)
            if text:
                sys.stdout.reconfigure(encoding="utf-8")
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                         "additionalContext": text}}, ensure_ascii=False))
    except Exception:  # noqa: BLE001 - hook nigdy nie może przerwać pracy użytkownika
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
