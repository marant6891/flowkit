"""Zestawienie wersji w repozytorium: środowiska, zależności, obrazy, CI i IaC. Tylko czyta pliki, bez sieci.

Użycie:
  python inventory_versions.py <katalog-repo> [--section summary|runtimes|deps|images|ci|iac|all]
                               [--ecosystem npm|pypi|nuget|maven|go|rubygems|composer]
                               [--offset N] [--limit N] [--format md|json]

Domyślnie `--section summary`: znalezione manifesty, deklarowane wersje środowisk i liczby zależności
(bezpośrednie, zablokowane w pliku lock, przechodnie). Listę zależności pokazuje `--section deps`, stronami
(`--offset`, `--limit`), bo wynik executora ma limit wierszy.

Skrypt pomija katalogi zależności i build (node_modules, .venv, bin, obj, target, vendor…), katalog .git
i strefę danych wrażliwych FlowKit (dane-wrazliwe/, _przywrocone/ i FLOWKIT_PII_ZONE). Nie czyta plików .env
ani kluczy. Wartości to dokładnie to, co jest w plikach: skrypt nie zgaduje wersji ani podatności.

Kody wyjścia: 0 = wynik, 2 = błędny katalog lub argumenty.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "bin", "obj", "dist", "build", "target",
    "vendor", ".terraform", ".idea", ".vs", ".gradle", ".mvn", "packages", ".tox", ".mypy_cache", ".pytest_cache",
    "site-packages", "bower_components", ".next", ".nuxt", "coverage", "dane-wrazliwe", "_przywrocone",
}
MAX_FILE_BYTES = 60_000_000
MAX_FILES = 20_000
PINNED_MIN = 5
ECOSYSTEMS = ("npm", "pypi", "nuget", "maven", "go", "rubygems", "composer")


@dataclass
class Dep:
    ecosystem: str
    name: str
    spec: str = ""
    locked: str = ""
    scope: str = "prod"
    source: str = ""


@dataclass
class Item:
    kind: str
    name: str
    version: str
    source: str
    note: str = ""


@dataclass
class Inventory:
    root: Path
    manifests: list[str] = field(default_factory=list)
    runtimes: list[Item] = field(default_factory=list)
    deps: list[Dep] = field(default_factory=list)
    locks: dict[str, dict[str, str]] = field(default_factory=dict)  # plik lock -> {nazwa: wersja}
    lock_kinds: dict[str, str] = field(default_factory=dict)  # plik lock bez stałej nazwy -> ekosystem
    lock_base: dict[str, str] = field(default_factory=dict)  # zainstalowane pakiety -> katalog projektu
    lock_extra: dict[str, list[tuple[str, str]]] = field(default_factory=dict)  # kolejne wersje (zagnieżdżone npm)
    pinned_files: set[str] = field(default_factory=set)  # requirements z samymi wersjami == (pełna lista)
    gradle_vars: dict[str, str] = field(default_factory=dict)  # zmienne wersji Gradle (ext, gradle.properties)
    local_images: set[str] = field(default_factory=set)  # obrazy budowane lokalnie (compose: build + image)
    images: list[Item] = field(default_factory=list)
    ci: list[Item] = field(default_factory=list)
    iac: list[Item] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def skip_dirs() -> set[str]:
    zone = os.environ.get("FLOWKIT_PII_ZONE", "").strip()
    extra = {Path(z.strip()).name for z in zone.split(os.pathsep) if z.strip()}
    return SKIP_DIRS | extra


def walk(root: Path) -> list[Path]:
    skipped, found = skip_dirs(), []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in skipped and (not d.startswith(".") or d == ".github"))
        for name in sorted(files):
            if name.startswith(".env") or name.endswith((".pem", ".key", ".pfx", ".p12")):
                continue
            found.append(Path(current) / name)
            if len(found) >= MAX_FILES:
                return found
    return found


# --- npm ---------------------------------------------------------------------------------------

def parse_package_json(inv: Inventory, path: Path) -> None:
    data = json.loads(read(path))
    src = inv.rel(path)
    engines = data.get("engines") or {}
    for name, value in engines.items() if isinstance(engines, dict) else []:
        inv.runtimes.append(Item("runtime", name, str(value), src, "engines"))
    if data.get("packageManager"):
        inv.runtimes.append(Item("menedżer", "packageManager", str(data["packageManager"]), src))
    for key, scope in (("dependencies", "prod"), ("devDependencies", "dev"), ("optionalDependencies", "optional"),
                       ("peerDependencies", "peer")):
        for name, spec in (data.get(key) or {}).items():
            inv.deps.append(Dep("npm", name, str(spec), scope=scope, source=src))


def npm_lock_versions(data: dict) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Wersje z package-lock (v2/v3): pierwsza wersja nazwy i lista kolejnych (zagnieżdżone node_modules)."""
    locked: dict[str, str] = {}
    extra: list[tuple[str, str]] = []
    for key, info in sorted((data.get("packages") or {}).items(), key=lambda item: item[0].count("node_modules/")):
        if key and "node_modules/" in key and isinstance(info, dict) and info.get("version") and not info.get("link"):
            name, version = key.rsplit("node_modules/", 1)[1], str(info["version"])
            if name not in locked:
                locked[name] = version
            elif locked[name] != version and (name, version) not in extra:
                extra.append((name, version))
    return locked, extra


