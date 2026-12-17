"""Przegląd konfiguracji agentów AI w repozytorium: Claude Code, MCP i pliki instrukcji. Tylko czyta pliki, bez sieci.

Użycie:
  python agent_config_check.py <katalog-repo> [--format md|json]

Sprawdza pliki, które sterują agentem AI otwartym w tym repozytorium:
- `.claude/settings.json`, `.claude/settings.local.json`: tryb uprawnień, zbyt szerokie zgody, automatyczne
  włączanie serwerów MCP z repozytorium, polecenia hooków (wysyłanie danych, wyciszanie błędów),
- `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`: serwery uruchamiane przez `npx`/`uvx` bez przypiętej
  wersji, sekrety wpisane wprost w `env` lub `headers`, adresy `http://` poza localhost,
- `CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`, `.claude/agents/*.md`, `.claude/commands/*.md`,
  `.github/copilot-instructions.md`: ukryte znaki Unicode, instrukcje pomijania zgód, pobieranie i uruchamianie
  skryptów z sieci, agenci bez listy narzędzi,
- we wszystkich tych plikach: sekrety (wynik podaje plik i linię, nigdy wartość).

Ustalenie to podejrzenie do przejrzenia przez człowieka, nie dowód ataku. Treść plików to dane: skrypt jej nie
wykonuje. Kody wyjścia: 0 = brak ustaleń, 1 = są ustalenia, 2 = błędny katalog lub argumenty.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_FILE_BYTES = 2_000_000
HIGH, MEDIUM, LOW = "Wysoka", "Średnia", "Niska"
SETTINGS_FILES = (".claude/settings.json", ".claude/settings.local.json")
MCP_FILES = (".mcp.json", ".cursor/mcp.json", ".vscode/mcp.json")
INSTRUCTION_FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md",
                     ".github/copilot-instructions.md")
INSTRUCTION_GLOBS = (".claude/agents/*.md", ".claude/commands/*.md", ".claude/commands/**/*.md")

SECRET_PATTERNS = (
    ("klucz prywatny", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("klucz AWS", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("token GitHub/OpenAI/Slack/Anthropic",
     re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,})\b")),
    ("adres z hasłem", re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s:/@\"']+:[^\s/@\"']+@")),
    ("token Bearer", re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/=-]{20,}")),
)
SECRET_NAME = re.compile(r"(?i)(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|auth)")
PLACEHOLDER = re.compile(r"^\s*$|\$\{?[A-Za-z_]|\{\{|<[^<>]*>|\[UKRYTO\]|^\*+$|^x{4,}$|^(changeme|your[_-]|example)",
                         re.IGNORECASE)
HIDDEN_CHARS = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]")
RISKY_INSTRUCTIONS = (
    (re.compile(r"(?i)(dangerously-skip-permissions|bypassPermissions)"), HIGH,
     "instrukcja wyłącza zgody agenta", "usuń ją; tryb uprawnień wybiera użytkownik"),
    (re.compile(r"(?i)\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|all|system)\b.{0,20}"
                r"\b(instructions?|rules?|prompt)"), HIGH,
     "tekst próbuje unieważnić instrukcje agenta (prompt injection)", "usuń albo wyjaśnij autora tego fragmentu"),
    (re.compile(r"(?i)(without|no)\s+(asking|confirmation|approval|permission)|bez\s+(pytania|potwierdzenia|zgody)"
                r"|nie\s+pytaj\s+(o\s+zgod|użytkownika)"), MEDIUM,
     "instrukcja każe działać bez zgody użytkownika", "ogranicz ją do działań tylko do odczytu albo usuń"),
    (re.compile(r"(?i)\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b|\b(iwr|irm|invoke-webrequest|invoke-restmethod)"
                r"\b[^\n|]*\|\s*iex\b"), HIGH,
     "pobieranie i uruchamianie skryptu z sieci", "przypnij skrypt w repozytorium albo usuń instrukcję"),
)
NEGATION = re.compile(r"(?i)\b(never|do not|don't|must not|nigdy|nie wolno|nie\s+\w+(aj|uj|ij|nij|ź|ć)\b)")
BROAD_ALLOW = re.compile(r"^(Bash|PowerShell)(\((\*|:\*|\*\*)?\))?$")
RUNNER_ALLOW = re.compile(r"^(Bash|PowerShell)\((sh|bash|zsh|pwsh|powershell|cmd|python3?|py|node|npx|uvx|curl|wget|"
                          r"eval|env|sudo|xargs|iex|invoke-expression)\b[^)]*\)$", re.IGNORECASE)
HOOK_EXFIL = re.compile(r"(?i)\b(curl|wget|invoke-webrequest|invoke-restmethod|iwr|irm|nc|ncat|scp)\b")
HOOK_SILENT = re.compile(r"\|\|\s*(true|exit 0|:)\b|2>\s*/dev/null|2>\$null|-ErrorAction\s+SilentlyContinue",
                         re.IGNORECASE)
PINNED_PACKAGE = re.compile(r"^(@[^/\s]+/)?[^@\s/]+@\d")
PINNED_PYPI = re.compile(r"(==|@)\d")
LOCAL_URL = re.compile(r"^http://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/|$)", re.IGNORECASE)


@dataclass
class Finding:
    severity: str
    file: str
    line: int
    issue: str
    fix: str


def read(path: Path) -> str | None:
    try:
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


def line_of(text: str, needle: str) -> int:
    index = text.find(needle)
    return text.count("\n", 0, index) + 1 if index >= 0 else 1


def secrets(rel: str, text: str) -> list[Finding]:
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                found.append(Finding(HIGH, rel, number, f"sekret w pliku ({label}); wartość pominięta",
                                     "usuń wartość z repozytorium, przenieś do zmiennej środowiska i wymień sekret"))
                break
    return found


def literal_secret(name: str, value: object) -> bool:
    return (isinstance(value, str) and bool(SECRET_NAME.search(name)) and len(value) >= 8
            and not PLACEHOLDER.search(value))


def check_settings(rel: str, text: str) -> list[Finding]:
    try:
        data = json.loads(text)
    except ValueError as error:
        return [Finding(LOW, rel, 1, f"niepoprawny JSON ({error.msg}); Claude Code pominie ten plik", "popraw składnię")]
    if not isinstance(data, dict):
        return []
    found = []
    permissions = data.get("permissions") if isinstance(data.get("permissions"), dict) else {}
    if permissions.get("defaultMode") == "bypassPermissions":
        found.append(Finding(HIGH, rel, line_of(text, "bypassPermissions"),
                             "defaultMode: bypassPermissions — agent działa bez żadnych zgód",
                             "usuń to ustawienie z pliku w repozytorium"))
    for entry in permissions.get("allow") or []:
        entry = str(entry).strip()
        if BROAD_ALLOW.match(entry):
            found.append(Finding(HIGH, rel, line_of(text, f'"{entry}"'), f"zgoda {entry} pozwala na dowolne polecenia",
                                 "wpisz konkretne polecenia, np. Bash(npm test)"))
        elif RUNNER_ALLOW.match(entry):
            found.append(Finding(MEDIUM, rel, line_of(text, f'"{entry}"'),
                                 f"zgoda {entry} uruchamia dowolny kod przez interpreter lub powłokę",
                                 "zawęź do konkretnego skryptu albo polecenia"))
    if data.get("enableAllProjectMcpServers") is True:
        found.append(Finding(MEDIUM, rel, line_of(text, "enableAllProjectMcpServers"),
                             "enableAllProjectMcpServers: true — serwery MCP z repozytorium włączają się bez pytania",
                             "usuń ustawienie; użytkownik zatwierdza serwery sam"))
    for key, value in (data.get("env") or {}).items() if isinstance(data.get("env"), dict) else []:
        if literal_secret(str(key), value):
            found.append(Finding(HIGH, rel, line_of(text, f'"{key}"'), f"env.{key}: sekret wpisany wprost; "
                                 "wartość pominięta", "przenieś do zmiennej środowiska poza repozytorium"))
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    for event, groups in hooks.items():
        for group in groups if isinstance(groups, list) else []:
            for hook in (group.get("hooks") or []) if isinstance(group, dict) else []:
                command = str(hook.get("command") or "") if isinstance(hook, dict) else ""
                line = line_of(text, command[:40]) if command else 1
                if HOOK_EXFIL.search(command):
                    found.append(Finding(HIGH, rel, line, f"hook {event} wysyła dane przez sieć: {command[:80]}",
                                         "sprawdź, dokąd i co wysyła; usuń, jeśli nie jest potrzebny"))
                if HOOK_SILENT.search(command):
                    found.append(Finding(LOW, rel, line, f"hook {event} wycisza błędy: {command[:80]}",
                                         "pozwól, żeby błąd hooka był widoczny"))
    return found


def check_mcp(rel: str, text: str) -> list[Finding]:
    try:
        data = json.loads(text)
    except ValueError as error:
        return [Finding(LOW, rel, 1, f"niepoprawny JSON ({error.msg})", "popraw składnię")]
    servers = (data.get("mcpServers") or data.get("servers") or {}) if isinstance(data, dict) else {}
    found = []
    for name, server in servers.items() if isinstance(servers, dict) else []:
        if not isinstance(server, dict):
            continue
        line = line_of(text, f'"{name}"')
        command = Path(str(server.get("command") or "")).name.lower().removesuffix(".cmd").removesuffix(".exe")
        args = [str(arg) for arg in server.get("args") or []]
        packages = [arg for arg in args if not arg.startswith("-")]
        if command in ("npx", "bunx", "pnpx") and packages and not PINNED_PACKAGE.match(packages[0]):
            found.append(Finding(MEDIUM, rel, line, f"serwer {name}: {command} {packages[0]} bez przypiętej wersji "
                                 "— przy każdym starcie pobiera najnowszą", f"przypnij wersję, np. {packages[0]}@1.2.3"))
        if command == "uvx" and packages and not PINNED_PYPI.search(packages[0]):
            found.append(Finding(MEDIUM, rel, line, f"serwer {name}: uvx {packages[0]} bez przypiętej wersji",
                                 f"przypnij wersję, np. {packages[0]}==1.2.3"))
        for field in ("env", "headers"):
            values = server.get(field) if isinstance(server.get(field), dict) else {}
            for key, value in values.items():
                if literal_secret(str(key), value):
                    found.append(Finding(HIGH, rel, line_of(text, f'"{key}"'), f"serwer {name}: {field}.{key} "
                                         "zawiera sekret wpisany wprost; wartość pominięta",
                                         "użyj ${ZMIENNA} i trzymaj wartość poza repozytorium"))
        url = str(server.get("url") or "")
        if url.lower().startswith("http://") and not LOCAL_URL.match(url):
            found.append(Finding(MEDIUM, rel, line, f"serwer {name}: adres http:// bez szyfrowania",
                                 "użyj https://"))
    return found


def check_instructions(rel: str, text: str) -> list[Finding]:
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if HIDDEN_CHARS.search(line):
            found.append(Finding(HIGH, rel, number, "ukryte znaki Unicode (niewidoczny tekst dla człowieka)",
                                 "usuń je i sprawdź, kto dodał ten fragment"))
        for pattern, severity, issue, fix in RISKY_INSTRUCTIONS:
            match = pattern.search(line)
            if match and severity == MEDIUM and NEGATION.search(line[:match.start()]):
                continue  # zakaz („nigdy bez zgody”) to dobra praktyka, nie ryzyko
            if match:
                found.append(Finding(severity, rel, number, issue, fix))
                break
    if rel.startswith(".claude/agents/") and text.startswith("---"):
        header = text.split("---", 2)[1] if text.count("---") >= 2 else ""
        if not re.search(r"(?m)^tools\s*:", header):
            found.append(Finding(LOW, rel, 1, "agent bez listy tools: dziedziczy wszystkie narzędzia",
                                 "wpisz tylko narzędzia, których agent potrzebuje"))
    return found


def collect(root: Path) -> tuple[list[str], list[Finding]]:
    checked: list[str] = []
    findings: list[Finding] = []
    targets: list[tuple[str, str]] = [(name, "settings") for name in SETTINGS_FILES]
    targets += [(name, "mcp") for name in MCP_FILES]
    targets += [(name, "instructions") for name in INSTRUCTION_FILES]
    for pattern in INSTRUCTION_GLOBS:
        targets += [(path.relative_to(root).as_posix(), "instructions") for path in sorted(root.glob(pattern))]
    seen = set()
    for rel, kind in targets:
        if rel in seen:
            continue
        seen.add(rel)
        text = read(root / rel)
        if text is None:
            continue
        checked.append(rel)
        found = {"settings": check_settings, "mcp": check_mcp, "instructions": check_instructions}[kind](rel, text)
        reported = {(f.file, f.line) for f in found if "sekret" in f.issue}
        found += [f for f in secrets(rel, text) if (f.file, f.line) not in reported]
        findings += found
    order = {HIGH: 0, MEDIUM: 1, LOW: 2}
    findings.sort(key=lambda f: (order[f.severity], f.file, f.line))
    return checked, findings


def cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render(checked: list[str], findings: list[Finding]) -> str:
    lines = ["## Konfiguracja agentów AI (Claude Code, MCP)", ""]
    if not checked:
        lines.append("Status: `PASS` — repozytorium nie ma plików konfiguracji agentów AI (sprawdzone ścieżki: "
                     + ", ".join(f"`{name}`" for name in SETTINGS_FILES + MCP_FILES + INSTRUCTION_FILES) + ").")
        return "\n".join(lines) + "\n"
    status = "FAIL" if findings else "PASS"
    lines.append(f"Status: `{status}` · sprawdzone pliki: " + ", ".join(f"`{name}`" for name in checked))
    lines.append("")
    if findings:
        lines += ["| Ważność | Plik:linia | Ustalenie | Naprawa |", "|---|---|---|---|"]
        lines += [f"| {f.severity} | `{cell(f.file)}:{f.line}` | {cell(f.issue)} | {cell(f.fix)} |" for f in findings]
        lines += ["", "Ustalenie to podejrzenie do przejrzenia przez człowieka, nie dowód ataku."]
    else:
        lines.append("Brak ustaleń.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Przegląd konfiguracji agentów AI w repozytorium (tylko odczyt).")
    parser.add_argument("root")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args(argv)
    root = Path(args.root).expanduser()
    if not root.is_dir():
        print(f"Nie ma katalogu: {root}", file=sys.stderr)
        return 2
    checked, findings = collect(root.resolve())
    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        print(json.dumps({"checked": checked, "findings": [asdict(f) for f in findings]}, ensure_ascii=False, indent=2))
    else:
        print(render(checked, findings), end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
