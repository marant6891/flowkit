"""Podatności zależności bezpośrednich i przechodnich według bazy OSV.dev. Nie zapisuje plików, nie instaluje niczego.

Użycie:
  python osv_check.py <katalog-repo> [--dry-run] [--ecosystem npm|pypi|nuget|maven|go|rubygems|composer]
                      [--include-dev] [--offset N] [--limit N] [--format md|json]

Skrypt bierze przypięte wersje z zestawienia `inventory_versions.py`: zależności bezpośrednie z manifestów
i wszystkie pakiety z plików lock (zależności przechodnie). Wysyła do https://api.osv.dev tylko nazwy pakietów,
ekosystemy i wersje (bez kodu źródłowego). `--dry-run` pokazuje, co zostałoby wysłane, bez połączenia z siecią.
Zakres bez pliku lock (np. `>=2.0`) nie ma wersji do sprawdzenia: trafia do listy „nie sprawdzono”.

Każda podatność pochodzi z odpowiedzi OSV: identyfikator, aliasy (CVE), ważność, wersja z poprawką.

Kody wyjścia: 0 = brak podatności, 1 = znaleziono podatności, 2 = błędne argumenty, 3 = błąd sieci (NOT_RUN).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventory_versions as iv  # noqa: E402

API = "https://api.osv.dev/v1"
BATCH = 500
MAX_DETAILS = 400
TIMEOUT = 30
OSV_ECOSYSTEM = {"npm": "npm", "pypi": "PyPI", "nuget": "NuGet", "maven": "Maven", "go": "Go",
                 "rubygems": "RubyGems", "composer": "Packagist"}
SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 4}
SEVERITY_PL = {"CRITICAL": "Krytyczna", "HIGH": "Wysoka", "MODERATE": "Średnia", "MEDIUM": "Średnia", "LOW": "Niska",
               "UNKNOWN": "UNKNOWN"}


@dataclass
class Package:
    ecosystem: str
    name: str
    version: str
    kind: str  # bezpośrednia | przechodnia
    scope: str
    sources: list[str] = field(default_factory=list)
    origin: str = "repozytorium"  # repozytorium | zainstalowane (lokalne .venv, node_modules)


@dataclass
class Finding:
    id: str
    aliases: list[str]
    severity: str
    package: str
    version: str
    fixed: str
    kind: str
    scope: str
    ecosystem: str
    source: str
    summary: str
    origin: str = "repozytorium"


def clean_version(ecosystem: str, version: str) -> str:
    version = version.strip().lstrip("=").strip()
    if ecosystem in ("go", "composer") and re.match(r"^v\d", version):
        version = version[1:]
    return version.split("+incompatible")[0]


def concrete(version: str) -> bool:
    return bool(version) and not re.search(r"[\s$^~<>*|,\[\]()]|^latest$", version)


def is_dev(scope: str) -> bool:
    return scope.startswith(("dev", "group:dev", "extra:dev", "test", "androidTest")) or "Test" in scope


def collect_packages(inv: iv.Inventory, ecosystem: str | None, include_dev: bool,
                     drift: list[str] | None = None) -> tuple[list[Package], list[str]]:
    """Pakiety z przypiętą wersją (bezpośrednie i przechodnie) oraz lista bezpośrednich bez wersji.

    Wersje z repozytorium (manifesty, pliki lock) mają pierwszeństwo. Pakiety zainstalowane lokalnie (.venv,
    node_modules) uzupełniają tylko te, których repozytorium nie przypina; inna wersja trafia do `drift`.
    """
    packages: dict[tuple[str, str, str], Package] = {}
    unchecked: list[str] = []
    direct_names: dict[str, set[str]] = {}
    installed = set(inv.lock_base)
    for dep in inv.deps:
        if dep.ecosystem not in OSV_ECOSYSTEM or ecosystem not in (None, dep.ecosystem):
            continue
        if is_dev(dep.scope) and not include_dev:
            continue
        direct_names.setdefault(dep.ecosystem, set()).add(dep.name.lower())
        def in_locks(locks: set[str] | list[str]) -> bool:
            return any(dep.locked == inv.locks[lk].get(dep.name.lower(), inv.locks[lk].get(dep.name)) for lk in locks)

        repo_locks = [lk for lk in inv.locks if lk not in installed]
        if dep.spec and not dep.spec.startswith("==") and dep.locked and in_locks(installed) \
                and not in_locks(repo_locks):
            dep_origin = "zainstalowane"  # zakres z manifestu, wersja tylko z lokalnego środowiska
        else:
            dep_origin = "repozytorium"
        version = clean_version(dep.ecosystem, dep.locked)
        if not concrete(version):
            unchecked.append(f"{dep.ecosystem}:{dep.name} {dep.spec or '(bez wersji)'} ({dep.source})")
            continue
        kind = "przechodnia" if dep.scope == "indirect" else "bezpośrednia"
        key = (dep.ecosystem, dep.name.lower(), version)
        packages.setdefault(key, Package(dep.ecosystem, dep.name, version, kind, dep.scope,
                                         origin=dep_origin)).sources.append(dep.source)
    repo_names: dict[tuple[str, str], set[str]] = {}
    for p in packages.values():
        if p.origin == "repozytorium":
            repo_names.setdefault((p.ecosystem, norm(p.name)), set()).add(p.version)
    for lock in [lk for lk in inv.locks if lk not in installed]:
        eco = iv.lock_ecosystem(inv, lock)
        for name, raw in [*inv.locks[lock].items(), *inv.lock_extra.get(lock, [])]:
            repo_names.setdefault((eco, norm(name)), set()).add(clean_version(eco or "", raw))
    for lock, entries in sorted(inv.locks.items(), key=lambda item: item[0] in installed):
        eco = iv.lock_ecosystem(inv, lock)
        if eco not in OSV_ECOSYSTEM or ecosystem not in (None, eco):
            continue
        for name, raw in [*entries.items(), *inv.lock_extra.get(lock, [])]:
            version = clean_version(eco, raw)
            if not concrete(version):
                continue
            key = (eco, name.lower(), version)
            if key in packages:
                if lock not in packages[key].sources:
                    packages[key].sources.append(lock)
                continue
            if lock in installed:
                declared = repo_names.get((eco, norm(name)))
                if declared:
                    if drift is not None and version not in declared:
                        drift.append(f"{eco}:{name} {version} w {lock}, w repozytorium {', '.join(sorted(declared))}")
                    continue
            kind = "bezpośrednia" if name.lower() in direct_names.get(eco, set()) else "przechodnia"
            packages[key] = Package(eco, name, version, kind, "lock", [lock],
                                    "zainstalowane" if lock in installed else "repozytorium")
    return list(packages.values()), unchecked


def post_json(url: str, payload: dict) -> dict:
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "User-Agent": "flowkit-osv-check"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - stały adres https OSV
        return json.loads(response.read().decode("utf-8"))


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "flowkit-osv-check"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - stały adres https OSV
        return json.loads(response.read().decode("utf-8"))


def query(packages: list[Package]) -> list[list[str]]:
    """Identyfikatory podatności dla każdego pakietu (ta sama kolejność co `packages`)."""
    ids: list[list[str]] = []
    for start in range(0, len(packages), BATCH):
        chunk = packages[start:start + BATCH]
        payload = {"queries": [{"package": {"name": p.name, "ecosystem": OSV_ECOSYSTEM[p.ecosystem]},
                                "version": p.version} for p in chunk]}
        results = post_json(f"{API}/querybatch", payload).get("results", [])
        for result in results:
            ids.append([v["id"] for v in (result or {}).get("vulns") or []])
    return ids


def version_key(version: str) -> tuple:
    return tuple(int(part) if part.isdigit() else -1 for part in re.split(r"[.\-+]", version) if part)


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def fixed_for(vuln: dict, package: Package) -> str:
    fixed: list[str] = []
    for affected in vuln.get("affected") or []:
        info = affected.get("package") or {}
        if norm(info.get("name", "")) != norm(package.name):
            continue
        for rng in affected.get("ranges") or []:
            fixed += [e["fixed"] for e in rng.get("events") or [] if "fixed" in e]
    current = version_key(package.version)
    newer = sorted({f for f in fixed if version_key(f) > current}, key=version_key)
    if newer:
        return newer[0]
    return "brak poprawki" if not fixed else ", ".join(sorted(set(fixed), key=version_key))


def severity_of(vuln: dict) -> str:
    level = str((vuln.get("database_specific") or {}).get("severity") or "").upper()
    if level in SEVERITY_ORDER:
        return level
    for affected in vuln.get("affected") or []:
        level = str((affected.get("ecosystem_specific") or {}).get("severity") or "").upper()
        if level in SEVERITY_ORDER:
            return level
    return "UNKNOWN"


def findings_for(packages: list[Package], ids: list[list[str]], details: dict[str, dict]) -> list[Finding]:
    found: list[Finding] = []
    for package, vuln_ids in zip(packages, ids):
        for vuln_id in vuln_ids:
            vuln = details.get(vuln_id) or {"id": vuln_id}
            aliases = [a for a in vuln.get("aliases") or [] if a != vuln_id]
            summary = re.sub(r"\s+", " ", vuln.get("summary") or vuln.get("details") or "")[:120]
            found.append(Finding(vuln_id, aliases, severity_of(vuln), package.name, package.version,
                                 fixed_for(vuln, package) if vuln.get("affected") else "UNKNOWN", package.kind,
                                 package.scope, package.ecosystem, ", ".join(package.sources[:2]), summary,
                                 package.origin))
    # Ten sam błąd pod kilkoma identyfikatorami (GHSA i PYSEC/GO) dla tego samego pakietu: jeden wiersz.
    unique: dict[tuple, Finding] = {}
    for item in found:
        group = frozenset([item.id, *item.aliases])
        key = (item.ecosystem, item.package.lower(), item.version)
        duplicate = next((k for k in unique if k[:3] == key and k[3] & group), None)
        if duplicate is None:
            unique[(*key, group)] = item
        elif item.id.startswith("GHSA") and not unique[duplicate].id.startswith("GHSA"):
            unique[duplicate] = item
    return sorted(unique.values(), key=lambda f: (SEVERITY_ORDER.get(f.severity, 4), f.kind != "bezpośrednia",
                                                  f.package.lower()))


def fetch_details(vuln_ids: set[str]) -> dict[str, dict]:
    chosen = sorted(vuln_ids)[:MAX_DETAILS]

    def one(vuln_id: str) -> tuple[str, dict]:
        try:
            return vuln_id, get_json(f"{API}/vulns/{vuln_id}")
        except (urllib.error.URLError, TimeoutError, ValueError):
            return vuln_id, {}

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(pool.map(one, chosen))


def cell(value: str) -> str:
    return (value or "-").replace("|", "\\|")


def render(packages: list[Package], unchecked: list[str], found: list[Finding], args,
           drift: list[str] | None = None) -> str:
    out = ["# Podatności według OSV.dev", ""]
    counts: dict[str, list[int]] = {}
    for p in packages:
        row = counts.setdefault(p.ecosystem, [0, 0, 0])
        row[0 if p.kind == "bezpośrednia" else 1] += 1
        row[2] += p.origin == "zainstalowane"
    out += ["| Ekosystem | Sprawdzone bezpośrednie | Sprawdzone przechodnie | W tym tylko z lokalnego środowiska |",
            "|---|---|---|---|"]
    out += [f"| {eco} | {d} | {t} | {i} |" for eco, (d, t, i) in sorted(counts.items())] or ["| - | 0 | 0 | 0 |"]
    by_level: dict[str, int] = {}
    for f in found:
        by_level[SEVERITY_PL[f.severity]] = by_level.get(SEVERITY_PL[f.severity], 0) + 1
    levels = ", ".join(f"{k}: {v}" for k, v in by_level.items()) or "brak"
    out += ["", f"Podatności: {len(found)} ({levels}). Pakiety bez przypiętej wersji (nie sprawdzono): {len(unchecked)}."]
    if args.dry_run:
        out += ["", "Tryb --dry-run: nic nie wysłano. Zapytanie objęłoby pakiety z tabeli powyżej."]
    page = found[args.offset:args.offset + args.limit]
    if page:
        out += ["", "| ID | Aliasy | Ważność | Pakiet | Wersja | Poprawka w | Typ | Pochodzenie | Ekosystem | Źródło | Opis |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        out += [f"| {cell(f.id)} | {cell(', '.join(f.aliases[:3]))} | {SEVERITY_PL[f.severity]} | {cell(f.package)} | "
                f"{cell(f.version)} | {cell(f.fixed)} | {f.kind} | {f.origin} | {f.ecosystem} | {cell(f.source)} | "
                f"{cell(f.summary)} |" for f in page]
        if args.offset + args.limit < len(found):
            out.append(f"\nPokazano {args.offset + 1}-{args.offset + len(page)} z {len(found)}. "
                       f"Dalej: --offset {args.offset + args.limit}")
    if drift:
        out += ["", f"## Lokalne środowisko różni się od repozytorium ({len(drift)})", "",
                "Te wersje sprawdzono według repozytorium; lokalnie zainstalowane są inne:", ""]
        out += [f"- {d}" for d in drift[:30]]
        if len(drift) > 30:
            out.append(f"- … i {len(drift) - 30} więcej")
    if unchecked:
        out += ["", "## Nie sprawdzono (brak przypiętej wersji)", ""]
        out += [f"- {u}" for u in unchecked[:40]]
        if len(unchecked) > 40:
            out.append(f"- … i {len(unchecked) - 40} więcej")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Podatności zależności według OSV.dev (bez instalowania).")
    parser.add_argument("root")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ecosystem", choices=list(OSV_ECOSYSTEM))
    parser.add_argument("--include-dev", action="store_true", help="także zależności deweloperskie z manifestów")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--format", default="md", choices=["md", "json"])
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"BŁĄD: brak katalogu {args.root}")
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    drift: list[str] = []
    packages, unchecked = collect_packages(iv.collect(root), args.ecosystem, args.include_dev, drift)
    found: list[Finding] = []
    if not args.dry_run and packages:
        try:
            ids = query(packages)
            details = fetch_details({i for group in ids for i in group})
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
            print(f"BŁĄD SIECI: OSV.dev niedostępne ({error}) (status: NOT_RUN)")
            return 3
        found = findings_for(packages, ids, details)
    if args.format == "json":
        print(json.dumps({"packages": [asdict(p) for p in packages], "unchecked": unchecked, "drift": drift,
                          "findings": [asdict(f) for f in found]}, ensure_ascii=False, indent=1))
    else:
        print(render(packages, unchecked, found, args, drift), end="")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