def parse_package_lock(inv: Inventory, path: Path) -> None:
    data = json.loads(read(path))
    locked, extra = npm_lock_versions(data)
    if extra:
        inv.lock_extra[inv.rel(path)] = extra
    if not locked:  # lockfileVersion 1

        def visit(deps: dict) -> None:
            for name, info in deps.items():
                if isinstance(info, dict):
                    locked.setdefault(name, str(info.get("version", "")))
                    visit(info.get("dependencies") or {})

        visit(data.get("dependencies") or {})
    inv.locks[inv.rel(path)] = locked


def yarn_name(spec: str) -> str:
    spec = spec.strip().strip('"')
    at = spec.find("@", 1)
    return spec[:at] if at > 0 else spec


def parse_yarn_lock(inv: Inventory, path: Path) -> None:
    locked: dict[str, str] = {}
    names: list[str] = []
    for line in read(path).splitlines():
        if line and not line.startswith((" ", "#")) and line.rstrip().endswith(":"):
            names = [yarn_name(s) for s in line.rstrip()[:-1].split(",")]
            continue
        match = re.match(r'^\s+version:?\s+"?([^"\s]+)"?', line)
        if match and names:
            for name in names:
                locked.setdefault(name, match.group(1))
            names = []
    inv.locks[inv.rel(path)] = locked


def parse_pnpm_lock(inv: Inventory, path: Path) -> None:
    locked: dict[str, str] = {}
    section = ""
    for line in read(path).splitlines():
        if line and not line.startswith(" "):
            section = line.rstrip(":")
            continue
        match = re.match(r"^  '?/?(@?[^@\s']+)@([^(:'\s]+)", line) if section in ("packages", "snapshots") else None
        if match:
            locked.setdefault(match.group(1), match.group(2))
    inv.locks[inv.rel(path)] = locked


# --- Python ------------------------------------------------------------------------------------

REQ_LINE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$")


def pep508(inv: Inventory, text: str, src: str, scope: str) -> None:
    match = REQ_LINE.match(text.strip())
    if match:
        spec = match.group(3).split(";")[0].strip()
        locked = spec[2:].strip() if spec.startswith("==") and "*" not in spec and "," not in spec else ""
        inv.deps.append(Dep("pypi", match.group(1).lower(), spec, locked, scope, src))


def parse_requirements(inv: Inventory, path: Path) -> None:
    src = inv.rel(path)
    scope = "dev" if re.search(r"dev|test|lint|doc", path.name, re.I) else "prod"
    start = len(inv.deps)
    for raw in read(path).splitlines():
        line = raw.split(" #", 1)[0].strip()
        if not line or line.startswith(("#", "-", "git+", "http")):
            continue
        pep508(inv, line, src, scope)
    added = inv.deps[start:]
    head = "\n".join(read(path).splitlines()[:15]).lower()
    generated = re.search(r"lock|constraint|frozen|freeze", path.name, re.I) or any(
        marker in head for marker in ("pip-compile", "uv pip compile", "pip freeze", "pdm export", "poetry export"))
    if generated and len(added) >= PINNED_MIN and all(d.locked for d in added):
        # Pełna lista przypiętych wersji (np. z pip freeze lub pip-compile) działa jak plik lock: nie dzieli
        # zależności na bezpośrednie i przechodnie.
        inv.pinned_files.add(src)
        inv.locks[src] = {d.name: d.locked for d in added}
        inv.lock_kinds[src] = "pypi"
        for dep in added:
            dep.scope = f"{dep.scope}, pełna lista"


def parse_pyproject(inv: Inventory, path: Path) -> None:
    if tomllib is None:
        inv.warnings.append(f"{inv.rel(path)}: brak tomllib (Python < 3.11), plik pominięty")
        return
    data = tomllib.loads(read(path))
    src = inv.rel(path)
    project = data.get("project") or {}
    if project.get("requires-python"):
        inv.runtimes.append(Item("runtime", "python", project["requires-python"], src, "requires-python"))
    for dep in project.get("dependencies") or []:
        pep508(inv, dep, src, "prod")
    for group, deps in (project.get("optional-dependencies") or {}).items():
        for dep in deps:
            pep508(inv, dep, src, f"extra:{group}")
    for group, deps in (data.get("dependency-groups") or {}).items():
        for dep in deps if isinstance(deps, list) else []:
            if isinstance(dep, str):
                pep508(inv, dep, src, f"group:{group}")
    poetry = (data.get("tool") or {}).get("poetry") or {}
    groups = [("prod", poetry.get("dependencies") or {}), ("dev", poetry.get("dev-dependencies") or {})]
    groups += [(f"group:{g}", (v or {}).get("dependencies") or {}) for g, v in (poetry.get("group") or {}).items()]
    for scope, deps in groups:
        for name, spec in deps.items():
            value = spec.get("version", "") if isinstance(spec, dict) else str(spec)
            if name.lower() == "python":
                inv.runtimes.append(Item("runtime", "python", value, src, "tool.poetry"))
            else:
                inv.deps.append(Dep("pypi", name.lower(), value, scope=scope, source=src))


def parse_toml_lock(inv: Inventory, path: Path) -> None:
    if tomllib is None:
        return
    data = tomllib.loads(read(path))
    inv.locks[inv.rel(path)] = {str(p.get("name", "")).lower(): str(p.get("version", ""))
                                for p in data.get("package") or [] if p.get("name")}


