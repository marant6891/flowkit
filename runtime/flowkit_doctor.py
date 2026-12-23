"""Diagnoza środowiska FlowKit i przygotowanie pliku zgód.

Użycie:
  python flowkit_doctor.py                 # przegląd instalacji, bezpieczeństwa, konfiguracji, bibliotek i narzędzi
  python flowkit_doctor.py --role analyst  # zgody liczone dla wskazanej roli (domyślnie wszystkie)
  python flowkit_doctor.py --json          # wynik w JSON
  python flowkit_doctor.py init            # tworzy ~/.flowkit i pusty allow.json (uruchamia tylko użytkownik)

Przegląd tylko czyta pliki: biblioteki projektu (requirements*.txt, pyproject.toml, package.json) porównuje
z metadanymi pakietów w środowisku projektu, bez uruchamiania pip ani npm. `init` tworzy plik zgód wyłącznie, gdy go nie ma, i nigdy nie dopisuje zgód:
polecenia dopisuje sam użytkownik. Kody wyjścia: 0 = bez błędów (mogą być uwagi), 1 = są błędy, 2 = złe użycie.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flowkit_exec as fx  # noqa: E402
import pii_guard  # noqa: E402

RUNTIME_DIR = Path(__file__).resolve().parent
MIN_PYTHON = (3, 10)
SCHEMA_URL = "https://raw.githubusercontent.com/marant6891/flowkit/main/docs/allow.schema.json"
RUNTIME_FILES = ("flowkit_exec.py", "plain_language.py", "guard_bash.py", "log_tool_event.py", "md_to_docx.py",
                 "docx_review.py",
                 "checkpoint_report.py", "flowkit_doctor.py", "pii_guard.py", "procedures")
AGENT_MARKER = re.compile(r"<!-- FlowKit (\d+\.\d+\.\d+)")
ROLE_KEYS = ("*", *fx.ROLE_COMMANDS)
SECTIONS = ("Instalacja", "Bezpieczeństwo", "Konfiguracja", "Środowisko projektu", "Narzędzia")
ENV_SETUP_HINT = "flowkit_exec.py --role orchestrator -- env-setup"

OK, INFO, WARN, ERROR = "OK", "INFO", "UWAGA", "BŁĄD"


@dataclass
class Check:
    section: str
    status: str
    name: str
    detail: str
    fix: str = ""


def doctor_command() -> str:
    return f'python "{RUNTIME_DIR / "flowkit_doctor.py"}"'


# --- Plik zgód -------------------------------------------------------------------------

def inspect_allow_file(path: Path) -> list[Check]:
    """Ocena pliku zgód: istnienie, składnia, nazwy ról, wpisy aktywne i pominięte, uprawnienia."""
    section = "Bezpieczeństwo"
    if not path.exists():
        return [Check(section, INFO, "Plik zgód", f"{path}: brak (opcjonalny). Bez niego agenci wykonują tylko "
                      "polecenia ze swojej roli.", f"utwórz pusty plik: {doctor_command()} init")]
    if not path.is_file():
        return [Check(section, ERROR, "Plik zgód", f"{path} nie jest plikiem", "usuń lub zmień nazwę tej ścieżki")]
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        return [Check(section, ERROR, "Plik zgód", f"{path}: niepoprawny JSON w linii {error.lineno}, kolumna "
                      f"{error.colno}: {error.msg}. Do czasu poprawy żadna zgoda nie działa.",
                      "popraw składnię (wzór: docs/allow.example.json w repozytorium FlowKit)")]
    except (OSError, UnicodeDecodeError) as error:
        return [Check(section, ERROR, "Plik zgód", f"{path}: nie można odczytać ({error})", "sprawdź uprawnienia")]
    if not isinstance(data, dict):
        return [Check(section, ERROR, "Plik zgód", f"{path}: oczekiwano obiektu JSON; żadna zgoda nie działa.",
                      'użyj układu {"commands": {"*": [], "orchestrator": []}, "pii": "strict"}')]
    commands = data.get("commands", {})
    if not isinstance(commands, dict):
        return [Check(section, ERROR, "Plik zgód", f"{path}: \"commands\" musi być obiektem; żadna zgoda nie działa.",
                      'użyj układu {"commands": {"*": [], "orchestrator": []}}')]

    checks: list[Check] = []
    for key in data:
        if key in ROLE_KEYS:
            checks.append(Check(section, ERROR, "Plik zgód", f"\"{key}\" leży poza obiektem \"commands\": "
                                "te zgody nie działają", f'użyj układu {{"commands": {{"{key}": [...]}}}}'))
        elif key not in ("$schema", "commands", pii_guard.CONFIG_KEY):
            checks.append(Check(section, WARN, "Plik zgód", f"nieznany klucz \"{key}\" jest ignorowany",
                                f"dozwolone klucze: commands, {pii_guard.CONFIG_KEY}"))
    if pii_guard.CONFIG_KEY in data and pii_guard.parse_mode(data[pii_guard.CONFIG_KEY]) is None:
        checks.append(Check(section, WARN, "Plik zgód",
                            f"nieznana wartość \"{pii_guard.CONFIG_KEY}\": {data[pii_guard.CONFIG_KEY]!r}; "
                            "obowiązuje strict", f"użyj jednej z wartości: {', '.join(pii_guard.MODES)}"))
    active: dict[str, list[str]] = {}
    for key, entries in commands.items():
        if key not in ROLE_KEYS:
            close = difflib.get_close_matches(key, ROLE_KEYS, n=1)
            hint = f" — chodziło o \"{close[0]}\"?" if close else ""
            checks.append(Check(section, WARN, "Plik zgód", f"nieznana rola \"{key}\": wpisy są ignorowane{hint}",
                                f"dozwolone klucze: {', '.join(ROLE_KEYS)}"))
            continue
        if not isinstance(entries, list):
            checks.append(Check(section, ERROR, "Plik zgód", f"\"{key}\" musi być listą poleceń",
                                f'np. "{key}": ["make lint"]'))
            continue
        for entry in entries:
            problem = fx.allow_entry_problem(str(entry))
            if problem:
                checks.append(Check(section, WARN, "Plik zgód", f"pominięto wpis \"{entry}\" ({key}): {problem}",
                                    "podaj konkretne polecenie, np. \"dotnet build\" albo \"python scripts/build.py\""))
            else:
                active.setdefault(key, []).append(str(entry))
    summary = "; ".join(f"{key}: {', '.join(values)}" for key, values in active.items()) or "brak aktywnych zgód"
    if pii_guard.CONFIG_KEY in data:
        summary += f"; {pii_guard.CONFIG_KEY}: {data[pii_guard.CONFIG_KEY]}"
    checks.insert(0, Check(section, OK, "Plik zgód", f"{path} — {summary}"))
    checks.extend(allow_file_permissions(path))
    return checks


def allow_file_permissions(path: Path) -> list[Check]:
    """Na Linux/macOS plik zgód może zmieniać tylko jego właściciel."""
    if os.name == "nt":
        return []
    stat = path.stat()
    checks = []
    if stat.st_mode & 0o022:
        checks.append(Check("Bezpieczeństwo", ERROR, "Uprawnienia pliku zgód",
                            f"{path}: inni użytkownicy mogą go zmienić (tryb {oct(stat.st_mode & 0o777)})",
                            f'chmod 600 "{path}"'))
    if hasattr(os, "getuid") and stat.st_uid != os.getuid():
        checks.append(Check("Bezpieczeństwo", WARN, "Uprawnienia pliku zgód",
                            f"{path}: właścicielem jest inny użytkownik (uid {stat.st_uid})",
                            "plik zgód powinien należeć do Ciebie"))
    return checks


def init_allow_file(path: Path) -> int:
    """Tworzy pusty plik zgód. Nie nadpisuje istniejącego pliku."""
    if path.exists():
        print(f"Plik zgód już istnieje: {path}. Nic nie zmieniono.")
        print(f"Sprawdź go poleceniem: {doctor_command()}")
        return 0
    content = {"$schema": SCHEMA_URL, "commands": {key: [] for key in ROLE_KEYS}, pii_guard.CONFIG_KEY: "strict"}
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
    except OSError as error:
        print(f"BŁĄD: nie utworzono pliku zgód {path}: {error}")
        return 1
    print(f"Utworzono pusty plik zgód: {path}")
    print("Dopisz początki poleceń, które agenci mają wykonywać sami, np.:")
    print('  "orchestrator": ["dotnet build"], "*": ["make lint"]')
    print('Tryb ochrony danych osobowych ustawisz kluczem "pii": "strict", "off" albo "disabled" (wyłączona).')
    print("Agenci nie mogą zmieniać tego pliku. Sprawdzenie: " + doctor_command())
    return 0


# --- Instalacja ------------------------------------------------------------------------

def install_kind(runtime: Path = RUNTIME_DIR) -> str:
    parts = [part.lower() for part in runtime.parts]
    if (runtime.parent / ".claude-plugin" / "plugin.json").exists() and "plugins" in parts:
        return "wtyczka Claude Code"
    if (runtime.parent / ".git").exists():
        return "repozytorium FlowKit (tryb deweloperski)"
    if parts[-3:] == [".github", "flowkit", "runtime"]:
        return "VS Code (instalator, katalog projektu)"
    if parts[-3:] == [".claude", "flowkit", "runtime"]:
        return "Claude Code (instalator)"
    return "instalacja ręczna"


def plugin_version(runtime: Path = RUNTIME_DIR) -> str | None:
    manifest = runtime.parent / ".claude-plugin" / "plugin.json"
    try:
        return json.loads(manifest.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def hook_python() -> tuple[str | None, str | None]:
    """Interpreter `python`, którego używają hooki Claude Code, i jego wersja."""
    path = shutil.which("python")
    if path is None:
        return None, None
    try:
        result = subprocess.run([path, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
                                capture_output=True, text=True, timeout=10, check=False)
        return path, result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return path, None


def agent_dirs() -> list[Path]:
    return [Path.home() / ".claude" / "agents", Path.cwd() / ".claude" / "agents", Path.cwd() / ".github" / "agents"]


def check_installation() -> list[Check]:
    section = "Instalacja"
    checks = [Check(section, OK, "Runtime", f"FlowKit {fx.VERSION}, {RUNTIME_DIR} ({install_kind()})")]
    manifest = plugin_version()
    if manifest and manifest != fx.VERSION:
        checks.append(Check(section, ERROR, "Wersja", f"wtyczka {manifest}, runtime {fx.VERSION}",
                            "zaktualizuj wtyczkę: claude plugin update flowkit@flowkit"))
    missing = [name for name in RUNTIME_FILES if not (RUNTIME_DIR / name).exists()]
    if missing:
        checks.append(Check(section, ERROR, "Pliki runtime", f"brak: {', '.join(missing)}",
                            "zainstaluj ponownie agentów i runtime (instalator z opcją agent all)"))
    if sys.version_info < MIN_PYTHON:
        checks.append(Check(section, ERROR, "Python", f"{sys.version.split()[0]}, wymagany 3.10+",
                            "zainstaluj Python 3.10 lub nowszy"))
    path, version = hook_python()
    if path is None:
        checks.append(Check(section, ERROR, "Python dla hooków", "polecenie `python` nie jest dostępne w PATH; "
                            "hooki Claude Code nie zadziałają", "dodaj Pythona do PATH (w Windows zaznacz "
                            "„Add python.exe to PATH” w instalatorze)"))
    elif "windowsapps" in path.lower() and version is None:
        checks.append(Check(section, ERROR, "Python dla hooków", f"{path} to skrót Microsoft Store, nie Python",
                            "zainstaluj Pythona z python.org i wyłącz alias w Ustawienia → Aplikacje → "
                            "Aliasy wykonywania aplikacji"))
    elif version is None or tuple(int(x) for x in version.split(".")) < MIN_PYTHON:
        checks.append(Check(section, ERROR, "Python dla hooków", f"{path}: wersja {version or 'nieznana'}, "
                            "wymagana 3.10+", "ustaw w PATH Pythona 3.10 lub nowszego"))
    else:
        checks.append(Check(section, OK, "Python dla hooków", f"{path} ({version})"))

    return checks + check_agents() + check_manual_runtime()


def reinstall_hint(directory: Path) -> str:
    """Polecenie ponownej instalacji agentów i runtime dla katalogu, w którym leżą agenci."""
    vscode = directory.parent.name == ".github"
    platform = "vscode" if vscode else "claude"
    if os.name == "nt":
        command = rf"<repozytorium FlowKit>\scripts\install.ps1 -AgentName all -Platform {platform} -Force"
        # Pełna ścieżka: polecenie działa z dowolnego katalogu, a runtime trafia obok agentów (.github/flowkit).
        return command + (f' -AgentTargetPath "{directory}"' if vscode else "")
    command = f"<repozytorium FlowKit>/scripts/install.sh agent all --platform {platform} --force"
    return command + (f" (uruchom w katalogu projektu {directory.parent.parent})" if vscode else "")


def agent_tools(text: str) -> list[str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    if not match:
        return []
    tools = re.search(r"^tools:\s*\n((?:\s*-\s*.+\n?)+)", match.group(1), re.MULTILINE)
    return re.findall(r"-\s*([^\s#]+)", tools.group(1)) if tools else []


def plugin_installed() -> bool:
    registry = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    try:
        return "flowkit@" in registry.read_text(encoding="utf-8")
    except OSError:
        return False


def check_agents() -> list[Check]:
    """Wersja zainstalowanych agentów, narzędzie okna pytań orkiestratora i podwójna instalacja."""
    section = "Instalacja"
    checks: list[Check] = []
    found = 0
    for directory in agent_dirs():
        if not directory.is_dir():
            continue
        stale = []
        for agent in sorted(directory.glob("flowkit-*.md")):
            found += 1
            text = agent.read_text(encoding="utf-8", errors="replace")
            marker = AGENT_MARKER.search(text)
            version = marker.group(1) if marker else "starsza niż 1.8.0"
            if version != fx.VERSION:
                stale.append(f"{agent.name} ({version})")
            if agent.name.startswith("flowkit-orchestrator"):
                tool = "vscode/askQuestions" if agent.name.endswith(".agent.md") else "AskUserQuestion"
                if tool not in agent_tools(text):
                    checks.append(Check(section, ERROR, "Okno pytań", f"{agent}: orkiestrator nie ma narzędzia {tool}, "
                                        "więc pyta zwykłym tekstem (`Ask: text`)", reinstall_hint(directory)))
        if stale:
            checks.append(Check(section, WARN, "Agenci", f"{directory}: inna wersja niż runtime {fx.VERSION}: "
                                + ", ".join(stale[:4]) + (" …" if len(stale) > 4 else ""), reinstall_hint(directory)))
        for legacy in sorted(directory.glob("agent-3x3*.md")):
            checks.append(Check(section, WARN, "Starzy agenci", f"{legacy} (wersja 1.7)", "usuń ten plik"))
    home_agents = Path.home() / ".claude" / "agents"
    if plugin_installed() and any(home_agents.glob("flowkit-*.md")):
        checks.append(Check(section, WARN, "Podwójna instalacja", "jest wtyczka FlowKit i agenci z instalatora w "
                            f"{home_agents}; `claude --agent flowkit-orchestrator` uruchamia agenta z instalatora, a "
                            "`flowkit:flowkit-orchestrator` — z wtyczki", "zostaw jedną instalację: usuń pliki "
                            f"flowkit-*.md z {home_agents} albo odinstaluj wtyczkę"))
    if not found:
        checks.append(Check(section, INFO, "Agenci", "brak plików agentów w ~/.claude/agents, .claude/agents i "
                            ".github/agents (przy instalacji jako wtyczka to prawidłowe)"))
    elif not any(c.name in ("Agenci", "Okno pytań") for c in checks):
        checks.append(Check(section, OK, "Agenci", f"{found} plików agentów w wersji {fx.VERSION}"))
    return checks


def check_manual_runtime() -> list[Check]:
    """Agenci z instalatora używają runtime z ~/.claude/flowkit/runtime — może być starszy niż ten."""
    manual = Path.home() / ".claude" / "flowkit" / "runtime"
    if manual.resolve() == RUNTIME_DIR or not (manual / "flowkit_exec.py").exists():
        return []
    match = re.search(r'^VERSION = "([^"]+)"', (manual / "flowkit_exec.py").read_text(encoding="utf-8", errors="replace"),
                      re.MULTILINE)
    version = match.group(1) if match else "starsza niż 1.8.0"
    if version == fx.VERSION:
        return [Check("Instalacja", OK, "Runtime instalatora", f"{manual} ({version})")]
    return [Check("Instalacja", WARN, "Runtime instalatora", f"{manual}: wersja {version}, a ten runtime {fx.VERSION}; "
                  "agenci z instalatora używają starszych zasad (np. listy poleceń ról)", reinstall_hint(manual.parent.parent / "agents"))]


# --- Bezpieczeństwo i konfiguracja ----------------------------------------------------

def check_security() -> list[Check]:
    section = "Bezpieczeństwo"
    checks = inspect_allow_file(fx.allow_file())
    audit = fx.audit_file()
    if audit is None:
        checks.append(Check(section, INFO, "Dziennik audytu", f"wyłączony ({fx.AUDIT_FILE_ENV}=off)"))
    else:
        directory = audit.parent
        existing = next((p for p in (directory, *directory.parents) if p.exists()), None)
        if audit.exists() and not os.access(audit, os.W_OK):
            checks.append(Check(section, ERROR, "Dziennik audytu", f"{audit}: brak prawa zapisu",
                                "przywróć prawo zapisu albo ustaw inną ścieżkę w " + fx.AUDIT_FILE_ENV))
        elif existing is None or not os.access(existing, os.W_OK):
            checks.append(Check(section, ERROR, "Dziennik audytu", f"{directory}: nie można utworzyć katalogu",
                                "ustaw zapisywalną ścieżkę w " + fx.AUDIT_FILE_ENV))
        else:
            state = "istnieje" if audit.exists() else "powstanie przy pierwszym poleceniu agenta"
            checks.append(Check(section, OK, "Dziennik audytu", f"{audit} ({state})"))
    mode = "włączony: bez zmian plików, DOCX, commit i push" if fx.readonly() else "wyłączony"
    checks.append(Check(section, INFO, fx.READONLY_ENV, mode))
    return checks + check_pii() + check_agent_context()


# Nazwy wzorców z flowkit_exec.SECRET_PATTERNS, w tej samej kolejności (pilnuje tego test).
SECRET_LABELS = ("klucz prywatny", "nagłówek Authorization", "token Bearer", "hasło lub klucz w przypisaniu",
                 "klucz AWS", "token GitHub/OpenAI/Slack", "adres z hasłem")
# Wartość zastępcza zamiast sekretu: zakryta, pseudonim, zmienna, szablon albo wielokropek.
SECRET_PLACEHOLDER = re.compile(r"\[UKRYTO\]|PII_[A-Z]+_\d+|<[^<>\s]*>|\$\{?[A-Za-z_]|\*{3,}|x{6,}|\.\.\.|…",
                                re.IGNORECASE)
CONTEXT_SCAN_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".py", ".ps1", ".sh", ".sql", ".js", ".mjs",
                         ".cjs", ".log", ".csv"}
CONTEXT_SCAN_MAX_FILES = 2000
CONTEXT_SCAN_MAX_BYTES = 2_000_000
CONTEXT_SCAN_MAX_REPORTED = 10


def secret_lines(text: str) -> list[tuple[int, str]]:
    """Numery linii z sekretem i nazwa wzorca. Wartości nie są zwracane."""
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), 1):
        for (pattern, _), label in zip(fx.SECRET_PATTERNS, SECRET_LABELS):
            if any(not SECRET_PLACEHOLDER.search(match.group(0)) for match in pattern.finditer(line)):
                found.append((number, label))
                break
    return found


def agent_context_ignored(base: Path) -> bool | None:
    """Czy git pomija `agent-context/`. None: to nie repozytorium albo git jest niedostępny."""
    if not (base / ".git").exists() or not shutil.which("git"):
        return None
    try:
        result = subprocess.run(["git", "check-ignore", "-q", "agent-context/"], cwd=base, capture_output=True,
                                timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return {0: True, 1: False}.get(result.returncode)


def check_agent_context(cwd: Path | None = None) -> list[Check]:
    """Pliki agentów w `agent-context/`: wykluczenie z gita i sekrety (podaje plik, linię i typ, nigdy wartość)."""
    section = "Bezpieczeństwo"
    base = (cwd or Path.cwd()).resolve()
    directory = base / "agent-context"
    if not directory.is_dir():
        return [Check(section, INFO, "Pliki agentów", f"{directory}: brak (powstanie przy pierwszym zadaniu)")]
    checks: list[Check] = []
    ignored = agent_context_ignored(base)
    if ignored is False:
        checks.append(Check(section, WARN, "Pliki agentów", "agent-context/ nie jest wykluczony z gita: pliki zadań "
                            "i pamięci projektu mogą trafić do commita",
                            "dopisz linię „agent-context/” do .gitignore projektu albo, tylko u siebie, "
                            "do .git/info/exclude"))
    files = sorted(path for path in directory.rglob("*") if path.is_file() and not path.is_symlink()
                   and path.suffix.lower() in CONTEXT_SCAN_SUFFIXES and ".sessions" not in path.parts)
    skipped = max(0, len(files) - CONTEXT_SCAN_MAX_FILES)
    findings: list[str] = []
    for path in files[:CONTEXT_SCAN_MAX_FILES]:
        try:
            if path.stat().st_size > CONTEXT_SCAN_MAX_BYTES:
                skipped += 1
                continue
            lines = secret_lines(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            skipped += 1
            continue
        if lines:
            numbers = ", ".join(str(number) for number, _ in lines[:5]) + (" …" if len(lines) > 5 else "")
            labels = ", ".join(dict.fromkeys(label for _, label in lines))
            findings.append(f"{path.relative_to(base).as_posix()}: linie {numbers} ({labels})")
    note = f"; pominięto {skipped} plików (za duże lub nieczytelne)" if skipped else ""
    if findings:
        shown = findings[:CONTEXT_SCAN_MAX_REPORTED]
        more = f"; i {len(findings) - len(shown)} kolejnych plików" if len(findings) > len(shown) else ""
        checks.append(Check(section, WARN, "Sekrety w agent-context", "; ".join(shown) + more + note,
                            "usuń wartość albo zastąp ją [UKRYTO]; sekret, który mógł wyjść poza komputer, wymień"))
    else:
        checks.append(Check(section, OK, "Sekrety w agent-context",
                            f"sprawdzono {len(files) - skipped} plików, bez sekretów" + note))
    return checks


def check_pii(cwd: Path | None = None) -> list[Check]:
    """Ochrona danych osobowych: tryb, strefa danych wrażliwych i sejf pseudonimów (bez odczytu ich treści)."""
    section = "Bezpieczeństwo"
    base = (cwd or Path.cwd()).resolve()
    source = f" (źródło: {pii_guard.mode_source()})"
    if pii_guard.disabled():
        return [Check(section, INFO, pii_guard.MODE_ENV,
                      "disabled: ochrona danych osobowych wyłączona (bez strefy, anonimizacji i pii-*)" + source,
                      f"aby ją włączyć: {pii_guard.enable_hint()}")]
    if pii_guard.strict():
        checks = [Check(section, OK, pii_guard.MODE_ENV,
                        "strict: agenci nie czytają strefy danych wrażliwych" + source)]
    else:
        checks = [Check(section, WARN, pii_guard.MODE_ENV, "off: agenci czytają strefę danych wrażliwych" + source,
                        f"po zakończeniu pracy: {pii_guard.enable_hint()}")]
    for zone in pii_guard.zones(base):
        if not zone.exists():
            checks.append(Check(section, INFO, "Strefa PII", f"{zone}: brak (powstanie przy pii-anonymize)"))
            continue
        problems = []
        if not (zone / ".ignore").exists():
            problems.append("brak pliku .ignore (Grep może ją przeszukać)")
        exclude = base / ".git" / "info" / "exclude"
        if (base / ".git").is_dir() and pii_guard._inside(zone, base):
            entry = "/" + zone.relative_to(base).as_posix() + "/"
            ignored = exclude.exists() and entry in exclude.read_text(encoding="utf-8", errors="replace").splitlines()
            gitignore = base / ".gitignore"
            name = zone.relative_to(base).as_posix()
            ignored = ignored or (gitignore.exists() and any(line.strip().strip("/") == name for line in
                                                              gitignore.read_text(encoding="utf-8").splitlines()))
            if not ignored:
                problems.append("strefa nie jest wykluczona z gita")
        checks.append(Check(section, WARN if problems else OK, "Strefa PII",
                            f"{zone}" + (f": {'; '.join(problems)}" if problems else ""),
                            "uruchom pii-anonymize (dopisze .ignore i wykluczenie w .git/info/exclude)" if problems else ""))
    vault = pii_guard.vault_file(base)
    if vault.exists():
        loose = os.name != "nt" and vault.stat().st_mode & 0o077
        checks.append(Check(section, WARN if loose else OK, "Sejf pseudonimów",
                            f"{vault}" + (": dostęp mają inni użytkownicy" if loose else ""),
                            f"chmod 600 {vault}" if loose else ""))
    else:
        checks.append(Check(section, INFO, "Sejf pseudonimów", f"{vault}: pusty"))
    return checks


def check_configuration() -> list[Check]:
    section = "Konfiguracja"
    project = Path.cwd() / "flowkit-project.md"
    checks = [Check(section, OK if project.is_file() else INFO, "flowkit-project.md",
                    str(project) if project.is_file() else "brak (opcjonalny; wzór: docs/flowkit-project.template.md)")]
    extra = [item.strip() for item in os.environ.get(fx.EXTRA_PATHS_ENV, "").split(os.pathsep) if item.strip()]
    if not extra:
        checks.append(Check(section, INFO, fx.EXTRA_PATHS_ENV, "nie ustawiono (agenci czytają tylko katalog projektu)"))
    for item in extra:
        path = Path(item).expanduser()
        if path.is_dir():
            checks.append(Check(section, OK, fx.EXTRA_PATHS_ENV, str(path)))
        else:
            checks.append(Check(section, WARN, fx.EXTRA_PATHS_ENV, f"{path}: katalog nie istnieje",
                                f"popraw ścieżkę (separator: '{os.pathsep}')"))
    env = fx.project_python_env()
    if env is not None:
        checks.append(Check(section, OK, "Python projektu", f"{env.python} (źródło: {env.source})"))
    elif os.environ.get(fx.PYTHON_ENV, "").strip():
        checks.append(Check(section, WARN, fx.PYTHON_ENV, f"{os.environ[fx.PYTHON_ENV]}: nie znaleziono interpretera",
                            "wskaż plik python(.exe) albo katalog środowiska wirtualnego"))
    else:
        checks.append(Check(section, INFO, "Python projektu",
                            f"brak środowiska wirtualnego (.venv, venv, env): polecenia użyją {sys.executable}",
                            f"flowkit_exec.py --role orchestrator -- env-setup --project (plan; instalacja po zgodzie) albo ustaw {fx.PYTHON_ENV}"))
    return checks


# --- Biblioteki --------------------------------------------------------------------------
# Doctor porównuje wymagania z zainstalowanymi pakietami bez uruchamiania pip i bez sieci: czyta metadane pakietów
# (dist-info) środowiska projektu i Pythona FlowKit. Wersje porównuje uproszczonym PEP 440; czego nie umie ocenić
# (znaczniki z `extra`, nietypowe wersje), tego nie zgłasza jako problemu.
REQUIREMENT = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(.*)$")
VERSION_OP = re.compile(r"(===|==|!=|~=|>=|<=|>|<)\s*([^\s,;]+)")
MARKER_CLAUSE = re.compile(r"^\s*(\w+|'[^']*'|\"[^\"]*\")\s*(===|==|!=|~=|>=|<=|>|<|not in|in)\s*(\w+|'[^']*'|\"[^\"]*\")\s*$")
NODE_DEP_KEYS = ("dependencies", "devDependencies")
MAX_LISTED = 8
FLOWKIT_LIBRARIES = {"python-docx": "zapis DOCX", "pyyaml": "diagramy skilla PT/PRD", "pypdf": "odczyt PDF",
                     "pillow": "kolory i kontrola makiet na zrzucie"}
OPTIONAL_ENGINES = (("playwright", "SVG do PNG"), ("cairosvg", "SVG do PNG"), ("pypandoc", "Pandoc z Pythona"))


@dataclass
class Requirement:
    name: str
    spec: str
    source: str
    marker: str = ""


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirement(text: str, source: str) -> Requirement | None:
    """Jedna linia wymagań (requirements.txt albo PEP 508). Opcje pip, ścieżki i adresy pomija."""
    line = re.sub(r"(^|\s)#.*$", "", text).strip()
    if not line or line.startswith(("-", ".", "/", "\\")) or re.match(r"^\w+\+?\w*://", line):
        return None
    requirement, _, marker = line.partition(";")
    match = REQUIREMENT.match(requirement.strip())
    if not match:
        return None
    spec = match.group(2).strip()
    if spec.startswith("@"):  # pakiet z adresu: sprawdzamy tylko obecność
        spec = ""
    return Requirement(match.group(1), spec.strip("()").strip(), source, marker.strip())


def read_requirements_file(path: Path, base: Path, seen: set[Path]) -> list[Requirement]:
    """Plik requirements z dołączonymi plikami `-r`/`-c` (tylko w katalogu projektu)."""
    path = path.resolve()
    if path in seen or not path.is_file() or not pii_guard._inside(path, base.resolve()):
        return []
    seen.add(path)
    result: list[Requirement] = []
    source = path.relative_to(base).as_posix()
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        include = re.match(r"^\s*(?:-r|--requirement)\s*=?\s*(\S+)", raw)
        if include:
            result += read_requirements_file(path.parent / include.group(1), base, seen)
            continue
        requirement = parse_requirement(raw, source)
        if requirement:
            result.append(requirement)
    return result


def project_requirements(base: Path) -> tuple[list[Requirement], str]:
    """To samo, co instaluje `env-setup --project`: pliki requirements*.txt, a bez nich pyproject.toml."""
    files = [name for name in fx.PROJECT_REQUIREMENTS if (base / name).is_file()]
    if files:
        seen: set[Path] = set()
        return [r for name in files for r in read_requirements_file(base / name, base, seen)], ", ".join(files)
    pyproject = base / "pyproject.toml"
    if not pyproject.is_file():
        return [], ""
    try:
        import tomllib
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (ImportError, ValueError, OSError):
        return [], ""
    project = data.get("project") or {}
    lines = [(line, "pyproject.toml") for line in project.get("dependencies") or []]
    for extra in fx.PROJECT_EXTRAS:
        lines += [(line, f"pyproject.toml [{extra}]") for line in (project.get("optional-dependencies") or {}).get(extra, [])]
    poetry = ((data.get("tool") or {}).get("poetry") or {}).get("dependencies") or {}
    lines += [(name, "pyproject.toml [tool.poetry]") for name in poetry if name.lower() != "python"]
    requirements = [parse_requirement(line, source) for line, source in lines if isinstance(line, str)]
    return [r for r in requirements if r], "pyproject.toml" if lines else ""


def release(version: str) -> tuple[list[int], int] | None:
    """Numer wersji do porównań: część liczbowa i znacznik wydania wstępnego (a, b, rc, dev = przed wydaniem)."""
    match = re.match(r"^\s*v?(\d+(?:\.\d+)*)(.*)$", version)
    if not match:
        return None
    rest = match.group(2).lower().lstrip("-_.")
    pre = -1 if re.match(r"^(a|b|c|rc|alpha|beta|pre|preview|dev)\d*", rest) else 0
    return [int(part) for part in match.group(1).split(".")], pre


def compare(left: str, right: str) -> int | None:
    a, b = release(left), release(right)
    if a is None or b is None:
        return None
    width = max(len(a[0]), len(b[0]))
    key_a = (a[0] + [0] * (width - len(a[0])), a[1])
    key_b = (b[0] + [0] * (width - len(b[0])), b[1])
    return (key_a > key_b) - (key_a < key_b)


def satisfies(installed: str, spec: str) -> bool | None:
    """Czy wersja spełnia wymaganie (np. ">=1.2,<2"); None, gdy nie da się tego ocenić."""
    for op, target in VERSION_OP.findall(spec):
        if op == "===":
            ok = installed == target
        elif op in ("==", "!=") and target.endswith(".*"):
            prefix = target[:-2]
            ok = (compare(installed, prefix) == 0 or installed.startswith(prefix + ".")) == (op == "==")
        elif op == "~=":
            parts = release(target)
            if parts is None or len(parts[0]) < 2:
                return None
            upper = ".".join(map(str, parts[0][:-2] + [parts[0][-2] + 1]))
            low, high = compare(installed, target), compare(installed, upper)
            if low is None or high is None:
                return None
            ok = low >= 0 and high < 0
        else:
            result = compare(installed, target)
            if result is None:
                return None
            ok = {"==": result == 0, "!=": result != 0, ">=": result >= 0, "<=": result <= 0,
                  ">": result > 0, "<": result < 0}[op]
        if not ok:
            return False
    return True


def marker_applies(marker: str, python_version: str) -> bool | None:
    """Prosty znacznik środowiska (python_version, sys_platform, platform_system, os_name) z and/or."""
    if not marker:
        return True
    values = {"python_version": python_version, "python_full_version": python_version, "sys_platform": sys.platform,
              "platform_system": platform.system(), "os_name": os.name, "platform_machine": platform.machine(),
              "implementation_name": sys.implementation.name}

    def value(token: str) -> str | None:
        return token[1:-1] if token[:1] in "'\"" else values.get(token)

    def clause(text: str) -> bool | None:
        match = MARKER_CLAUSE.match(text.strip("() "))
        if not match:
            return None
        left, op, right = value(match.group(1)), match.group(2), value(match.group(3))
        if left is None or right is None:
            return None
        if op in ("in", "not in"):
            return (left in right) == (op == "in")
        if "version" in match.group(1) or "version" in match.group(3):
            return satisfies(left, op + right)
        return {"==": left == right, "!=": left != right}.get(op)

    results = []
    for alternative in re.split(r"\s+or\s+", marker):
        parts = [clause(part) for part in re.split(r"\s+and\s+", alternative)]
        if None in parts:
            return None
        results.append(all(parts))
    return any(results)


def site_packages(root: Path) -> list[Path]:
    return [path for path in [root / "Lib" / "site-packages", *sorted(root.glob("lib/python*/site-packages"))]
            if path.is_dir()]


def installed_packages(env: fx.PythonEnv | None) -> dict[str, str] | None:
    """Pakiety środowiska projektu z metadanych dist-info; bez środowiska — pakiety Pythona FlowKit."""
    import importlib.metadata as metadata

    if env is None:
        distributions = metadata.distributions()
    else:
        paths = site_packages(env.root)
        if not paths:
            return None
        distributions = metadata.distributions(path=[str(path) for path in paths])
    packages: dict[str, str] = {}
    for distribution in distributions:
        name = distribution.metadata["Name"] if distribution.metadata else None
        if name:
            packages.setdefault(normalize(name), distribution.version)
    return packages


def env_python_version(env: fx.PythonEnv | None) -> str:
    if env is not None:
        config = env.root / "pyvenv.cfg"
        if config.is_file():
            match = re.search(r"^\s*version(?:_info)?\s*=\s*(\d+\.\d+)", config.read_text(encoding="utf-8",
                                                                                         errors="replace"), re.M)
            if match:
                return match.group(1)
    return "%d.%d" % sys.version_info[:2]


def listed(items: list[str]) -> str:
    return ", ".join(items[:MAX_LISTED]) + (f" i {len(items) - MAX_LISTED} innych" if len(items) > MAX_LISTED else "")


def check_project_python(base: Path) -> list[Check]:
    section = "Środowisko projektu"
    requirements, source = project_requirements(base)
    if not requirements:
        return []
    env = fx.project_python_env(base)
    where = str(env.root) if env else f"Python FlowKit {sys.executable} (brak środowiska wirtualnego projektu)"
    fix = f"{ENV_SETUP_HINT} --project (plan; instalacja po zgodzie użytkownika)"
    installed = installed_packages(env)
    if installed is None:
        return [Check(section, WARN, "Biblioteki Pythona", f"{where}: nie znaleziono katalogu site-packages", fix)]
    python_version = env_python_version(env)
    missing: list[str] = []
    wrong: list[str] = []
    skipped = 0
    checked: set[str] = set()
    for requirement in requirements:
        applies = marker_applies(requirement.marker, python_version)
        if applies is None:
            skipped += 1
        if not applies:
            continue
        key = normalize(requirement.name)
        checked.add(key)
        version = installed.get(key)
        if version is None:
            if requirement.name not in missing:
                missing.append(requirement.name)
        elif requirement.spec and satisfies(version, requirement.spec) is False:
            wrong.append(f"{requirement.name} {version} (wymagane {requirement.spec}, {requirement.source})")
    checks = []
    if missing:
        checks.append(Check(section, WARN, "Biblioteki Pythona", f"{where}: brak {len(missing)} z {len(checked)} "
                            f"wymaganych ({source}): {listed(missing)}", fix))
    if wrong:
        checks.append(Check(section, WARN, "Wersje bibliotek Pythona", f"{where}: {len(wrong)} niezgodnych z "
                            f"wymaganiami: {listed(wrong)}", fix))
    if not missing and not wrong:
        checks.append(Check(section, OK, "Biblioteki Pythona", f"{where}: wszystkie {len(checked)} wymaganych "
                            f"({source}) są zainstalowane w zgodnych wersjach"))
    if skipped:
        checks.append(Check(section, INFO, "Biblioteki Pythona z warunkiem", f"pominięto {skipped} z warunkiem, którego doctor "
                            "nie ocenia (np. extra)"))
    return checks


def node_satisfies(installed: str, spec: str) -> bool | None:
    """Wersja dokładna, ^ i ~; inne zakresy npm (||, x, tagi, adresy) nie są oceniane."""
    match = re.match(r"^\s*([\^~=]?)v?(\d+)\.(\d+)\.(\d+)\s*$", spec)
    found = re.match(r"^(\d+)\.(\d+)\.(\d+)", installed)
    if not match or not found:
        return None
    want = tuple(int(x) for x in match.group(2, 3, 4))
    have = tuple(int(x) for x in found.groups())
    if match.group(1) in ("", "="):
        return have == want
    if have < want:
        return False
    if match.group(1) == "~":
        return have[:2] == want[:2]
    significant = 0 if want[0] else 1 if want[1] else 2  # ^0.2.3 trzyma 0.2.x, ^0.0.3 trzyma 0.0.3
    return have[:significant + 1] == want[:significant + 1]


def check_project_node(base: Path) -> list[Check]:
    section = "Środowisko projektu"
    manifest = base / "package.json"
    if not manifest.is_file():
        return []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        return [Check(section, WARN, "Biblioteki Node.js", f"{manifest}: nie można odczytać ({error})")]
    deps = {name: str(spec) for key in NODE_DEP_KEYS for name, spec in (data.get(key) or {}).items()}
    if not deps:
        return []
    lock = (base / "package-lock.json").is_file()
    fix = "npm ci (z package-lock.json; uruchamia użytkownik)" if lock else "npm install (uruchamia użytkownik)"
    modules = base / "node_modules"
    if not modules.is_dir():
        return [Check(section, WARN, "Biblioteki Node.js", f"{len(deps)} zależności w package.json, brak katalogu "
                      "node_modules", fix)]
    missing, wrong = [], []
    for name, spec in deps.items():
        package = modules / name / "package.json"
        if not package.is_file():
            missing.append(name)
            continue
        try:
            version = str(json.loads(package.read_text(encoding="utf-8-sig")).get("version", ""))
        except (OSError, ValueError):
            continue
        if node_satisfies(version, spec) is False:
            wrong.append(f"{name} {version} (wymagane {spec})")
    checks = []
    if missing:
        checks.append(Check(section, WARN, "Biblioteki Node.js", f"brak {len(missing)} z {len(deps)} w node_modules: "
                            f"{listed(missing)}", fix))
    if wrong:
        checks.append(Check(section, WARN, "Wersje bibliotek Node.js", f"{len(wrong)} niezgodnych z package.json: "
                            f"{listed(wrong)}", fix))
    if not missing and not wrong:
        checks.append(Check(section, OK, "Biblioteki Node.js", f"wszystkie {len(deps)} zależności z package.json są "
                            "w node_modules"))
    return checks


def check_project_environment(base: Path | None = None) -> list[Check]:
    base = (base or Path.cwd()).resolve()
    checks = check_project_python(base) + check_project_node(base)
    return checks or [Check("Środowisko projektu", INFO, "Biblioteki projektu", f"{base}: brak requirements*.txt, "
                            "pyproject.toml i package.json (nie ma czego sprawdzać)")]


def flowkit_library(name: str) -> str | None:
    import importlib.metadata as metadata

    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def check_tools() -> list[Check]:
    """Biblioteki FlowKit z runtime/requirements/docs.txt w Pythonie, którym działa FlowKit."""
    section = "Narzędzia"
    fix = f"{ENV_SETUP_HINT} --flowkit docs"
    pandoc = shutil.which("pandoc") is not None
    wanted = [r.name for r in read_requirements_file(fx.REQUIREMENTS_DIR / "docs.txt", fx.REQUIREMENTS_DIR, set())]
    checks: list[Check] = []
    for name in wanted:
        version = flowkit_library(name)
        purpose = FLOWKIT_LIBRARIES.get(normalize(name), "biblioteka FlowKit")
        if version:
            checks.append(Check(section, OK, name, f"{version} — {purpose}"))
        elif normalize(name) == "python-docx" and pandoc:
            checks.append(Check(section, INFO, name, f"brak — {purpose} działa przez Pandoc"))
        else:
            checks.append(Check(section, WARN, name, f"brak — {purpose}", fix))
    checks.insert(0, Check(section, OK if all(c.status != WARN for c in checks) else WARN, "Biblioteki FlowKit",
                           f"Python FlowKit {sys.executable}: " + ("komplet z runtime/requirements/docs.txt"
                           if all(c.status != WARN for c in checks) else "brakuje części bibliotek (szczegóły niżej)"),
                           "" if all(c.status != WARN for c in checks) else fix))
    if not pii_guard.disabled():
        available, detail = pii_guard.presidio_available()
        checks.append(Check(section, OK if available else INFO, "Presidio (PII)",
                            f"model spaCy {detail}" if available else f"{detail}; anonimizacja działa na regułach (bez NER)",
                            "" if available else f"{ENV_SETUP_HINT} --flowkit pii"))
    engines = [f"{name} ({purpose})" for name, purpose in OPTIONAL_ENGINES if flowkit_library(name)]
    checks.append(Check(section, INFO, "Silniki opcjonalne", ", ".join(engines) or "brak (SVG do PNG przez "
                        "rsvg-convert albo bez obrazów)"))
    optional = [tool for tool in ("pandoc", "mmdc", "rsvg-convert", "terraform", "helm", "kubectl", "docker")
                if shutil.which(tool)]
    checks.append(Check(section, INFO, "Narzędzia opcjonalne", ", ".join(optional) or "brak (sprawdzenia dostaną NOT_RUN)"))
    return checks


def collect() -> list[Check]:
    return check_installation() + check_security() + check_configuration() + check_project_environment() + check_tools()


# --- Wynik -----------------------------------------------------------------------------

def print_report(checks: list[Check], role: str | None) -> None:
    print(f"FlowKit doctor {fx.VERSION}" + (f" (rola: {role})" if role else ""))
    section = None
    for check in checks:
        if check.section != section:
            section = check.section
            print(f"\n== {section} ==")
        print(f"  {check.status:<6} {check.name}: {check.detail}")
        if check.fix:
            print(f"         → {check.fix}")
    errors = sum(c.status == ERROR for c in checks)
    warnings = sum(c.status == WARN for c in checks)
    print(f"\nPodsumowanie: błędy {errors}, uwagi {warnings}.")


def role_view(role: str) -> list[Check]:
    allowed, _ = fx.user_allowed(role)
    return [Check("Bezpieczeństwo", INFO, f"Zgody dla roli {role}", ", ".join(allowed) or "brak")]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", choices=("check", "init"), default="check")
    parser.add_argument("--role", choices=sorted(fx.ROLE_COMMANDS), help="pokaż zgody aktywne dla tej roli")
    parser.add_argument("--json", action="store_true", help="wynik w JSON")
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return 0 if error.code == 0 else 2
    if args.action == "init":
        return init_allow_file(fx.allow_file())
    checks = collect()
    if args.role:
        checks += role_view(args.role)
    checks.sort(key=lambda c: SECTIONS.index(c.section))
    if args.json:
        print(json.dumps({"version": fx.VERSION, "checks": [asdict(c) for c in checks]}, ensure_ascii=False, indent=2))
    else:
        print_report(checks, args.role)
    return 1 if any(c.status == ERROR for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
