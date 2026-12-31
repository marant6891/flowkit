"""Lokalne, kontrolowane uruchamianie poleceń agentów FlowKit.

Użycie: python flowkit_exec.py --role <rola> -- <polecenie> [argumenty]
Lista poleceń dozwolonych dla roli: python flowkit_exec.py --role <rola> -- help

Polecenie działa bez powłoki, wyłącznie z listy dozwolonej dla roli. Wynik jest skracany,
a sekrety ukrywane. Skrypt nie korzysta z sieci ani z zewnętrznych usług. Jedyny wyjątek to env-setup
z opcją --confirm: instaluje pakiety z PyPI według planu, na który użytkownik wyraził zgodę.
Kody wyjścia: kod polecenia, 2 = polecenie odrzucone, 3 = brak wymaganej biblioteki, 124 = przekroczony czas.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# Wersja runtime: musi być równa wersji w .claude-plugin/plugin.json (sprawdza validate_manifest.py).
VERSION = "1.11.4"
MAX_LINES = 200
HEAD_LINES = 40
MAX_LINE_CHARS = 400
DOCUMENT_PAGE_LINES = 400
MAX_DOCUMENT_BYTES = 50_000_000
MAX_UNZIPPED_BYTES = 200_000_000
DEFAULT_TIMEOUT = 120
TEST_TIMEOUT = 900
DOCUMENT_TIMEOUT = 600
RUNTIME_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(RUNTIME_DIR))
import pii_guard  # noqa: E402

GIT_READ = ("git status", "git diff", "git log", "git show", "git rev-parse", "git ls-files", "git blame",
            "git check-ignore", "git branch --list", "git branch --show-current")
SEARCH = ("rg", "grep", "find")
STATIC = ("tsc --noEmit", "eslint", "npm ls", "cargo check", "go vet", "pytest --collect-only",
          "python -m pytest --collect-only")
SECURITY_STATIC = ("semgrep scan", "osv-scanner", "gitleaks detect", "gitleaks dir")
TESTS = ("npm test", "jest", "pytest", "python -m pytest", "python -m unittest", "cargo test", "go test",
         "dotnet test", "mvn -q test", "mvn test", "mvn -q -Dtest", "gradle test", "gradlew test")
DIAGNOSTICS = (
    "kubectl get", "kubectl describe", "kubectl logs", "kubectl top", "kubectl version", "kubectl api-resources",
    "kubectl explain", "kubectl events", "kubectl apply --dry-run=client", "helm list", "helm status", "helm history",
    "helm lint", "docker ps", "docker logs", "docker images", "docker version", "docker stats --no-stream",
    "terraform validate", "terraform version", "terraform fmt -check", "hadolint", "yamllint", "actionlint",
    "shellcheck", "tflint", "kubeconform", "docker compose config -q", "docker compose config --quiet",
    "systemctl status", "journalctl", "df", "free", "uptime",
)
# Walidacja statyczna plików konfiguracyjnych: bez dostępu do klastra, chmury i rejestrów obrazów.
VALIDATION = (
    "terraform fmt -check", "terraform validate", "tflint", "hadolint", "docker compose config -q",
    "docker compose config --quiet", "helm lint", "helm template", "yamllint", "actionlint", "zizmor",
    "shellcheck", "kubeconform", "conftest test", "kyverno test", "osv-scanner", "gitleaks detect",
    "gitleaks dir", "check-json",
)
# Wersje zainstalowanych narzędzi (szybki audyt bezpieczeństwa): wyłącznie dokładnie te polecenia, bez argumentów.
TOOL_VERSIONS = (
    "python --version", "python3 --version", "py --version", "pip --version", "poetry --version", "uv --version",
    "node --version", "npm --version", "pnpm --version", "yarn --version", "dotnet --version", "dotnet --list-sdks",
    "dotnet --list-runtimes", "java -version", "java --version", "javac -version", "mvn -v", "mvn --version",
    "gradle --version", "go version", "docker --version", "docker version", "ruby --version", "bundle --version",
    "php --version", "composer --version", "terraform version", "terraform -version", "helm version",
    "kubectl version --client", "git --version",
)
# Audyt zależności tylko do odczytu: bez napraw (fix), bez zapisu raportu do pliku i bez instalowania pakietów.
# Narzędzia mogą wysłać nazwy i wersje pakietów do publicznych baz podatności (bez kodu źródłowego).
DEPENDENCY_AUDIT = (
    "npm audit", "npm outdated", "pnpm audit", "pnpm outdated", "yarn audit", "yarn npm audit", "pip-audit",
    "pip list", "dotnet list package", "dotnet package list", "osv-scanner", "trivy fs", "trivy config",
    "govulncheck", "composer audit", "cargo audit", "bundle-audit check", "bundler-audit check",
)
EXACT_VERSIONS = set(TOOL_VERSIONS) - set(DIAGNOSTICS)  # docker/terraform version zostają jak w diagnostyce
AUDIT_FORBIDDEN = {"fix", "-o", "--output", "--output-dir", "--save", "--package-lock-only"}
PIP_AUDIT_VALUE_FLAGS = {"-f", "--format", "-s", "--vulnerability-service", "--progress-spinner", "-i", "--index-url",
                         "--ignore-vuln", "--cache-dir", "--timeout"}
DELIVERY = ("git switch -c", "git add", "git commit -m", "git push -u origin", "gh pr create")
HELP = ("help", "doctor")
DOCUMENTS = ("read-document", "read-comments", "detect-docx-libs", "plain-check")
DOCUMENT_WRITE = ("md-to-docx", "answer-comments")
# Dane osobowe: anonimizacja i przywracanie działają lokalnie (runtime/pii_guard.py), model widzi tylko pseudonimy.
PII_READ = ("pii-scan", "pii-status")
PII_WRITE = ("pii-anonymize", "pii-restore")
PII = PII_READ + PII_WRITE
# Przygotowanie środowiska Pythona: bez --confirm tylko plan, z --confirm <id planu> instalacja (sieć, po zgodzie).
ENV_SETUP = ("env-setup",)
STATUS_FOOTER = "[kod wyjścia: {code}]"
BUILTINS = {
    "help": "help — lista poleceń dozwolonych dla roli",
    "doctor": "doctor — diagnoza FlowKit: instalacja i wersje, plik zgód (składnia, role, pominięte wpisy, uprawnienia), "
              "dziennik audytu, FLOWKIT_EXTRA_PATHS, narzędzia DOCX; każdy problem z podpowiedzią",
    "read-document": "read-document <plik> [--outline] [--lines OD-DO] — odczyt .docx/.dotx/.xlsx/.pdf/.md/.txt",
    "read-comments": "read-comments <plik.docx> [--all] [--from KOM-NN] — komentarze i śledzone zmiany recenzenta "
                     "z miejscem w dokumencie (runtime/procedures/review-comments.md)",
    "answer-comments": "answer-comments <recenzja.docx> <odpowiedzi.json> <wynik.docx> — odpowiedź w wątku każdego "
                       "komentarza i poprawki jako śledzone zmiany, w kopii dokumentu",
    "detect-docx-libs": "detect-docx-libs — biblioteki i narzędzia do pracy z DOCX i diagramami",
    "plain-check": "plain-check <plik> [...] [--lang auto|pl|en] [--strict] [--audience tech|user] [--glossary plik] — "
                   "prosty język i kalki według runtime/procedures/plain-language.md (.md/.txt/.docx/.pdf); --strict: tryb końcowy",
    "check-json": "check-json <plik.json> [...] — sprawdza poprawność składni JSON (PASS/FAIL dla każdego pliku)",
    "md-to-docx": "md-to-docx <wejście.md> <wynik.docx> [--reference-doc szablon] [--template szablon] "
                  "[--engine auto|pandoc|python-docx] [--title-page] [--styles-only] [--set POLE=WARTOŚĆ] [--keep-images] [--pdf] — zapis DOCX z Markdown, "
                  "diagramy mermaid/SVG jako PNG, kontrola wyniku i opcjonalny podgląd PDF",
    "pii-anonymize": "pii-anonymize <plik|katalog> [...] [--out katalog] [--engine auto|presidio|regex] [--add TYP,TYP] — "
                     "kopia z pseudonimami PII_TYP_NNN (domyślnie w dane-anon/); wynik: tylko liczby wykrytych danych",
    "pii-restore": "pii-restore <plik> [...] — podstawia prawdziwe wartości za pseudonimy; wynik w strefie wrażliwej "
                   "(_przywrocone/), której agent nie czyta",
    "pii-scan": "pii-scan <plik> [...] — ryzyko resztkowe: wiersze z możliwymi danymi osobowymi (bez wartości)",
    "pii-status": "pii-status — tryb FLOWKIT_PII, strefa danych wrażliwych, sejf pseudonimów i silnik Presidio",
    "env-setup": "env-setup [--dir .venv] [--project] [--flowkit docs|pii|all] [--confirm ID] — plan środowiska "
                 "Pythona: venv w katalogu roboczym, zależności projektu, biblioteki FlowKit; instalacja (sieć) "
                 "tylko z --confirm <id planu> po zgodzie użytkownika",
}

ROLE_COMMANDS = {
    # Orkiestrator uruchamia testy i kontrole statyczne w ścieżce szybkiej („make the change, run its check”).
    # Szybki audyt bezpieczeństwa (skill flowkit-devops-security-audit): wersje narzędzi i audyt zależności.
    "orchestrator": HELP + GIT_READ + SEARCH + STATIC + TESTS + DELIVERY + DOCUMENTS + DOCUMENT_WRITE + PII + ENV_SETUP
                    + TOOL_VERSIONS + DEPENDENCY_AUDIT,
    "analyzer": HELP + GIT_READ + SEARCH + STATIC + SECURITY_STATIC + TOOL_VERSIONS + DEPENDENCY_AUDIT + PII_READ,
    # Verifier czyta dokumenty i źródła w niezależnym audycie DOC-AUDIT (bez zapisu DOCX).
    "verifier": HELP + GIT_READ + SEARCH + STATIC + SECURITY_STATIC + TOOL_VERSIONS + DEPENDENCY_AUDIT + TESTS
                + DOCUMENTS + PII_READ,
    "implementer": HELP + STATIC + TESTS + DOCUMENTS + DOCUMENT_WRITE + PII,
    "diagnostics": HELP + GIT_READ + SEARCH + DIAGNOSTICS + TOOL_VERSIONS + DOCUMENTS + PII_READ,
    "analyst": HELP + GIT_READ + SEARCH + DOCUMENTS + DOCUMENT_WRITE + PII,
    "validator": HELP + GIT_READ + SEARCH + VALIDATION + PII_READ,
}
# Skille piszące dokumenty i główny czat bez agenta FlowKit używają roli analyst.
DEFAULT_DOCUMENT_ROLE = "analyst"
SKILL_SCRIPTS = {
    "flowkit-client-pt-prd-writer": {"generate_diagram.py", "sample_screen.py", "export_diagram.py", "validate_diagram.py", "insert_diagrams.py",
                             "check_status_labels.py", "check_client_version.py", "check_pt_quality.py", "check_document_changes.py", "review_client.py"},
    "flowkit-sql-data-assistant": {"check_sql.py"},
    "flowkit-client-message-editor": {"check_message.py"},
    "flowkit-client-solution-docs-writer": {"check_user_docs.py", "check_coverage.py", "make_client_version.py"},
    # osv_check.py wysyła do api.osv.dev nazwy i wersje pakietów; render_report.py zapisuje raport HTML.
    "flowkit-devops-security-audit": {"inventory_versions.py", "osv_check.py", "render_report.py",
                                      "agent_config_check.py"},
}
# Skrypty kontrolne, które tylko czytają pliki: Verifier uruchamia je w audycie, ale nie generuje ani nie wstawia diagramów.
READONLY_SKILL_SCRIPTS = {
    "flowkit-client-pt-prd-writer": {"validate_diagram.py", "check_status_labels.py", "check_client_version.py",
                                     "check_pt_quality.py", "check_document_changes.py"},
    "flowkit-sql-data-assistant": {"check_sql.py"},
    "flowkit-client-message-editor": {"check_message.py"},
    "flowkit-client-solution-docs-writer": {"check_user_docs.py", "check_coverage.py"},
    "flowkit-devops-security-audit": {"inventory_versions.py", "agent_config_check.py"},
}
# Skrypty spoza listy Verifiera, które niczego nie zapisują, więc działają też w trybie tylko do odczytu.
# osv_check.py wypisuje wynik na ekran, a Verifier go nie uruchamia, bo skrypt łączy się z siecią.
NON_WRITING_SKILL_SCRIPTS = {"flowkit-devops-security-audit": {"osv_check.py"}}
ROLE_SKILL_SCRIPTS = {"orchestrator": SKILL_SCRIPTS, "analyst": SKILL_SCRIPTS, "verifier": READONLY_SKILL_SCRIPTS}
SKILL_SCRIPT_ROLES = set(ROLE_SKILL_SCRIPTS)

FORBIDDEN_FLAGS = {"--fix", "--autofix", "--write", "--output-file", "--report-path", "--apply", "--update",
                   "-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprintf",
                   "-fls", "--pre", "--token", "--as", "--as-group", "--password", "--dependency-update",
                   "--kube-context", "--kubeconfig"}
SENSITIVE_PATH = re.compile(
    r"(^|[\\/])(\.env(\.(?!example$)[^\\/]+)?|id_rsa|id_ed25519|credentials(\.[^\\/]+)?|secrets?\.[^\\/]+"
    r"|[^\\/]+\.(pem|key|pfx|p12))$", re.IGNORECASE)
SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), "[UKRYTO]"),
    (re.compile(r"(?i)\b(authorization\s*:\s*)(bearer|basic)\s+\S+"), r"\1[UKRYTO]"),
    (re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/=-]{12,}"), "Bearer [UKRYTO]"),
    (re.compile(r"(?i)\b([\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)[\w-]*)"
                r"(\"?\s*[:=]\s*\"?)[^\s\"',;]+"), r"\1\2[UKRYTO]"),
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), "[UKRYTO]"),
    (re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,})\b"), "[UKRYTO]"),
    (re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^\s:/@]+:)[^\s/@]+@"), r"\1[UKRYTO]@"),
)
PYTHON_NAMES = {"python", "python3", "py"}
SHELLS_AND_RUNNERS = {"sh", "bash", "zsh", "cmd", "powershell", "pwsh", "env", "xargs", "sudo", "eval", "exec"}


def command_name(token: str) -> str:
    name = token.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return re.sub(r"\.(exe|cmd|bat)$", "", name)


def normalized(argv: list[str]) -> list[str]:
    return [command_name(argv[0]), *argv[1:]] if argv else []


def matches(argv: list[str], prefix: str) -> bool:
    words = prefix.split()
    if prefix == "dotnet list package" and argv[:2] == ["dotnet", "list"] and argv[3:4] == ["package"]:
        return True  # dotnet list <projekt|rozwiązanie> package
    return argv[:len(words)] == words or (words[-1] == "-Dtest" and argv[:2] == ["mvn", "-q"]
                                          and len(argv) > 2 and argv[2].startswith("-Dtest="))


def is_skill_script(argv: list[str], scripts: dict[str, set[str]] = SKILL_SCRIPTS) -> bool:
    if len(argv) < 2 or argv[0] not in PYTHON_NAMES:
        return False
    parts = argv[1].replace("\\", "/").split("/")
    return (len(parts) >= 3 and ".." not in parts and parts[-2] == "scripts"
            and parts[-1] in scripts.get(parts[-3], set()))


def skill_script_role_problem(role: str, argv: list[str]) -> str | None:
    """Skrypt skilla, którego rola nie uruchamia: podaj właściwe role zamiast błędu o ścieżce spoza projektu."""
    roles = [name for name, scripts in ROLE_SKILL_SCRIPTS.items() if is_skill_script(argv, scripts)]
    if not roles or role in roles or any(matches(argv, prefix) for prefix in user_allowed(role)[0]):
        return None
    name = argv[1].replace("\\", "/").rsplit("/", 1)[-1]
    return (f"rola {role} nie uruchamia skryptu {name} (role z tym skryptem: {', '.join(roles)}). "
            "Przekaż krok właściwemu agentowi")


# --- Skrypty pomocnicze agentów --------------------------------------------------------
# Skrypt napisany przez agenta na potrzeby pracy leży w agent-context/scripts/ (runtime/procedures/shared-context.md).
# Executor uruchamia tylko taki plik, tylko interpreterem pasującym do rozszerzenia i tylko dla ról, które piszą
# pliki. Kod w wierszu poleceń, podkatalogi, ścieżki z "..", tryb tylko do odczytu i odwołania do strefy danych
# wrażliwych lub sejfu pseudonimów w treści skryptu są odrzucane.
AGENT_SCRIPTS_DIR = ("agent-context", "scripts")
AGENT_SCRIPT_ROLES = {"orchestrator", "analyst", "implementer"}
AGENT_SCRIPT_TYPES = {"python": (".py",), "python3": (".py",), "py": (".py",), "node": (".js", ".mjs", ".cjs")}


def agent_script_path(argv: list[str]) -> str | None:
    """Ścieżka agent-context/scripts/<plik> względem katalogu roboczego albo None.

    Pełna ścieżka (np. C:\\projekt\\agent-context\\scripts\\x.py) jest przyjmowana tylko wtedy, gdy wskazuje ten
    katalog w bieżącym katalogu roboczym."""
    if len(argv) < 2 or argv[0] not in AGENT_SCRIPT_TYPES:
        return None
    raw = argv[1].replace("\\", "/")
    if Path(raw).is_absolute() or re.match(r"^[A-Za-z]:/", raw):
        try:
            raw = Path(raw).resolve().relative_to(Path.cwd().resolve()).as_posix()
        except (ValueError, OSError):
            return None
    parts = raw.split("/")
    if parts[:1] == ["."]:
        parts = parts[1:]
    if (len(parts) == 3 and tuple(parts[:2]) == AGENT_SCRIPTS_DIR and parts[2] not in ("", ".", "..")
            and parts[2].lower().endswith(AGENT_SCRIPT_TYPES[argv[0]])):
        return "/".join(parts)
    return None


def is_agent_script(argv: list[str]) -> bool:
    return agent_script_path(argv) is not None


def agent_script_problem(role: str, argv: list[str]) -> str | None:
    if role not in AGENT_SCRIPT_ROLES:
        return f"rola {role} nie uruchamia skryptów pomocniczych"
    if readonly():
        return f"tryb tylko do odczytu ({READONLY_ENV}): skrypty pomocnicze nie są uruchamiane"
    script = Path(argv[1].replace("\\", "/"))  # agent-context\scripts\x.py także w Linux/macOS
    if not script.is_file():
        return f"brak skryptu: {argv[1]}"
    if not pii_guard.disabled():
        text = script.read_text(encoding="utf-8", errors="replace").replace("\\", "/").lower()
        names = {zone.name.lower() for zone in pii_guard.zones()} | {pii_guard.vault_dir().name.lower()}
        if any(name and name in text for name in names):
            return "skrypt odwołuje się do strefy danych wrażliwych lub sejfu pseudonimów"
    return None


def delivery_problem(argv: list[str]) -> str | None:
    if argv[:2] == ["git", "add"]:
        paths = argv[2:]
        if not paths or any(p.startswith("-") or p in (".", "*", ":/") for p in paths):
            return "git add wymaga jawnej listy plików"
    if argv[:2] == ["git", "commit"] and (len(argv) != 4 or argv[2] != "-m"):
        return "git commit dopuszcza wyłącznie postać: git commit -m <opis>"
    if argv[:2] == ["git", "push"]:
        if len(argv) != 5 or argv[4] in ("main", "master") or argv[4].startswith(("+", "-")) or ":" in argv[4]:
            return "dozwolony jest push nowej gałęzi, bez main, master i wymuszania"
    return None


# --- Granica katalogu roboczego ------------------------------------------------
# Agent widzi tylko katalog, w którym go uruchomiono, i katalogi dopisane przez użytkownika w zmiennej
# FLOWKIT_EXTRA_PATHS (lista rozdzielona ';' w Windows lub ':' w Linux/macOS). Hook odrzuca przypisania
# zmiennych w poleceniu agenta, więc listę zmienia tylko użytkownik.
EXTRA_PATHS_ENV = "FLOWKIT_EXTRA_PATHS"


def allowed_roots() -> list[Path]:
    roots = [Path.cwd().resolve()]
    for item in os.environ.get(EXTRA_PATHS_ENV, "").split(os.pathsep):
        if item.strip():
            roots.append(Path(item.strip()).expanduser().resolve())
    return roots


def within_allowed(path: Path, roots: list[Path] | None = None) -> bool:
    """Ścieżka po rozwinięciu `..`, `~` i dowiązań symbolicznych musi leżeć w dozwolonym katalogu."""
    try:
        target = path.expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    return any(target == root or root in target.parents for root in roots or allowed_roots())


def path_candidates(argv: list[str], skip: set[int]) -> list[str]:
    """Argumenty, które wyglądają na ścieżki: separator, `.`/`~` na początku, litera dysku albo istniejący plik."""
    found = []
    for index, token in enumerate(argv[1:], 1):
        if index in skip or "://" in token:
            continue
        value = token.split("=", 1)[1] if token.startswith("-") and "=" in token else token
        if value.startswith("-") or not value:
            continue
        drive = re.match(r"^[A-Za-z]:[\\/]", value)
        if ":" in value and not drive:
            continue  # rewizje git (HEAD:plik), typy kubectl, pola klucz:wartość
        if drive or "/" in value or "\\" in value or value.startswith((".", "~")) or Path(value).exists():
            found.append(value)
    return found


def path_problem(argv: list[str], skip: set[int]) -> str | None:
    roots = allowed_roots()
    for value in path_candidates(argv, skip):
        if not within_allowed(Path(value), roots):
            return (f"ścieżka poza katalogiem roboczym: {value}. Skopiuj plik do projektu albo poproś użytkownika "
                    f"o dopisanie katalogu do zmiennej {EXTRA_PATHS_ENV}")
    return None


# --- Zgody użytkownika ------------------------------------------------------------
# Polecenia spoza listy roli, które użytkownik świadomie pozwolił wykonywać. Plik leży poza projektem
# (domyślnie ~/.flowkit/allow.json, inna ścieżka: zmienna FLOWKIT_ALLOW_FILE), a hook blokuje jego edycję
# przez agentów. Zgoda nie wyłącza twardych zabezpieczeń: powłok, wrażliwych plików, granicy katalogu
# roboczego, odczytu obiektów Secret ani ochrony gałęzi głównej.
ALLOW_FILE_ENV = "FLOWKIT_ALLOW_FILE"
INLINE_CODE = {("python", "-c"), ("python3", "-c"), ("py", "-c"), ("node", "-e"), ("node", "--eval"), ("node", "-p"),
               ("perl", "-e"), ("ruby", "-e"), ("php", "-r"), ("deno", "eval"), ("bun", "-e")}
INTERPRETERS = {"python", "python3", "py", "node", "perl", "ruby", "php", "deno", "bun", "java", "npx"}


# --- Tryb tylko do odczytu -----------------------------------------------------------
# FLOWKIT_READONLY=1 ustawia użytkownik przed uruchomieniem sesji. Agent wtedy nie zmienia plików (hook blokuje
# Edit/Write), nie zapisuje DOCX i nie wykonuje commit/push/PR. Hook odrzuca przypisania zmiennych w poleceniach
# agenta, więc trybu nie wyłączy ani agent, ani prefiks AUTO:.
READONLY_ENV = "FLOWKIT_READONLY"
WRITE_COMMANDS = DELIVERY + DOCUMENT_WRITE + PII_WRITE


def readonly() -> bool:
    return os.environ.get(READONLY_ENV, "").strip().lower() in ("1", "true", "yes", "on")


def allow_file() -> Path:
    configured = os.environ.get(ALLOW_FILE_ENV, "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".flowkit" / "allow.json"


def allow_entry_problem(entry: str) -> str | None:
    words = normalized(entry.split())
    if not words:
        return "pusty wpis"
    if words[0] in SHELLS_AND_RUNNERS:
        return f"{words[0]} uruchamia dowolne polecenia"
    if words[0] in INTERPRETERS and len(words) < 2:
        return f"sam {words[0]} pozwoliłby uruchomić dowolny kod; podaj skrypt lub moduł"
    if tuple(words[:2]) in INLINE_CODE:
        return "kod podany w wierszu poleceń jest niedozwolony"
    if any(ch in entry for ch in ";&|<>`$\n"):
        return "znaki powłoki są niedozwolone"
    return None


def user_allowed(role: str) -> tuple[list[str], list[str]]:
    """Zwraca (dozwolone prefiksy dla roli, odrzucone wpisy z powodem). Błędny plik = brak zgód."""
    import json

    path = allow_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return [], []
    except (OSError, ValueError) as error:
        return [], [f"{path}: {error}"]
    if not isinstance(data, dict):
        return [], [f"{path}: oczekiwano obiektu JSON"]
    commands = data.get("commands", {})  # plik może zawierać sam klucz "pii" (tryb ochrony danych osobowych)
    if not isinstance(commands, dict):
        return [], [f"{path}: \"commands\" musi być obiektem"]
    allowed, ignored = [], []
    for key in ("*", role):
        entries = commands.get(key) or []
        for entry in entries if isinstance(entries, list) else []:
            problem = allow_entry_problem(str(entry))
            if problem:
                ignored.append(f"{entry}: {problem}")
            else:
                allowed.append(" ".join(normalized(str(entry).split())))
    return allowed, ignored


SUBCOMMAND = re.compile(r"^[a-z][a-z0-9-]*$")


def allow_hint(role: str, argv: list[str]) -> str:
    if argv[0] in BUILTINS:
        return (" To polecenie wbudowane FlowKit: nie dopisuj go do pliku zgód. Jeśli ta rola powinna je mieć, "
                "sprawdź instalację poleceniem doctor (możliwy stary runtime).")
    # Druga część wpisu tylko wtedy, gdy to podpolecenie (np. "dotnet build"), nigdy ścieżka pliku.
    prefix = " ".join(argv[:2]) if len(argv) > 1 and SUBCOMMAND.match(argv[1]) else argv[0]
    if allow_entry_problem(prefix):
        return ""
    return (f" Jeśli chcesz, aby agent wykonywał to polecenie, dopisz \"{prefix}\" do listy \"{role}\" "
            f"w pliku zgód {allow_file()}")


DOCX_TOOLS = ("pandoc", "pypandoc", "mmdc", "rsvg-convert")


def rejection_hint(role: str, argv: list[str]) -> str:
    """Podpowiedź dopasowana do odrzuconego polecenia."""
    joined = " ".join(argv).lower()
    if argv and argv[0] in AGENT_SCRIPT_TYPES and "agent-context" in joined.replace("\\", "/"):
        return (" (skrypt pomocniczy: uruchom go z katalogu roboczego projektu poleceniem "
                "python agent-context/scripts/<plik>.py albo node agent-context/scripts/<plik>.js)")
    # Podpowiedź md-to-docx tylko dla konwersji (narzędzie DOCX albo wejście .md i wynik .docx),
    # nie dla każdego polecenia ze słowem „docx”, np. skryptu użytkownika export_docx.py.
    converts = any(a.lower().endswith(".md") for a in argv) and any(a.lower().endswith(".docx") for a in argv)
    if "md-to-docx" in ROLE_COMMANDS[role] and (argv[0] in DOCX_TOOLS or "pandoc" in joined or converts):
        return " (zapis DOCX: md-to-docx <wejście.md> <wynik.docx> [--template szablon])"
    others = [r for r, prefixes in ROLE_COMMANDS.items() if r != role and any(matches(argv, p) for p in prefixes)]
    if others:
        return f" (polecenie należy do ról: {', '.join(others)} — przekaż krok właściwemu agentowi)"
    return ""


def check(role: str, raw_argv: list[str]) -> str | None:
    """Zwraca powód odrzucenia albo None, gdy polecenie jest dozwolone."""
    if role not in ROLE_COMMANDS:
        return (f"nieznana rola: {role}. Dostępne role: {', '.join(ROLE_COMMANDS)}. "
                f"Do dokumentów i skilli bez agenta FlowKit użyj roli {DEFAULT_DOCUMENT_ROLE}")
    argv = normalized(raw_argv)
    if not argv:
        return "brak polecenia"
    if argv[0] in SHELLS_AND_RUNNERS:
        return f"uruchamianie przez {argv[0]} jest zabronione"
    if readonly() and any(matches(argv, prefix) for prefix in WRITE_COMMANDS):
        return (f"tryb tylko do odczytu ({READONLY_ENV}): {' '.join(argv[:2])} zmienia pliki lub repozytorium. "
                f"Pokaż zmianę jako diff do akceptacji")
    for token in argv[1:]:
        if token in FORBIDDEN_FLAGS or token.split("=", 1)[0] in FORBIDDEN_FLAGS:
            return f"zabroniona opcja: {token}"
        if SENSITIVE_PATH.search(token):
            return f"dostęp do pliku wrażliwego jest zabroniony: {token}"
    if pii_guard.disabled() and argv[0] in PII and argv[0] != "pii-status":
        return (f"ochrona danych osobowych jest wyłączona (tryb disabled, źródło: {pii_guard.mode_source()}): "
                f"pracuj na plikach bez anonimizacji, {argv[0]} nie jest potrzebne")
    problem = pii_problem(argv)
    if problem:
        return problem
    if is_agent_script(argv):
        return agent_script_problem(role, argv) or path_problem(argv, set())
    skill_script = role in ROLE_SKILL_SCRIPTS and is_skill_script(argv, ROLE_SKILL_SCRIPTS[role])
    if not skill_script:
        problem = skill_script_role_problem(role, argv)
        if problem:
            return problem
    problem = path_problem(argv, {1} if skill_script else set())
    if problem:
        return problem
    if skill_script:
        if readonly() and not any(is_skill_script(argv, allowed)
                                  for allowed in (READONLY_SKILL_SCRIPTS, NON_WRITING_SKILL_SCRIPTS)):
            return f"tryb tylko do odczytu ({READONLY_ENV}): skrypt może zapisywać pliki"
        return None
    user_rule = None
    if not any(matches(argv, prefix) for prefix in ROLE_COMMANDS[role]):
        user_rule = next((p for p in user_allowed(role)[0] if matches(argv, p)), None)
        if user_rule is None:
            return (f"polecenie niedozwolone dla roli {role}: {' '.join(argv[:3])}{rejection_hint(role, argv)}."
                    f"{allow_hint(role, argv)}")
    if user_rule is None:
        problem = tool_version_problem(role, argv) or dependency_audit_problem(argv)
        if problem:
            return problem
    if argv[0] == "kubectl":
        if any("secret" in token.lower() for token in argv[1:]):
            return "odczyt obiektów Secret jest zabroniony"
        if user_rule is None and len(argv) > 1 and argv[1] == "apply" and sum(t.startswith("--dry-run") for t in argv) != 1:
            return "kubectl apply wymaga dokładnie jednej opcji --dry-run=client"
    if argv[0] == "git" and any(t.startswith(("--output", "--ext-diff", "--exec")) for t in argv):
        return "opcja git zapisująca plik lub uruchamiająca program jest zabroniona"
    if argv[0] in ("git", "gh"):
        return delivery_problem(argv)
    if argv[0] == "semgrep":
        joined = " ".join(argv[1:]).lower()
        if any(bad in joined for bad in ("--config auto", "--config=auto", "http://", "https://", "r/", "p/")):
            return "semgrep dopuszcza wyłącznie lokalne reguły (bez --config auto i zdalnych URL)"
        if "--metrics=on" in joined or "--metrics on" in joined:
            return "semgrep wymaga wyłączonej telemetrii (bez --metrics=on)"
    if argv[0] == "md-to-docx":
        return md_to_docx_problem(argv[1:])
    if argv[0] == "answer-comments":
        return answer_comments_problem(argv[1:])
    if argv[0] == "env-setup":
        return env_setup_problem(argv[1:])
    return None


def tool_version_problem(role: str, argv: list[str]) -> str | None:
    """Polecenie wersji (python --version) działa tylko w dokładnej postaci: dodatkowy argument mógłby uruchomić kod."""
    prefixes = [p for p in ROLE_COMMANDS[role] if matches(argv, p)]
    if prefixes and all(p in EXACT_VERSIONS for p in prefixes) and not any(argv == p.split() for p in prefixes):
        return f"polecenie wersji bez dodatkowych argumentów: {' / '.join(prefixes)}"
    return None


def dependency_audit_problem(argv: list[str]) -> str | None:
    """Audyt zależności tylko czyta: bez napraw, zapisu raportu do pliku i instalowania pakietów."""
    if not any(matches(argv, p) for p in DEPENDENCY_AUDIT):
        return None
    for token in argv[1:]:
        if token in AUDIT_FORBIDDEN or token.split("=", 1)[0] in AUDIT_FORBIDDEN or re.match(r"^-o\S", token):
            return f"audyt zależności tylko do odczytu: opcja {token} zmienia pliki albo zapisuje raport"
    if argv[0] == "pip-audit" and "--disable-pip" not in argv:
        for index, token in enumerate(argv[1:], 1):
            installs = token in ("-r", "--requirement") or token.startswith(("--requirement=", "-r"))
            positional = not token.startswith("-") and argv[index - 1] not in PIP_AUDIT_VALUE_FLAGS
            if installs or positional:
                return ("pip-audit dla pliku wymagań lub projektu tylko z --disable-pip (bez instalowania pakietów "
                        "w środowisku tymczasowym); wymaga przypiętych wersji, inaczej użyj osv-scanner")
    if argv[:2] == ["dotnet", "list"] or argv[:3] == ["dotnet", "package", "list"]:
        if not any(t in ("--vulnerable", "--outdated", "--deprecated", "--include-transitive") for t in argv):
            return "dotnet list package wymaga --vulnerable, --outdated, --deprecated lub --include-transitive"
    return None


def pii_problem(argv: list[str]) -> str | None:
    """Sejf pseudonimów jest zawsze niedostępny, a strefa danych wrażliwych w trybie FLOWKIT_PII=strict.

    Wyjątek: pii-anonymize czyta surowe pliki ze strefy (lokalnie, do modelu trafiają tylko liczby). Katalog wyniku
    nie może leżeć w strefie. Dotyczy wszystkich poleceń, także git add (strefa nie trafi do repozytorium).
    """
    anonymize = argv[0] == "pii-anonymize"
    for index, token in enumerate(argv[1:], 1):
        for value in pii_guard.path_tokens(token):
            if pii_guard.in_vault(value):
                return "sejf pseudonimów FlowKit jest niedostępny dla agentów"
            if anonymize and argv[index - 1] != "--out" and pii_guard.in_zone(value):
                continue
            reason = pii_guard.protected_reason(value)
            if reason:
                return f"{reason} ({token})"
    return None


def md_to_docx_problem(args: list[str]) -> str | None:
    """Wynik musi być nowym plikiem .docx; źródła i szablony pozostają nietknięte."""
    positional = [a for i, a in enumerate(args) if not a.startswith("-")
                  and (i == 0 or args[i - 1] not in ("--reference-doc", "--template", "--engine", "--set"))]
    if len(positional) != 2:
        return "md-to-docx wymaga: <wejście.md> <wynik.docx>"
    if not positional[1].lower().endswith(".docx"):
        return "md-to-docx zapisuje wyłącznie plik .docx"
    if Path(positional[1]).resolve() == Path(positional[0]).resolve():
        return "md-to-docx nie może nadpisać pliku źródłowego"
    if any(part.lower() == ".git" for part in Path(positional[1]).resolve().parts):
        return "md-to-docx nie zapisuje w katalogu .git"
    return None


def answer_comments_problem(args: list[str]) -> str | None:
    """Odpowiedź na recenzję trafia do nowego pliku .docx; dokument recenzenta pozostaje nietknięty."""
    if len(args) != 3 or not args[2].lower().endswith(".docx"):
        return "answer-comments wymaga: <recenzja.docx> <odpowiedzi.json> <wynik.docx>"
    output = Path(args[2]).resolve()
    if output in (Path(args[0]).resolve(), Path(args[1]).resolve()):
        return "answer-comments nie może nadpisać dokumentu z recenzją"
    if any(part.lower() == ".git" for part in output.parts):
        return "answer-comments nie zapisuje w katalogu .git"
    return None


def with_limits(argv: list[str]) -> list[str]:
    """Ogranicza ilość logów, zanim trafią do kontekstu modelu."""
    name = normalized(argv)
    if name[:2] == ["kubectl", "logs"] and not any(t.startswith("--tail") for t in argv):
        return [*argv, "--tail=200"]
    if name[:2] == ["docker", "logs"] and not any(t.startswith("--tail") for t in argv):
        return [*argv, "--tail", "200"]
    if name[0] == "journalctl" and "-n" not in argv:
        return [*argv, "-n", "200", "--no-pager"]
    if name[0] in ("rg", "grep"):
        exclusions = pii_guard.search_exclusions(name[0])
        if exclusions:  # strefa danych wrażliwych poza przeszukiwaniem (tryb strict)
            return [argv[0], *exclusions, *argv[1:]]
    return argv


def redact(text: str) -> str:
    for pattern, replacement in SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def limit_output(text: str, max_lines: int = MAX_LINES) -> str:
    lines = [line if len(line) <= MAX_LINE_CHARS else line[:MAX_LINE_CHARS] + " […]" for line in text.splitlines()]
    if len(lines) > max_lines:
        tail = max_lines - HEAD_LINES
        lines = lines[:HEAD_LINES] + [f"[… pominięto {len(lines) - max_lines} wierszy …]"] + lines[-tail:]
    return "\n".join(lines)


# --- Odczyt dokumentów ---------------------------------------------------------

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
TEXT_SUFFIXES = {".txt", ".md", ".vtt", ".csv", ".tsv", ".log", ".json", ".yaml", ".yml", ".xml"}


def safe_xml(archive: zipfile.ZipFile, name: str) -> ET.Element:
    data = archive.read(name)
    if b"<!DOCTYPE" in data[:4096].upper():
        raise ValueError("dokument zawiera niedozwoloną deklarację DOCTYPE")
    return ET.fromstring(data)


def open_archive(path: Path) -> zipfile.ZipFile:
    archive = zipfile.ZipFile(path)
    if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED_BYTES:
        raise ValueError("dokument po rozpakowaniu jest zbyt duży")
    return archive


MONOSPACE_FONTS = {"consolas", "courier new", "courier", "cascadia code", "cascadia mono", "lucida console",
                   "menlo", "monaco", "source code pro", "jetbrains mono"}


def numbered_styles(archive: zipfile.ZipFile) -> set[str]:
    """Identyfikatory stylów Worda z punktorem lub numeracją, także odziedziczoną po stylu bazowym."""
    if "word/styles.xml" not in archive.namelist():
        return set()
    own: dict[str, bool | None] = {}
    based: dict[str, str] = {}
    for style in safe_xml(archive, "word/styles.xml").iter(f"{W}style"):
        name = style.get(f"{W}styleId", "")
        own[name] = has_numbering(style)
        parent = style.find(f"{W}basedOn")
        based[name] = parent.get(f"{W}val", "") if parent is not None else ""

    def numbered(name: str) -> bool:
        seen: set[str] = set()
        while name in own and name not in seen:
            if own[name] is not None:
                return bool(own[name])
            seen.add(name)
            name = based[name]
        return False

    return {name for name in own if numbered(name)}


def has_numbering(element: ET.Element) -> bool | None:
    """Czy akapit lub styl sam ustawia punktor albo numer; None, gdy nic o tym nie mówi. numId 0 wyłącza listę."""
    numbering = element.find(f"{W}pPr/{W}numPr")
    if numbering is None:
        return None
    number = numbering.find(f"{W}numId")
    return number is None or number.get(f"{W}val") != "0"


def word_lines(path: Path, separate_items: bool = False) -> list[str]:
    """Tekst dokumentu Word, jeden wiersz na akapit lub wiersz tabeli.

    separate_items (plain-check): punkt listy zaczyna się od „- ”, a akapity w komórce tabeli są osobnymi komórkami.
    Numery wierszy są takie same w obu trybach.
    """
    def text_of(element: ET.Element) -> str:
        return "".join(node.text or "" for node in element.iter(f"{W}t"))

    with open_archive(path) as archive:
        body = safe_xml(archive, "word/document.xml").find(f"{W}body")
        list_styles = numbered_styles(archive) if separate_items else set()

    def is_list_item(block: ET.Element, style: str) -> bool:
        own = has_numbering(block)
        return style in list_styles if own is None else own

    def cell_text(cell: ET.Element) -> str:
        if not separate_items:
            return text_of(cell).strip()
        return " | ".join(text for p in cell.iter(f"{W}p") if (text := text_of(p).strip()))

    def is_code(block: ET.Element, style: str) -> bool:
        """Akapit kodu: styl kodu albo wszystkie fragmenty z tekstem pisane czcionką o stałej szerokości."""
        if re.search(r"source\s*code|^kod|code|preformat|wstępnie", style):
            return True
        fonts = []
        for run in block.iter(f"{W}r"):
            if text_of(run).strip():
                font = run.find(f"{W}rPr/{W}rFonts")
                fonts.append((font.get(f"{W}ascii", "") if font is not None else "").casefold())
        return bool(fonts) and all(name in MONOSPACE_FONTS for name in fonts)

    lines: list[str] = []
    in_code = False
    for block in list(body) if body is not None else []:
        if block.tag == f"{W}p":
            text = text_of(block)
            style = block.find(f"{W}pPr/{W}pStyle")
            style_id = style.get(f"{W}val", "") if style is not None else ""
            value = style_id.casefold()
            level = re.search(r"(?:heading|nag\w*)\D*(\d)", value)
            code = not level and is_code(block, value)
            if code != in_code and (text.strip() or not code):
                lines.append("```")  # blok kodu jak w Markdown: kontrole tekstu go pomijają
                in_code = code
            if text.strip():
                item = separate_items and not level and not code and is_list_item(block, style_id)
                lines.append(f"{'#' * int(level.group(1))} {text}" if level else f"- {text}" if item else text)
        elif block.tag == f"{W}tbl":
            if in_code:
                lines.append("```")
                in_code = False
            for row in block.iter(f"{W}tr"):
                lines.append("| " + " | ".join(cell_text(cell) for cell in row.findall(f"{W}tc")) + " |")
    if in_code:
        lines.append("```")
    return lines


def excel_lines(path: Path) -> list[str]:
    relation = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with open_archive(path) as archive:
        names = set(archive.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in item.iter(f"{S}t"))
                      for item in safe_xml(archive, "xl/sharedStrings.xml").findall(f"{S}si")]
        targets = {r.get("Id"): r.get("Target", "") for r in safe_xml(archive, "xl/_rels/workbook.xml.rels")}
        lines: list[str] = []
        for sheet in safe_xml(archive, "xl/workbook.xml").iter(f"{S}sheet"):
            target = targets.get(sheet.get(relation), "").lstrip("/")
            target = target if target.startswith("xl/") else f"xl/{target}"
            lines.append(f"# Arkusz: {sheet.get('name')}")
            for row in safe_xml(archive, target).iter(f"{S}row"):
                values = []
                for cell in row.findall(f"{S}c"):
                    value = cell.findtext(f"{S}v") or "".join(t.text or "" for t in cell.iter(f"{S}t"))
                    values.append(shared[int(value)] if cell.get("t") == "s" and value else value)
                lines.append("\t".join(values))
    return lines


def pdf_lines(path: Path) -> list[str]:
    if importlib.util.find_spec("pypdf") is None:
        raise ImportError("odczyt PDF wymaga lokalnego pakietu pypdf")
    from pypdf import PdfReader
    lines: list[str] = []
    for number, page in enumerate(PdfReader(str(path)).pages, 1):
        lines.append(f"# Strona {number}")
        lines.extend(line for line in (page.extract_text() or "").splitlines() if line.strip())
    return lines


def document_lines(path: Path, separate_items: bool = False) -> list[str]:
    if SENSITIVE_PATH.search(str(path)):
        raise ValueError("dostęp do pliku wrażliwego jest zabroniony")
    if path.stat().st_size > MAX_DOCUMENT_BYTES:
        raise ValueError("dokument jest zbyt duży")
    suffix = path.suffix.lower()
    if suffix in (".docx", ".dotx"):
        return word_lines(path, separate_items)
    if suffix in (".xlsx", ".xlsm"):
        return excel_lines(path)
    if suffix == ".pdf":
        return pdf_lines(path)
    if suffix in TEXT_SUFFIXES or is_text_file(path):
        return read_text_lines(path)
    raise ValueError(f"nieobsługiwany format: {suffix or 'brak rozszerzenia'} (plik binarny; obsługiwane: "
                     ".docx, .dotx, .xlsx, .xlsm, .pdf i pliki tekstowe, w tym kod źródłowy)")


def is_text_file(path: Path) -> bool:
    """Kod źródłowy i inne pliki tekstowe rozpoznawane po treści: brak bajtów zerowych w początku pliku."""
    with path.open("rb") as handle:
        head = handle.read(8192)
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return True  # UTF-16 z BOM (np. pliki z Visual Studio)
    return b"\0" not in head


def read_text_lines(path: Path) -> list[str]:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace").splitlines()
    try:
        return data.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return data.decode("cp1250", errors="replace").splitlines()  # starsze polskie pliki Windows


def review_note(path: Path) -> str | None:
    """Informacja o komentarzach i zmianach recenzenta, których zwykły odczyt tekstu nie pokazuje."""
    if path.suffix.lower() != ".docx":
        return None
    with open_archive(path) as archive:
        comments = 0
        if "word/comments.xml" in archive.namelist():
            comments = sum(1 for _ in safe_xml(archive, "word/comments.xml").iter(f"{W}comment"))
        body = safe_xml(archive, "word/document.xml")
    changes = sum(1 for tag in ("ins", "del", "moveFrom", "moveTo") for _ in body.iter(f"{W}{tag}"))
    if not comments and not changes:
        return None
    return (f"[Dokument po recenzji: komentarzy: {comments}, śledzonych zmian: {changes}. Tekst pokazano jak po "
            f"przyjęciu zmian. Recenzję odczytaj poleceniem read-comments]")


def read_document(args: list[str]) -> int:
    """read-document <plik> [--outline] [--lines OD-DO]: duże pliki czytane są partiami."""
    if not args:
        print("Użycie: read-document <plik> [--outline] [--lines OD-DO]")
        return 2
    try:
        lines = document_lines(Path(args[0]))
        note = review_note(Path(args[0]))
    except ImportError as error:
        print(f"BRAK BIBLIOTEKI: {error}")
        return 3
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        print(f"BŁĄD: {error}")
        return 2
    total = len(lines)
    if note:
        print(note)
    if "--outline" in args:
        for number, line in enumerate(lines, 1):
            if line.startswith("#"):
                print(f"{number}: {redact(line)[:MAX_LINE_CHARS]}")
        print(f"[Wierszy: {total}]")
        return 0
    start, end = 1, DOCUMENT_PAGE_LINES
    if "--lines" in args:
        match = re.fullmatch(r"(\d+)-(\d+)", args[args.index("--lines") + 1] if args.index("--lines") + 1 < len(args) else "")
        if not match:
            print("BŁĄD: użyj --lines OD-DO")
            return 2
        start, end = int(match.group(1)), min(int(match.group(2)), int(match.group(1)) + DOCUMENT_PAGE_LINES - 1)
    for number, line in enumerate(lines[start - 1:end], start):
        print(f"{number}: {redact(line)[:MAX_LINE_CHARS]}")
    if end < total:
        print(f"[Pokazano {start}-{end} z {total}. Dalszą część odczytaj przez --lines {end + 1}-{end + DOCUMENT_PAGE_LINES}]")
    return 0


def detect_docx_libs() -> int:
    for label, module in (("python-docx", "docx"), ("mammoth", "mammoth"), ("docx2txt", "docx2txt"),
                          ("pypandoc", "pypandoc"), ("pypdf", "pypdf"), ("playwright", "playwright"),
                          ("cairosvg", "cairosvg")):
        print(f"{label}: {'AVAILABLE' if importlib.util.find_spec(module) else 'MISSING'}")
    for label, tool in (("pandoc", "pandoc"), ("mermaid-cli (mmdc)", "mmdc"), ("npx", "npx"), ("rsvg-convert", "rsvg-convert")):
        print(f"{label}: {'AVAILABLE' if shutil.which(tool) else 'MISSING'}")
    print("Zapis DOCX: md-to-docx (Pandoc, a bez niego python-docx). Odczyt: read-document.")
    return 0


def check_json(paths: list[str]) -> int:
    """check-json: składnia plików JSON, bez wykonywania ich treści."""
    import json

    if not paths:
        print("Użycie: check-json <plik.json> [...]")
        return 2
    failed = 0
    for name in paths:
        path = Path(name)
        try:
            if path.stat().st_size > MAX_DOCUMENT_BYTES:
                raise ValueError("plik jest zbyt duży")
            json.loads(path.read_text(encoding="utf-8-sig"))
            print(f"PASS {name}")
        except (OSError, ValueError, UnicodeDecodeError) as error:
            failed += 1
            print(f"FAIL {name}: {redact(str(error))[:MAX_LINE_CHARS]}")
    print(STATUS_FOOTER.format(code=1 if failed else 0))
    return 1 if failed else 0


def plain_check(args: list[str]) -> int:
    """plain-check: kontrola prostego języka (runtime/plain_language.py), bez zapisu plików."""
    import plain_language

    try:
        return plain_language.main(args)
    except SystemExit as error:  # argparse: błędne opcje lub --help
        return error.code if isinstance(error.code, int) else 2


def show_help(role: str) -> int:
    print(f"Rola: {role}. Uruchamiaj: flowkit_exec.py --role {role} -- <polecenie> [argumenty]")
    print(f"Czas lokalny: {time.strftime('%Y-%m-%d %H:%M:%S')} (do nazw plików agent-context i wpisów z godziną)")
    hidden = set(PII) - {"pii-status"} if pii_guard.disabled() else set()
    print("Polecenia wbudowane:")
    for prefix in ROLE_COMMANDS[role]:
        if prefix in BUILTINS and prefix not in hidden:
            print(f"  {BUILTINS[prefix]}")
    print("Dozwolone polecenia (prefiksy):")
    print("  " + " · ".join(p for p in ROLE_COMMANDS[role] if p not in BUILTINS))
    print(f"Dane osobowe ({pii_guard.MODE_ENV}): {pii_mode_hint()}")
    print(f"Python projektu: {python_env_hint()}")
    if role in ROLE_SKILL_SCRIPTS:
        for skill, scripts in sorted(ROLE_SKILL_SCRIPTS[role].items()):
            print(f"  python <katalog skilla>/{skill}/scripts/<{'|'.join(sorted(scripts))}>")
    if role in AGENT_SCRIPT_ROLES:
        print("Skrypty pomocnicze: python agent-context/scripts/<plik>.py · node agent-context/scripts/<plik>.js")
    allowed, ignored = user_allowed(role)
    print(f"Zgody użytkownika ({allow_file()}):")
    print("  " + (" · ".join(allowed) if allowed else "brak") + " — te polecenia wykonuj sam, nie odsyłaj ich do czatu")
    for item in ignored:
        print(f"  pominięto: {item}")
    print("Bez powłoki, potoków, przekierowań i łączenia poleceń. Odrzucone polecenie zgłoś użytkownikowi.")
    return 0


def pii_mode_hint() -> str:
    current = pii_guard.mode()
    if current == "disabled":
        return "disabled — ochrona wyłączona przez użytkownika: pracuj na plikach bez anonimizacji i bez pii-*"
    if current == "off":
        return "off — strefa danych wrażliwych jest czytelna; pseudonimy z kopii nadal przepisuj dokładnie"
    return "strict — strefa danych wrażliwych zablokowana; pracuj na kopiach z pii-anonymize"


def python_env_hint() -> str:
    env = project_python_env()
    if env is None:
        return (f"{sys.executable} (globalny: w projekcie nie znaleziono .venv, venv, env ani VIRTUAL_ENV; "
                f"inny interpreter wskaże użytkownik w {PYTHON_ENV})")
    return f"{env.python} (źródło: {env.source}) — python, pytest i narzędzia z tego środowiska"


def run_doctor(role: str) -> int:
    """Diagnoza środowiska FlowKit (runtime/flowkit_doctor.py) z zgodami liczonymi dla roli agenta."""
    import flowkit_doctor

    return flowkit_doctor.main(["--role", role])


def md_to_docx(args: list[str]) -> int:
    try:
        result = subprocess.run([sys.executable, str(RUNTIME_DIR / "md_to_docx.py"), *args], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=DOCUMENT_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        print(f"PRZEKROCZONO CZAS: {DOCUMENT_TIMEOUT} s")
        return 124
    print(limit_output(redact(result.stdout.decode("utf-8", "replace"))))
    return result.returncode


def run_review(argv: list[str]) -> int:
    """read-comments i answer-comments: recenzja DOCX (runtime/docx_review.py)."""
    import docx_review

    return docx_review.main(argv)


def run_pii(argv: list[str]) -> int:
    """pii-*: lokalny silnik pii_guard.py w osobnym procesie; wynik zawiera tylko liczby i ścieżki."""
    command = argv[0].removeprefix("pii-")
    try:
        result = subprocess.run([sys.executable, str(RUNTIME_DIR / "pii_guard.py"), command, *argv[1:]],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                timeout=DOCUMENT_TIMEOUT, check=False, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired:
        print(f"PRZEKROCZONO CZAS: {DOCUMENT_TIMEOUT} s")
        return 124
    print(limit_output(redact(result.stdout.decode("utf-8", "replace"))))
    print(STATUS_FOOTER.format(code=result.returncode))
    return result.returncode


# --- Środowisko Pythona projektu -----------------------------------------------------
# Agent uruchamia executor globalnym Pythonem, ale testy i narzędzia projektu muszą działać w jego środowisku
# wirtualnym. Kolejność: FLOWKIT_PYTHON (interpreter albo katalog środowiska, ustawia użytkownik), aktywne
# VIRTUAL_ENV / CONDA_PREFIX, a potem katalogi .venv, venv, env, .env w katalogu roboczym i katalogach nadrzędnych
# do korzenia repozytorium. Skrypty skilli i narzędzia FlowKit (md-to-docx, pii-*) nadal używają Pythona FlowKit.
PYTHON_ENV = "FLOWKIT_PYTHON"
VENV_NAMES = (".venv", "venv", "env", ".env")


class PythonEnv:
    def __init__(self, python: Path, bin_dir: Path, root: Path, source: str) -> None:
        self.python, self.bin_dir, self.root, self.source = python, bin_dir, root, source


def _env_python(root: Path) -> tuple[Path, Path] | None:
    """Interpreter i katalog programów środowiska (venv: Scripts/ lub bin/, conda w Windows: katalog główny)."""
    for bin_dir in (root / "Scripts", root / "bin", root):
        for name in ("python.exe", "python", "python3"):
            candidate = bin_dir / name
            if candidate.is_file():
                return candidate, bin_dir
    return None


def _is_env(root: Path) -> bool:
    return root.is_dir() and ((root / "pyvenv.cfg").is_file() or (root / "conda-meta").is_dir())


def project_python_env(cwd: Path | None = None) -> PythonEnv | None:
    configured = os.environ.get(PYTHON_ENV, "").strip()
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            root = path.parent.parent if path.parent.name.lower() in ("scripts", "bin") else path.parent
            return PythonEnv(path, path.parent, root, PYTHON_ENV)
        found = _env_python(path) if path.is_dir() else None
        if found:
            return PythonEnv(found[0], found[1], path, PYTHON_ENV)
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        value = os.environ.get(variable, "").strip()
        found = _env_python(Path(value)) if value and Path(value).is_dir() else None
        if found:
            return PythonEnv(found[0], found[1], Path(value), variable)
    base = (cwd or Path.cwd()).resolve()
    for directory in (base, *base.parents):
        for name in VENV_NAMES:
            root = directory / name
            found = _env_python(root) if _is_env(root) else None
            if found:
                return PythonEnv(found[0], found[1], root, str(root))
        if (directory / ".git").exists():
            break
    return None


def command_env(env: PythonEnv | None) -> dict[str, str]:
    """Środowisko procesu jak po aktywacji venv: katalog programów na początku PATH i VIRTUAL_ENV."""
    result = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if env is not None:
        result["PATH"] = str(env.bin_dir) + os.pathsep + result.get("PATH", "")
        result["VIRTUAL_ENV"] = str(env.root)
        result.pop("PYTHONHOME", None)
    return result


def resolve_executable(argv: list[str], name: list[str], env: PythonEnv | None) -> str | None:
    if name[0] in PYTHON_NAMES:
        return str(env.python) if env is not None else sys.executable
    if env is not None:
        local = shutil.which(argv[0], path=str(env.bin_dir))
        if local:
            return local
    return shutil.which(argv[0])


# --- Przygotowanie środowiska (env-setup) --------------------------------------------
# Na żądanie użytkownika: venv w katalogu roboczym z zależnościami projektu i biblioteki FlowKit. Bez --confirm
# polecenie tylko pokazuje plan i jego identyfikator (skrót poleceń). Instalacja pobiera pakiety z PyPI, więc
# rusza dopiero z --confirm <id>, który agent podaje po zgodzie użytkownika na ten plan. Zmiana planu (inne
# pliki wymagań, inne środowisko) zmienia identyfikator, więc stara zgoda nie obejmuje nowego planu.
INSTALL_TIMEOUT = 1800
REQUIREMENTS_DIR = RUNTIME_DIR / "requirements"
FLOWKIT_GROUPS = {"docs": ("docs",), "pii": ("pii",), "all": ("docs", "pii")}
SPACY_MODEL = "pl_core_news_lg"
PROJECT_REQUIREMENTS = ("requirements.txt", "requirements-dev.txt", "requirements-test.txt", "dev-requirements.txt")
PROJECT_EXTRAS = ("dev", "test", "tests")


def env_setup_options(args: list[str]) -> tuple[dict | None, str | None]:
    options: dict = {"dir": ".venv", "project": False, "flowkit": None, "confirm": None}
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--project":
            options["project"] = True
        elif arg in ("--dir", "--flowkit", "--confirm"):
            if index + 1 >= len(args):
                return None, f"{arg} wymaga wartości"
            options[arg[2:]] = args[index + 1]
            index += 1
        else:
            return None, f"nieznana opcja env-setup: {arg}"
        index += 1
    if options["flowkit"] is not None and options["flowkit"] not in FLOWKIT_GROUPS:
        return None, f"--flowkit przyjmuje: {', '.join(FLOWKIT_GROUPS)}"
    folder = Path(options["dir"])
    if folder.is_absolute() or len(folder.parts) != 1 or folder.name in ("", ".", ".."):
        return None, "--dir: podaj nazwę katalogu w katalogu roboczym (np. .venv)"
    return options, None


def env_setup_problem(args: list[str]) -> str | None:
    options, problem = env_setup_options(args)
    if problem:
        return problem
    if options["confirm"] is not None and readonly():
        return f"tryb tylko do odczytu ({READONLY_ENV}): env-setup --confirm instaluje pakiety. Pokaż plan użytkownikowi"
    return None


def project_requirements(base: Path) -> tuple[list[str] | None, str]:
    """Argumenty pip dla zależności projektu: pliki requirements*.txt, a bez nich pyproject.toml z sekcją [project]."""
    files = [name for name in PROJECT_REQUIREMENTS if (base / name).is_file()]
    if files:
        return [arg for name in files for arg in ("-r", name)], ", ".join(files)
    pyproject = base / "pyproject.toml"
    if pyproject.is_file():
        try:
            import tomllib
            project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project") or {}
        except (ImportError, ValueError, OSError):
            project = {}
        if project:
            extras = [e for e in PROJECT_EXTRAS if e in (project.get("optional-dependencies") or {})]
            target = "." + (f"[{','.join(extras)}]" if extras else "")
            return ["-e", target], f"pyproject.toml ({target})"
    return None, "brak plików requirements*.txt i sekcji [project] w pyproject.toml"


def env_setup_plan(options: dict, base: Path | None = None) -> tuple[list[tuple[str, list[str]]], list[str]]:
    base = (base or Path.cwd()).resolve()
    steps: list[tuple[str, list[str]]] = []
    notes: list[str] = []
    env = project_python_env(base)
    if env is None:
        root = base / options["dir"]
        python = root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        steps.append((f"Nowe środowisko {options['dir']} w {base}", [sys.executable, "-m", "venv", str(root)]))
        notes.append(f"{options['dir']} trafi do .git/info/exclude (bez zmian w .gitignore)")
    else:
        python = env.python
        notes.append(f"środowisko już jest: {env.root} (źródło: {env.source}), nie tworzę nowego")
    if options["project"]:
        requirements, description = project_requirements(base)
        if requirements:
            steps.append((f"Zależności projektu: {description}",
                          [str(python), "-m", "pip", "install", *requirements]))
        else:
            notes.append(f"zależności projektu: {description}")
    if options["flowkit"]:
        user = [] if sys.prefix != sys.base_prefix else ["--user"]  # globalny Python: instalacja dla użytkownika
        for group in FLOWKIT_GROUPS[options["flowkit"]]:
            steps.append((f"Biblioteki FlowKit ({group}) dla Pythona FlowKit {sys.executable}",
                          [sys.executable, "-m", "pip", "install", *user, "-r", str(REQUIREMENTS_DIR / f"{group}.txt")]))
            if group == "pii":
                steps.append((f"Polski model spaCy {SPACY_MODEL}",
                              [sys.executable, "-m", "spacy", "download", SPACY_MODEL, *user]))
    return steps, notes


def env_plan_id(steps: list[tuple[str, list[str]]]) -> str:
    import hashlib

    return hashlib.sha256("\n".join(" ".join(cmd) for _, cmd in steps).encode("utf-8")).hexdigest()[:10]


def exclude_from_git(root: Path) -> None:
    """Dopisuje katalog środowiska do .git/info/exclude (lokalnie, bez zmiany .gitignore)."""
    for directory in (root.parent, *root.parent.parents):
        if (directory / ".git").is_dir():
            exclude = directory / ".git" / "info" / "exclude"
            line = "/" + root.relative_to(directory).as_posix() + "/"
            current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
            if line not in current.splitlines():
                exclude.parent.mkdir(parents=True, exist_ok=True)
                exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n") + line + "\n",
                                   encoding="utf-8")
            return


def env_setup(args: list[str]) -> int:
    options, _ = env_setup_options(args)
    steps, notes = env_setup_plan(options)
    plan_id = env_plan_id(steps)
    print(f"PLAN env-setup (id: {plan_id}):")
    for number, (description, command) in enumerate(steps, 1):
        print(f"  {number}. {description}")
        print(f"     {' '.join(command)}")
    for note in notes:
        print(f"  · {note}")
    if not steps:
        print("Nic do zrobienia.")
        print(STATUS_FOOTER.format(code=0))
        return 0
    if options["confirm"] is None:
        print("Instalacja pobiera pakiety z PyPI (sieć). Pokaż ten plan użytkownikowi i uruchom go dopiero po zgodzie:")
        print("  " + " ".join(["env-setup", *args, "--confirm", plan_id]))
        print(STATUS_FOOTER.format(code=0))
        return 0
    if options["confirm"] != plan_id:
        print(f"ODRZUCONO: plan zmienił się od zgody (teraz id {plan_id}). Pokaż nowy plan i poproś o zgodę ponownie.")
        print(STATUS_FOOTER.format(code=2))
        return 2
    environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    environment.pop("PYTHONHOME", None)
    for description, command in steps:
        print(f"== {description}")
        try:
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    timeout=INSTALL_TIMEOUT, check=False, env=environment)
        except subprocess.TimeoutExpired:
            print(f"PRZEKROCZONO CZAS: {INSTALL_TIMEOUT} s (krok: {description}). Kolejne kroki pominięte.")
            return 124
        print(limit_output(redact(result.stdout.decode("utf-8", "replace")), 60))
        if result.returncode != 0:
            print(f"BŁĄD kroku: {description}. Kolejne kroki pominięte.")
            print(STATUS_FOOTER.format(code=result.returncode))
            return result.returncode
        if command[1:3] == ["-m", "venv"]:
            exclude_from_git(Path(command[3]))
    env = project_python_env()
    print(f"GOTOWE: Python projektu {env.python if env else sys.executable}")
    print(STATUS_FOOTER.format(code=0))
    return 0


GLOB_CHARS = re.compile(r"[*?\[]")


def expand_globs(argv: list[str]) -> list[str]:
    """Rozwija wzorce (np. diagrams/D-*.yaml) jak powłoka, ale tylko w katalogu roboczym i FLOWKIT_EXTRA_PATHS.

    Executor działa bez powłoki, więc bez tego skrypty dostałyby wzorzec dosłownie. Wzorzec bez dopasowań
    zostaje bez zmian (jak w bash), a dopasowania spoza dozwolonych katalogów są pomijane.
    """
    import glob

    roots = allowed_roots()
    expanded = [argv[0]]
    for token in argv[1:]:
        if token.startswith("-") or "://" in token or not GLOB_CHARS.search(token):
            expanded.append(token)
            continue
        matches = sorted(m for m in glob.glob(token) if within_allowed(Path(m), roots))
        expanded.extend(matches or [token])
    return expanded


def run(argv: list[str], role: str = "orchestrator") -> int:
    argv = expand_globs(argv)
    name = normalized(argv)
    if name[0] == "help":
        return show_help(role)
    if name[0] == "doctor":
        return run_doctor(role)
    if name[0] == "md-to-docx":
        return md_to_docx(argv[1:])
    if name[0] in ("read-comments", "answer-comments"):
        return run_review(name)
    if name[0] == "read-document":
        return read_document(argv[1:])
    if name[0] == "detect-docx-libs":
        return detect_docx_libs()
    if name[0] == "check-json":
        return check_json(argv[1:])
    if name[0] == "plain-check":
        return plain_check(argv[1:])
    if name[0] in PII:
        return run_pii(argv)
    if name[0] == "env-setup":
        return env_setup(argv[1:])
    argv = with_limits(argv)
    if is_agent_script(name):
        argv = [argv[0], agent_script_path(name), *argv[2:]]
    skill_script = role in ROLE_SKILL_SCRIPTS and is_skill_script(name, ROLE_SKILL_SCRIPTS[role])
    env = None if skill_script else project_python_env()  # skrypty skilli działają w Pythonie FlowKit
    executable = resolve_executable(argv, name, env)
    if env is not None and name[0] == "py" and len(argv) > 1 and re.fullmatch(r"-\d+(\.\d+)?(-\d+)?", argv[1]):
        argv = [argv[0], *argv[2:]]  # wybór wersji launchera py nie dotyczy interpretera środowiska projektu
    if executable is None:
        print(f"BRAK NARZĘDZIA: {argv[0]} (status: NOT_RUN)")
        return 127
    long_running = TESTS + tuple(user_allowed(role)[0])  # testy i zgody użytkownika (np. budowanie)
    timeout = (TEST_TIMEOUT if is_agent_script(name) or any(matches(name, prefix) for prefix in long_running)
               else DEFAULT_TIMEOUT)
    try:
        # Wynik jest czytany jako UTF-8, więc skrypty Pythona też piszą w UTF-8 (polskie znaki w Windows).
        result = subprocess.run([executable, *argv[1:]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, timeout=timeout, check=False, env=command_env(env))
    except subprocess.TimeoutExpired:
        print(f"PRZEKROCZONO CZAS: {timeout} s (status: UNKNOWN)")
        return 124
    print(limit_output(redact(result.stdout.decode("utf-8", "replace"))))
    print(STATUS_FOOTER.format(code=result.returncode))
    return result.returncode


# --- Dziennik audytu -----------------------------------------------------------------
# Każde polecenie agenta (wykonane i odrzucone) trafia jako wiersz JSON do pliku poza projektem
# (domyślnie ~/.flowkit/audit.log, inna ścieżka: FLOWKIT_AUDIT_FILE, wyłączenie: FLOWKIT_AUDIT_FILE=off).
# Argumenty są zapisywane po ukryciu sekretów, a skrót SHA-256 pozwala porównać wywołania bez ich treści.
# Hook blokuje agentom edycję dziennika, a błąd zapisu nie przerywa pracy.
AUDIT_FILE_ENV = "FLOWKIT_AUDIT_FILE"
AUDIT_MAX_CHARS = 1000


def audit_file() -> Path | None:
    configured = os.environ.get(AUDIT_FILE_ENV, "").strip()
    if configured.lower() == "off":
        return None
    return Path(configured).expanduser() if configured else Path.home() / ".flowkit" / "audit.log"


def audit(role: str, argv: list[str], decision: str, *, reason: str | None = None, exit_code: int | None = None,
          duration: float | None = None) -> None:
    import datetime
    import hashlib

    path = audit_file()
    if path is None:
        return
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "role": role,
        "cwd": str(Path.cwd()),
        "command": redact(" ".join(argv))[:AUDIT_MAX_CHARS],
        "args_sha256": hashlib.sha256("\0".join(argv).encode("utf-8", "replace")).hexdigest(),
        "decision": decision,
    }
    if reason is not None:
        entry["reason"] = redact(reason)[:AUDIT_MAX_CHARS]
    if not pii_guard.strict():
        entry["pii_mode"] = pii_guard.mode()  # użytkownik osłabił (off) lub wyłączył (disabled) ochronę danych
    if exit_code is not None:
        entry["exit_code"] = exit_code
    if duration is not None:
        entry["duration_s"] = round(duration, 2)
    write_audit(entry, path)


def write_audit(entry: dict, path: Path | None = None) -> None:
    """Dopisuje wiersz JSON do dziennika audytu. Błąd zapisu tylko ostrzega na stderr."""
    import json

    path = path or audit_file()
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as error:
        print(f"FlowKit: nie zapisano dziennika audytu ({path}): {error}", file=sys.stderr)


def main(args: list[str]) -> int:
    import time

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(args) == 3 and args[0] == "--role" and args[2] == "--" and args[1] in ROLE_COMMANDS:
        return show_help(args[1])
    if len(args) < 4 or args[0] != "--role" or args[2] != "--":
        print("Użycie: flowkit_exec.py --role <rola> -- <polecenie> [argumenty]. "
              "Lista poleceń: flowkit_exec.py --role <rola> -- help")
        return 2
    role, argv = args[1], args[3:]
    if normalized(argv)[:1] in (["--help"], ["-h"]):
        argv = ["help"]
    problem = check(role, argv)
    if problem:
        audit(role, argv, "rejected", reason=problem, exit_code=2)
        # Przy nieznanej roli help tej samej roli też zostałby odrzucony: wskaż rolę, która istnieje.
        help_role = role if role in ROLE_COMMANDS else DEFAULT_DOCUMENT_ROLE
        print(f"ODRZUCONO: {problem}. Lista dozwolonych poleceń: flowkit_exec.py --role {help_role} -- help")
        return 2
    started = time.monotonic()
    code = run(argv, role)
    audit(role, argv, "allowed", exit_code=code, duration=time.monotonic() - started)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