def parse_pipfile_lock(inv: Inventory, path: Path) -> None:
    data = json.loads(read(path))
    locked = {}
    for section in ("default", "develop"):
        for name, info in (data.get(section) or {}).items():
            locked[name.lower()] = str((info or {}).get("version", "")).lstrip("=")
    inv.locks[inv.rel(path)] = locked


# --- .NET --------------------------------------------------------------------------------------

def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_msbuild(inv: Inventory, path: Path) -> None:
    root = ET.fromstring(read(path).encode("utf-8"))
    src = inv.rel(path)
    for el in root.iter():
        name = local(el.tag)
        if name in ("TargetFramework", "TargetFrameworks") and el.text:
            for tfm in el.text.split(";"):
                if tfm.strip():
                    inv.runtimes.append(Item("runtime", "dotnet", tfm.strip(), src, name))
        elif name in ("PackageReference", "PackageVersion", "GlobalPackageReference"):
            package = el.get("Include") or el.get("Update")
            version = el.get("Version") or el.get("VersionOverride") or next(
                (c.text or "" for c in el if local(c.tag) in ("Version", "VersionOverride")), "")
            if package:
                inv.deps.append(Dep("nuget", package, version, scope="central" if name == "PackageVersion" else "prod",
                                    source=src))


def parse_packages_lock(inv: Inventory, path: Path) -> None:
    data = json.loads(read(path))
    locked = {}
    for packages in (data.get("dependencies") or {}).values():
        for name, info in packages.items():
            locked.setdefault(name, str(info.get("resolved", "")))
    inv.locks[inv.rel(path)] = locked


def parse_global_json(inv: Inventory, path: Path) -> None:
    version = ((json.loads(read(path)).get("sdk")) or {}).get("version")
    if version:
        inv.runtimes.append(Item("sdk", "dotnet-sdk", str(version), inv.rel(path), "global.json"))


# --- Java --------------------------------------------------------------------------------------

def parse_pom(inv: Inventory, path: Path) -> None:
    root = ET.fromstring(read(path).encode("utf-8"))
    src = inv.rel(path)
    props: dict[str, str] = {}
    for el in root:
        if local(el.tag) == "properties":
            props = {local(p.tag): (p.text or "").strip() for p in el}
        if local(el.tag) == "parent":
            fields = {local(c.tag): (c.text or "").strip() for c in el}
            inv.deps.append(Dep("maven", f"{fields.get('groupId')}:{fields.get('artifactId')}",
                                fields.get("version", ""), fields.get("version", ""), "parent", src))

    def resolve(value: str) -> str:
        return re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m.group(1), m.group(0)), value)

    for key in ("java.version", "maven.compiler.release", "maven.compiler.source", "maven.compiler.target"):
        if props.get(key):
            inv.runtimes.append(Item("runtime", "java", props[key], src, key))
    for el in root.iter():
        if local(el.tag) != "dependency":
            continue
        fields = {local(c.tag): (c.text or "").strip() for c in el}
        if fields.get("groupId") and fields.get("artifactId"):
            version = resolve(fields.get("version", ""))
            locked = version if version and not version.startswith(("${", "[", "(")) else ""
            inv.deps.append(Dep("maven", f"{fields['groupId']}:{fields['artifactId']}", version, locked,
                                fields.get("scope", "compile"), src))


GRADLE_DEP = re.compile(r"\b(\w*(?:[Ii]mplementation|[Aa]pi|[Cc]ompileOnly|[Rr]untimeOnly|classpath))\s*\(?\s*"
                        r"[\"']([^:\"'\s]+):([^:\"'\s]+):([^\"'\s)]+)[\"']")


GRADLE_VAR = re.compile(r"^\s*(?:ext\.|def\s+|val\s+)?([A-Za-z_]\w*)\s*=\s*[\"']([\w.+-]+)[\"']\s*$", re.M)
SECRET_NAME = re.compile(r"(?i)pass|secret|token|key|credential|signing")
GRADLE_PROP = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*=\s*([\w.+-]+)\s*$", re.M)


def parse_gradle_vars(inv: Inventory, path: Path) -> None:
    """Zmienne wersji: variables.gradle, bloki ext w build.gradle i gradle.properties."""
    text = read(path)
    pattern = GRADLE_PROP if path.name == "gradle.properties" else GRADLE_VAR
    for match in pattern.finditer(text):
        if not SECRET_NAME.search(match.group(1)):  # hasła podpisu i klucze nie trafiają do zestawienia
            inv.gradle_vars.setdefault(match.group(1), match.group(2))
    if path.name == "variables.gradle":
        for match in re.finditer(r"^\s*([A-Za-z_]\w*)\s*=\s*(\d[\w.+-]*)\s*$", text, re.M):
            inv.gradle_vars.setdefault(match.group(1), match.group(2))


def parse_version_catalog(inv: Inventory, path: Path) -> None:
    """Katalog wersji Gradle (gradle/libs.versions.toml): biblioteki z wersją wprost lub przez version.ref."""
    if tomllib is None:
        return
    data, src = tomllib.loads(read(path)), inv.rel(path)
    versions = {k: (v if isinstance(v, str) else (v or {}).get("strictly") or (v or {}).get("require") or "")
                for k, v in (data.get("versions") or {}).items()}
    for entry in (data.get("libraries") or {}).values():
        if isinstance(entry, str):
            parts = entry.split(":")
            module, version = ":".join(parts[:2]), parts[2] if len(parts) > 2 else ""
        else:
            module = entry.get("module") or f"{entry.get('group')}:{entry.get('name')}"
            ver = entry.get("version", "")
            version = versions.get(ver["ref"], "") if isinstance(ver, dict) and "ref" in ver else str(ver or "")
        locked = version if version and not re.search(r"[$+\[(]", version) else ""
        inv.deps.append(Dep("maven", module, version, locked, "catalog", src))
    for name, plugin in (data.get("plugins") or {}).items():
        if isinstance(plugin, dict) and plugin.get("id"):
            ver = plugin.get("version", "")
            version = versions.get(ver["ref"], "") if isinstance(ver, dict) else str(ver or "")
            inv.runtimes.append(Item("plugin", plugin["id"], version, src, "gradle plugin"))


def resolve_gradle_vars(inv: Inventory) -> None:
    for dep in inv.deps:
        if dep.ecosystem != "maven" or "$" not in dep.spec or dep.locked:
            continue
        name = re.sub(r"^\$\{?(?:rootProject\.)?(?:ext\.)?|\}$", "", dep.spec)
        value = inv.gradle_vars.get(name)
        if value:
            dep.locked = value
            dep.spec = f"{value} ({dep.spec})"


def parse_gradle(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    parse_gradle_vars(inv, path)
    for match in GRADLE_DEP.finditer(text):
        version = match.group(4)
        locked = version if not re.search(r"[$+\[(]", version) else ""
        inv.deps.append(Dep("maven", f"{match.group(2)}:{match.group(3)}", version, locked, match.group(1), src))
    for pattern in (r"languageVersion\s*(?:=|\.set\()\s*JavaLanguageVersion\.of\((\d+)\)",
                    r"sourceCompatibility\s*=\s*(?:JavaVersion\.VERSION_)?['\"]?([\d._]+)"):
        for match in re.finditer(pattern, text):
            inv.runtimes.append(Item("runtime", "java", match.group(1), f"{src}:{line_of(text, match.start())}"))


def parse_gradle_wrapper(inv: Inventory, path: Path) -> None:
    match = re.search(r"gradle-([\d.]+)-", read(path))
    if match:
        inv.runtimes.append(Item("narzędzie", "gradle", match.group(1), inv.rel(path), "wrapper"))


# --- Go, Ruby, PHP -----------------------------------------------------------------------------

def parse_go_mod(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    for key in ("go", "toolchain"):
        match = re.search(rf"^{key}\s+(\S+)", text, re.M)
        if match:
            inv.runtimes.append(Item("runtime", "go", match.group(1), src, key))
    block = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("require ("):
            block = True
            continue
        if block and stripped == ")":
            block = False
            continue
        body = stripped[len("require "):] if stripped.startswith("require ") else (stripped if block else "")
        parts = body.split()
        if len(parts) >= 2:
            scope = "indirect" if "// indirect" in body else "prod"
            inv.deps.append(Dep("go", parts[0], parts[1], parts[1], scope, src))


def parse_gemfile_lock(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    locked: dict[str, str] = {}
    direct: list[str] = []
    section = ""
    for line in text.splitlines():
        if line and not line.startswith(" "):
            section = line.strip()
            continue
        spec = re.match(r"^    ([^\s(]+) \(([^)]+)\)$", line)
        if spec and section in ("GEM", "GIT", "PATH"):
            locked.setdefault(spec.group(1), spec.group(2))
        dep = re.match(r"^  ([^\s(!]+)", line)
        if dep and section == "DEPENDENCIES":
            direct.append(dep.group(1))
        if section == "RUBY VERSION" and line.strip():
            inv.runtimes.append(Item("runtime", "ruby", line.strip().replace("ruby ", ""), src))
        if section == "BUNDLED WITH" and line.strip():
            inv.runtimes.append(Item("narzędzie", "bundler", line.strip(), src))
    for name in direct:
        inv.deps.append(Dep("rubygems", name, "", locked.get(name, ""), "prod", src))
    inv.locks[src] = locked


def parse_composer_json(inv: Inventory, path: Path) -> None:
    data, src = json.loads(read(path)), inv.rel(path)
    for key, scope in (("require", "prod"), ("require-dev", "dev")):
        for name, spec in (data.get(key) or {}).items():
            if name == "php":
                inv.runtimes.append(Item("runtime", "php", str(spec), src, key))
            elif not name.startswith("ext-"):
                inv.deps.append(Dep("composer", name, str(spec), scope=scope, source=src))


def parse_composer_lock(inv: Inventory, path: Path) -> None:
    data = json.loads(read(path))
    inv.locks[inv.rel(path)] = {p["name"]: str(p.get("version", "")) for key in ("packages", "packages-dev")
                                for p in data.get(key) or [] if p.get("name")}


# --- Obrazy, CI, IaC, pliki wersji ---------------------------------------------------------------

VAR_REF = re.compile(r"\$\{([A-Za-z_]\w*)(?::?-([^}]*))?\}|\$([A-Za-z_]\w*)")


def expand_ref(ref: str, defaults: dict[str, str] | None = None) -> tuple[str, str]:
    """Podstawia wartości domyślne zmiennych (${TAG:-15-alpine}, ARG w Dockerfile). Zwraca (obraz, uwaga)."""
    unresolved: list[str] = []

    def value(match: re.Match) -> str:
        name = match.group(1) or match.group(3)
        if match.group(2) is not None:
            return match.group(2)
        if defaults and name in defaults:
            return defaults[name]
        unresolved.append(name)
        return "${" + name + "}"

    expanded = VAR_REF.sub(value, ref)
    if unresolved:
        return expanded, f"wersja ze zmiennej {', '.join(unresolved)} bez wartości domyślnej"
    return expanded, ("domyślna wartość zmiennej" if expanded != ref else "")


def image_tag(ref: str) -> str:
    last = ref.split("@")[0].rsplit("/", 1)[-1]
    return last.rsplit(":", 1)[1] if ":" in last else ""


def image_note(ref: str) -> str:
    if "@sha256:" in ref:
        return "przypięty digest"
    if "${" in ref:
        return ""
    tag = image_tag(ref)
    if not tag:
        return "bez tagu (latest)"
    return "tag latest" if tag == "latest" else ""


def parse_dockerfile(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    stages = set()
    args = {m.group(1): m.group(2).strip("\"'") for m in re.finditer(r"^\s*ARG\s+(\w+)=(\S+)", text, re.M | re.I)}
    for match in re.finditer(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", text, re.M | re.I):
        ref, note = expand_ref(match.group(1), args)
        if match.group(2):
            stages.add(match.group(2).lower())
        if ref.lower() in stages or ref.lower() == "scratch":
            continue
        notes = "; ".join(n for n in (image_note(ref), note) if n)
        inv.images.append(Item("obraz", ref, image_tag(ref), f"{src}:{line_of(text, match.start())}", notes))


def compose_block_has_build(lines: list[str], index: int) -> bool:
    """Czy mapa YAML, w której leży wiersz `image:`, ma też klucz `build:` (ten sam poziom wcięcia)."""
    indent = len(lines[index]) - len(lines[index].lstrip())
    for step in (-1, 1):
        i = index + step
        while 0 <= i < len(lines):
            line = lines[i]
            if line.strip() and not line.lstrip().startswith("#"):
                current = len(line) - len(line.lstrip())
                if current < indent:
                    break
                if current == indent and re.match(r"\s*build:", line):
                    return True
            i += step
    return False


def parse_compose(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^\s*image:\s*[\"']?([^\s\"'#]+)", line)
        if not match:
            continue
        ref, note = expand_ref(match.group(1))
        if compose_block_has_build(lines, index):
            inv.local_images.add(ref.split(":")[0])
        notes = "; ".join(n for n in (image_note(ref), note) if n)
        inv.images.append(Item("obraz", ref, image_tag(ref), f"{src}:{index + 1}", notes))


SETUP_KEYS = re.compile(r"^\s*(node|python|dotnet|java|go|ruby|php|terraform|helm|kubectl)-version:\s*"
                        r"[\"']?([^\"'#\n]+?)[\"']?\s*$", re.M)


def parse_workflow(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    for match in re.finditer(r"^\s*-?\s*uses:\s*[\"']?([^\s\"'#]+)", text, re.M):
        ref = match.group(1)
        if ref.startswith(("./", "docker://")):
            continue
        action, _, version = ref.partition("@")
        if re.fullmatch(r"[0-9a-f]{40}", version):
            note = "przypięty SHA"
        elif action.split("/")[0] in ("actions", "github"):
            note = "tag (akcja GitHub)"
        else:
            note = "tag lub gałąź: zalecany SHA"
        inv.ci.append(Item("akcja", action, version or "brak", f"{src}:{line_of(text, match.start())}", note))
    for match in SETUP_KEYS.finditer(text):
        inv.ci.append(Item("runtime CI", match.group(1), match.group(2).strip(),
                           f"{src}:{line_of(text, match.start())}"))
    for match in re.finditer(r"^\s*runs-on:\s*([^\n#]+)", text, re.M):
        inv.ci.append(Item("runner", "runs-on", match.group(1).strip(), f"{src}:{line_of(text, match.start())}"))
    for match in re.finditer(r"^\s*(?:container|image):\s*[\"']?([a-z0-9][^\s\"'#{]*:[^\s\"'#]+)", text, re.M):
        ref, note = expand_ref(match.group(1))
        notes = "; ".join(n for n in (image_note(ref), note) if n)
        inv.ci.append(Item("obraz CI", ref, image_tag(ref), f"{src}:{line_of(text, match.start())}", notes))


def parse_terraform(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    for match in re.finditer(r"required_version\s*=\s*\"([^\"]+)\"", text):
        inv.iac.append(Item("terraform", "terraform", match.group(1), f"{src}:{line_of(text, match.start())}"))
    for match in re.finditer(r"([\w-]+)\s*=\s*\{([^{}]*\bsource\s*=[^{}]*)\}", text):
        body = match.group(2)
        source = re.search(r"source\s*=\s*\"([^\"]+)\"", body)
        version = re.search(r"version\s*=\s*\"([^\"]+)\"", body)
        if source:
            inv.iac.append(Item("provider", source.group(1), version.group(1) if version else "brak ograniczenia",
                                f"{src}:{line_of(text, match.start())}"))
    for match in re.finditer(r"module\s+\"([^\"]+)\"\s*\{([^}]*)\}", text):
        body = match.group(2)
        source = re.search(r"source\s*=\s*\"([^\"]+)\"", body)
        version = re.search(r"version\s*=\s*\"([^\"]+)\"", body)
        ref = re.search(r"[?&]ref=([^\"&]+)", source.group(1)) if source else None
        if source and not source.group(1).startswith(("./", "../")):
            value = version.group(1) if version else (ref.group(1) if ref else "brak wersji")
            inv.iac.append(Item("moduł", source.group(1).split("?")[0], value,
                                f"{src}:{line_of(text, match.start())}"))


def parse_terraform_lock(inv: Inventory, path: Path) -> None:
    text = read(path)
    inv.locks[inv.rel(path)] = {m.group(1): m.group(2) for m in
                                re.finditer(r"provider\s+\"([^\"]+)\"\s*\{\s*version\s*=\s*\"([^\"]+)\"", text)}


def parse_chart(inv: Inventory, path: Path) -> None:
    text, src = read(path), inv.rel(path)
    for key in ("version", "appVersion", "kubeVersion"):
        match = re.search(rf"^{key}:\s*[\"']?([^\"'\n#]+)", text, re.M)
        if match:
            inv.iac.append(Item("helm", f"chart {key}", match.group(1).strip(),
                                f"{src}:{line_of(text, match.start())}"))
    deps = text.split("\ndependencies:", 1)[1] if "\ndependencies:" in text else ""
    for block in re.split(r"\n\s*-\s+", "\n" + deps)[1:]:
        name = re.search(r"name:\s*[\"']?([^\s\"']+)", block)
        version = re.search(r"version:\s*[\"']?([^\s\"']+)", block)
        if name:
            inv.iac.append(Item("helm dependency", name.group(1), version.group(1) if version else "brak", src))


VERSION_FILES = {".nvmrc": "node", ".node-version": "node", ".python-version": "python", ".ruby-version": "ruby",
                 ".java-version": "java", ".go-version": "go", ".terraform-version": "terraform",
                 "runtime.txt": "python"}


def parse_version_file(inv: Inventory, path: Path) -> None:
    lines = [ln.strip() for ln in read(path).splitlines() if ln.strip() and not ln.startswith("#")]
    if path.name == ".tool-versions":
        for line in lines:
            parts = line.split()
            if len(parts) >= 2:
                inv.runtimes.append(Item("runtime", parts[0], " ".join(parts[1:]), inv.rel(path), ".tool-versions"))
    elif lines:
        inv.runtimes.append(Item("runtime", VERSION_FILES[path.name], lines[0], inv.rel(path), path.name))


# --- Dopasowanie plików ----------------------------------------------------------------------------

EXACT = {
    "package.json": parse_package_json, "package-lock.json": parse_package_lock,
    "npm-shrinkwrap.json": parse_package_lock, "yarn.lock": parse_yarn_lock, "pnpm-lock.yaml": parse_pnpm_lock,
    "pyproject.toml": parse_pyproject, "poetry.lock": parse_toml_lock, "uv.lock": parse_toml_lock,
    "pdm.lock": parse_toml_lock, "Pipfile.lock": parse_pipfile_lock, "Directory.Packages.props": parse_msbuild,
    "Directory.Build.props": parse_msbuild, "packages.lock.json": parse_packages_lock,
    "global.json": parse_global_json, "pom.xml": parse_pom, "build.gradle": parse_gradle,
    "build.gradle.kts": parse_gradle, "gradle-wrapper.properties": parse_gradle_wrapper,
    "variables.gradle": parse_gradle_vars, "gradle.properties": parse_gradle_vars,
    "libs.versions.toml": parse_version_catalog, "go.mod": parse_go_mod,
    "Gemfile.lock": parse_gemfile_lock, "composer.json": parse_composer_json, "composer.lock": parse_composer_lock,
    ".terraform.lock.hcl": parse_terraform_lock, "Chart.yaml": parse_chart, ".tool-versions": parse_version_file,
    **{name: parse_version_file for name in VERSION_FILES},
}


def parser_for(path: Path):
    name, low = path.name, path.name.lower()
    parts = path.as_posix().lower().split("/")
    if name in EXACT:
        return EXACT[name]
    if re.fullmatch(r"requirements[\w.-]*\.(txt|in)", low) or (parts[-2:-1] == ["requirements"] and low.endswith(".txt")):
        return parse_requirements
    if low.endswith((".csproj", ".fsproj", ".vbproj")):
        return parse_msbuild
    if low in ("dockerfile", "containerfile") or low.startswith("dockerfile.") or low.endswith(".dockerfile"):
        return parse_dockerfile
    if re.fullmatch(r"(docker-)?compose[\w.-]*\.ya?ml", low):
        return parse_compose
    if len(parts) >= 3 and parts[-3:-1] == [".github", "workflows"] and low.endswith((".yml", ".yaml")):
        return parse_workflow
    if low.endswith(".tf"):
        return parse_terraform
    return None


VENV_NAMES = re.compile(r"^(\.?venv[\w.-]*|env|\.env[\w-]*env)$")
INSTALLED_DEPTH = 3


def find_installed(root: Path) -> list[tuple[Path, str]]:
    """Środowiska z zainstalowanymi pakietami: .venv/venv (site-packages) i node_modules/.package-lock.json."""
    found: list[tuple[Path, str]] = []
    skipped = skip_dirs() - {".venv", "venv", "env", "node_modules"}
    for current, dirs, _ in os.walk(root):
        depth = len(Path(current).relative_to(root).parts)
        for name in list(dirs):
            path = Path(current) / name
            if name == "node_modules" and (path / ".package-lock.json").is_file():
                found.append((path / ".package-lock.json", "npm"))
            elif VENV_NAMES.match(name) and (path / "pyvenv.cfg").is_file():
                found += [(site, "pypi") for site in (*path.glob("Lib/site-packages"), *path.glob("lib/python*/site-packages"))]
        dirs[:] = [d for d in dirs if d not in skipped and d not in ("node_modules",) and not VENV_NAMES.match(d)
                   and (not d.startswith(".") or d == ".github")] if depth < INSTALLED_DEPTH else []
    return found


def parse_installed(inv: Inventory, path: Path, ecosystem: str) -> None:
    key = f"{inv.rel(path)} (zainstalowane)"
    if ecosystem == "npm":
        locked, extra = npm_lock_versions(json.loads(read(path)))
        inv.locks[key] = locked
        if extra:
            inv.lock_extra[key] = extra
    else:
        locked = {}
        for meta in path.glob("*.dist-info/METADATA"):
            head = meta.read_text(encoding="utf-8", errors="replace")[:2000]
            name, version = re.search(r"^Name:\s*(\S+)", head, re.M), re.search(r"^Version:\s*(\S+)", head, re.M)
            if name and version:
                locked[name.group(1).lower()] = version.group(1)
        inv.locks[key] = locked
    inv.lock_kinds[key] = ecosystem
    env_dir = path.parent if ecosystem == "npm" else next(p for p in path.parents if (p / "pyvenv.cfg").is_file())
    inv.lock_base[key] = inv.rel(env_dir.parent) if env_dir.parent != inv.root else "."
    inv.manifests.append(key)


def collect(root: Path) -> Inventory:
    inv = Inventory(root)
    for path, ecosystem in find_installed(root):
        try:
            parse_installed(inv, path, ecosystem)
        except (OSError, ValueError) as error:
            inv.warnings.append(f"{inv.rel(path)}: nie odczytano zainstalowanych pakietów ({error})")
    for path in walk(root):
        parser = parser_for(path)
        if parser is None:
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                inv.warnings.append(f"{inv.rel(path)}: plik za duży, pominięty")
                continue
            parser(inv, path)
            inv.manifests.append(inv.rel(path))
        except (OSError, ValueError, ET.ParseError, KeyError, TypeError, AttributeError) as error:
            inv.warnings.append(f"{inv.rel(path)}: nie odczytano ({type(error).__name__}: {error})")
    resolve_gradle_vars(inv)
    mark_local_images(inv)
    link_locks(inv)
    return inv


def mark_local_images(inv: Inventory) -> None:
    """Obraz z compose, który ma `build:`, powstaje z repozytorium: brak tagu lub `latest` to nie problem obrazu bazowego."""
    for item in inv.images:
        if item.name.split("@")[0].split(":")[0] in inv.local_images:
            item.note = "budowany lokalnie (build:)"


LOCK_ECOSYSTEM = {"package-lock.json": "npm", "npm-shrinkwrap.json": "npm", "yarn.lock": "npm", "pnpm-lock.yaml": "npm",
                  "poetry.lock": "pypi", "uv.lock": "pypi", "pdm.lock": "pypi", "Pipfile.lock": "pypi",
                  "packages.lock.json": "nuget", "Gemfile.lock": "rubygems", "composer.lock": "composer",
                  ".terraform.lock.hcl": "terraform"}


def lock_ecosystem(inv: Inventory, lock: str) -> str | None:
    return inv.lock_kinds.get(lock) or LOCK_ECOSYSTEM.get(Path(lock).name)


NUGET_EXACT = re.compile(r"\[\s*(\d[\w.+-]*)\s*\]|(\d[\w.+-]*)")


def nuget_version(spec: str) -> str:
    """Wersja z manifestu NuGet: `12.0.1` (najniższa dozwolona, tę wybiera restore) albo `[12.0.1]`; zakres: brak."""
    match = NUGET_EXACT.fullmatch(spec.strip())
    return (match.group(1) or match.group(2)) if match else ""


def link_locks(inv: Inventory) -> None:
    """Wersja zablokowana: z pliku lock w katalogu manifestu albo najbliższym katalogu nadrzędnym (monorepo).

    NuGet bez pliku lock: wersja podana wprost w manifeście."""
    for dep in inv.deps:
        if dep.locked:
            continue
        folder = Path(dep.source.split(":")[0]).parent
        base = {lock: Path(inv.lock_base.get(lock, Path(lock).parent.as_posix())) for lock in inv.locks}
        candidates = [lock for lock in inv.locks if lock_ecosystem(inv, lock) == dep.ecosystem
                      and (folder == base[lock] or base[lock] in folder.parents)]
        # Najbliższy katalog wygrywa; przy remisie plik lock przed pakietami zainstalowanymi.
        candidates.sort(key=lambda lock: (-len(base[lock].parts), lock in inv.lock_base))
        for lock in candidates:
            value = inv.locks[lock].get(dep.name) or inv.locks[lock].get(dep.name.lower())
            if value:
                dep.locked = value
                break
        if not dep.locked and dep.ecosystem == "nuget":
            dep.locked = nuget_version(dep.spec)


# --- Wynik -------------------------------------------------------------------------------------

def cell(value: str) -> str:
    return (value or "-").replace("|", "\\|").replace("\n", " ")


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return out


def items_table(items: list[Item]) -> list[str]:
    if not items:
        return ["Brak w repozytorium."]
    return table(["Rodzaj", "Nazwa", "Wersja", "Źródło", "Uwagi"],
                 [[i.kind, i.name, i.version, i.source, i.note] for i in items])


def ecosystem_rows(inv: Inventory) -> list[list[str]]:
    rows = []
    for eco in ECOSYSTEMS:
        deps = [d for d in inv.deps if d.ecosystem == eco]
        locks = {k: v for k, v in inv.locks.items() if lock_ecosystem(inv, k) == eco}
        if not deps and not locks:
            continue
        pinned = [d for d in deps if d.source in inv.pinned_files]
        direct = [d for d in deps if d.scope != "indirect" and d.source not in inv.pinned_files]
        if pinned and not direct:
            rows.append([eco, "UNKNOWN (pełna lista)", str(len(pinned)), "UNKNOWN (pełna lista)",
                         ", ".join(sorted(locks))])
            continue
        if eco == "go":
            transitive = str(len(deps) - len(direct))
        elif locks:
            all_locked = {n for data in locks.values() for n in data}
            transitive = str(len(all_locked - {d.name for d in direct} - {d.name.lower() for d in direct}))
        else:
            transitive = "brak pliku lock"
        rows.append([eco, str(len(direct)), str(sum(1 for d in direct if d.locked)), transitive,
                     ", ".join(sorted(locks)) or "-"])
    return rows


def summary(inv: Inventory) -> list[str]:
    out = [f"# Zestawienie wersji: {inv.root.name}", "", f"Manifesty i pliki lock: {len(inv.manifests)}"]
    out += [f"- {m}" for m in inv.manifests[:60]]
    if len(inv.manifests) > 60:
        out.append(f"- … i {len(inv.manifests) - 60} więcej")
    rows = ecosystem_rows(inv)
    out += ["", "## Zależności według ekosystemu", ""]
    out += table(["Ekosystem", "Bezpośrednie", "Z wersją zablokowaną", "Przechodnie (z lock)", "Pliki lock"], rows) \
        if rows else ["Brak zależności w obsługiwanych manifestach."]
    out += ["", "## Środowiska uruchomieniowe (deklarowane)", "", *items_table(inv.runtimes)]
    counts = f"obrazy: {len(inv.images)}, CI: {len(inv.ci)}, IaC: {len(inv.iac)}"
    out += ["", f"Pozostałe sekcje ({counts}): `--section images|ci|iac`, zależności: `--section deps`."]
    return out


def deps_section(inv: Inventory, ecosystem: str | None, offset: int, limit: int) -> list[str]:
    deps = [d for d in inv.deps if ecosystem in (None, d.ecosystem)]
    page = deps[offset:offset + limit]
    out = ["## Zależności bezpośrednie", ""]
    out += table(["Ekosystem", "Nazwa", "Wymaganie", "Zablokowana", "Zakres", "Źródło"],
                 [[d.ecosystem, d.name, d.spec, d.locked, d.scope, d.source] for d in page]) if page else ["Brak."]
    if offset + limit < len(deps):
        out.append(f"\nPokazano {offset + 1}-{offset + len(page)} z {len(deps)}. Dalej: --offset {offset + limit}")
    return out


def render(inv: Inventory, args: argparse.Namespace) -> str:
    sections = {"summary": lambda: summary(inv),
                "runtimes": lambda: ["## Środowiska", "", *items_table(inv.runtimes)],
                "deps": lambda: deps_section(inv, args.ecosystem, args.offset, args.limit),
                "images": lambda: ["## Obrazy kontenerów", "", *items_table(inv.images)],
                "ci": lambda: ["## CI (GitHub Actions)", "", *items_table(inv.ci)],
                "iac": lambda: ["## Terraform i Helm", "", *items_table(inv.iac)]}
    chosen = ["summary", "deps", "images", "ci", "iac"] if args.section == "all" else [args.section]
    out: list[str] = []
    for name in chosen:
        out += [*sections[name](), ""]
    if inv.warnings:
        out += ["## Ostrzeżenia", "", *[f"- {w}" for w in inv.warnings]]
    return "\n".join(out).rstrip() + "\n"


def to_json(inv: Inventory) -> str:
    data = {"root": inv.root.name, "manifests": inv.manifests, "runtimes": [asdict(i) for i in inv.runtimes],
            "deps": [asdict(d) for d in inv.deps], "locks": {k: len(v) for k, v in inv.locks.items()},
            "images": [asdict(i) for i in inv.images], "ci": [asdict(i) for i in inv.ci],
            "iac": [asdict(i) for i in inv.iac], "warnings": inv.warnings}
    return json.dumps(data, ensure_ascii=False, indent=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zestawienie wersji w repozytorium (tylko odczyt).")
    parser.add_argument("root")
    parser.add_argument("--section", default="summary",
                        choices=["summary", "runtimes", "deps", "images", "ci", "iac", "all"])
    parser.add_argument("--ecosystem", choices=ECOSYSTEMS)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=120)
    parser.add_argument("--format", default="md", choices=["md", "json"])
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"BŁĄD: brak katalogu {args.root}")
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    inv = collect(root)
    print(to_json(inv) if args.format == "json" else render(inv, args), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
