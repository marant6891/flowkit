"""Przygotowuje i ocenia scenariusze całej ścieżki PT/PRD z tests/evals/documents.yaml (bez API).

Użycie:
  python scripts/grade_documents.py list
  python scripts/grade_documents.py prepare <id-scenariusza> <pusty-katalog>
  python scripts/grade_documents.py grade <id-scenariusza> <katalog>

prepare tworzy materiały i wypisuje polecenie dla skilla. grade ocenia pliki, które skill zostawił w katalogu.
Obok katalogu powstaje <katalog>.stan.json: skróty plików wejściowych i model makiety sprzed poprawki.
Kody wyjścia: 0 = zaliczono, 1 = niezaliczono, 2 = błędne użycie, 3 = brak biblioteki lub przeglądarki.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "evals" / "documents.yaml"
MATERIALS = ROOT / "tests" / "evals" / "documents"
sys.path[:0] = [str(ROOT / "skills" / "flowkit-client-pt-prd-writer" / "scripts"), str(ROOT / "runtime")]


class MissingTool(RuntimeError):
    """Brakuje biblioteki lub przeglądarki: to problem środowiska, nie jakości wyniku."""


def load_cases() -> dict[str, dict]:
    return {case["id"]: case for case in yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_file(workspace: Path) -> Path:
    return workspace.with_name(workspace.name + ".stan.json")


def build_review(source: Path, target: Path) -> None:
    """Dokument Word z komentarzami klienta; każdy komentarz obejmuje dokładnie wskazany fragment."""
    try:
        import docx
    except ImportError as error:
        raise MissingTool("brak python-docx") from error
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    document, runs = docx.Document(), {}
    for kind, text in data["paragraphs"]:
        if kind == "heading":
            document.add_heading(text, 1)
            continue
        paragraph, marked = document.add_paragraph(), next(
            (c["fragment"] for c in data["comments"] if c["fragment"] in text), None)
        if marked is None:
            paragraph.add_run(text)
            continue
        before, after = text.split(marked, 1)
        paragraph.add_run(before)
        runs[marked] = paragraph.add_run(marked)
        paragraph.add_run(after)
    for comment in data["comments"]:
        document.add_comment([runs[comment["fragment"]]], comment["text"], author=comment["author"], initials="KT")
    document.save(target)


def build_diagrams(case: dict, workspace: Path) -> None:
    """Stan przed poprawką: gotowy rysunek osadzony w dokumencie."""
    from export_diagram import export_all
    from generate_diagram import generate
    from insert_diagrams import insert_markdown, load_models

    place = case["diagrams"]
    out, document = workspace / place["out"], workspace / place["document"]
    for model in sorted((workspace / place["models"]).glob("*.yaml")):
        errors = generate(model, out, "working", None)
        if errors:
            raise ValueError(f"{model.name}: {'; '.join(errors)}")
    export_all(sorted(out.glob("*.svg")))
    if not list(out.glob("*.png")):
        raise MissingTool("brak przeglądarki do zapisu PNG (Playwright)")
    insert_markdown(document, out, document, load_models(out))


def prepare(case: dict, workspace: Path) -> None:
    if workspace.exists() and any(workspace.iterdir()):
        raise ValueError(f"katalog {workspace} nie jest pusty")
    for name, source in case["files"].items():
        target = workspace / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.suffix == ".docx" and source.endswith(".yaml"):
            build_review(MATERIALS / source, target)
        else:
            shutil.copyfile(MATERIALS / source, target)
    if case.get("diagrams"):
        build_diagrams(case, workspace)
    state = {"case": case["id"], "files": {name: digest(workspace / name) for name in case["files"]}, "models": {}}
    if case.get("diagrams"):
        for path in sorted((workspace / case["diagrams"]["models"]).glob("*.yaml")):
            state["models"][path.name] = path.read_text(encoding="utf-8")
    state_file(workspace).write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def document_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        import docx_review  # tekst po przyjęciu śledzonych zmian, bez komentarzy
        return "\n".join(docx_review.text_of(p) for p in docx_review.Review(path).paragraphs)
    # Ścieżki obrazków nie są treścią dokumentu, tekst alternatywny jest.
    return re.sub(r"(!\[[^\]]*\])\([^)]*\)", r"\1", path.read_text(encoding="utf-8"))


def embedded_images(path: Path) -> set[str]:
    if path.suffix.lower() == ".docx":
        with zipfile.ZipFile(path) as archive:
            return {hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()
                    if n.startswith("word/media/")}
    links = re.findall(r"!\[[^\]]*\]\(<?([^)>]+)>?\)", path.read_text(encoding="utf-8"))
    return {digest(path.parent / link) for link in links if (path.parent / link).is_file()}


def mockup_models(workspace: Path) -> list[Path]:
    """Modele makiet; źródłowy ma pierwszeństwo przed kopią leżącą obok SVG."""
    from diagram_core import MOCKUP_TYPES, ModelError, load_model

    found: dict[str, Path] = {}
    for path in sorted([*workspace.rglob("*.yaml"), *workspace.rglob("*.yml")]):
        try:
            model = load_model(path)
        except (ModelError, yaml.YAMLError, OSError, UnicodeDecodeError):
            continue
        if model.get("type") not in MOCKUP_TYPES:
            continue
        name = str(model.get("id"))
        if name not in found or found[name].with_suffix(".svg").exists():
            found[name] = path
    return list(found.values())


def grade_mockup(expected: dict, workspace: Path, document: Path, text: str, old: dict[str, str]) -> list[str]:
    from diagram_core import model_changes, screen_image
    from generate_diagram import base_name
    from validate_diagram import check_against_document, stale_files, validate_one

    problems, nodes, images = [], [], embedded_images(document)
    paths = mockup_models(workspace)
    if not paths:
        return ["makieta: brak modelu YAML typu screen-mockup"]
    for path in paths:
        model, errors, warnings = validate_one(path, None, "working")
        problems += [f"makieta {path.name}: {e}" for e in errors]
        problems += [f"makieta {path.name}: {w}" for w in warnings if "zasłania" in w]
        if model is None:
            continue
        nodes += model.get("nodes") or []
        # Tryb final: wersja dla klienta nie ma oznaczeń SRC, więc nie wymagamy ich w dokumencie.
        problems += [f"makieta {path.name}: {e}" for e in check_against_document(model, text, "final")]
        if expected.get("screenshot") and screen_image(model) is None:
            problems.append(f"makieta {path.name}: narysowana bez dostarczonego zrzutu ekranu")
        svgs = sorted(workspace.rglob(f"{base_name(model)}.svg"))
        if not svgs:
            problems.append(f"makieta {path.name}: brak pliku SVG")
            continue
        checked = [(svg, stale_files(model, svg)) for svg in svgs]
        svg, stale = next(((s, e) for s, e in checked if not e), checked[0])
        problems += [f"makieta {path.name}: {e}" for e in stale]
        png = svg.with_suffix(".png")
        if not png.exists():
            problems.append(f"makieta {path.name}: brak pliku PNG")
        elif not images & {digest(png), digest(svg)}:  # DOCX osadza PNG, Markdown może wskazywać SVG
            problems.append(f"makieta {path.name}: dokument nie zawiera aktualnego rysunku {svg.stem}")
        if path.name in old and expected.get("allowed_changes"):
            before = yaml.safe_load(old[path.name])["diagram"]
            after = yaml.safe_load(path.read_text(encoding="utf-8"))["diagram"]
            for change in model_changes(before, after):
                if not any(re.match(rf"(?:{p})(?:[:\s]|$)", change) for p in expected["allowed_changes"]):
                    problems.append(f"makieta {path.name}: zmiana, o którą nikt nie prosił: {change}")
    for name in old:
        if name not in {p.name for p in paths}:
            problems.append(f"makieta: zniknął model {name}")
    for element in expected.get("elements", []):
        if not any(re.search(element["label"], str(n.get("label"))) and n.get("type") == element["type"]
                   and n.get("status", "existing") == element["status"] for n in nodes):
            problems.append(f"makieta: brak elementu {element['label']} ({element['type']}, {element['status']})")
    marked = [n for n in nodes if n.get("status", "existing") != "existing"
              and not any(re.search(p, str(n.get("label"))) for p in expected.get("optional", []))]
    if len(marked) > len(expected.get("elements", [])):
        problems.append(f"makieta: więcej zmian niż w materiałach: {', '.join(str(n.get('label')) for n in marked)}")
    return problems


def grade_comments(expected: dict, document: Path) -> list[str]:
    import docx_review

    review = docx_review.Review(document)
    problems = []
    if len(review.threads) != expected["threads"]:
        problems.append(f"komentarze: {len(review.threads)} wątków, powinno być {expected['threads']}")
    if not review.changes():
        problems.append("komentarze: poprawka nie jest zapisana jako śledzona zmiana")
    for thread in review.threads:
        reply = "\n".join(r["text"] for r in thread["replies"])
        if not reply.strip():
            problems.append(f"{thread['id']}: brak odpowiedzi w wątku")
            continue
        wanted = expected.get("replies", {}).get(thread["id"])
        if wanted and not re.search(wanted, reply):
            problems.append(f"{thread['id']}: odpowiedź nie zawiera wzorca {wanted}")
        promised = expected.get("no_promise", {}).get(thread["id"])
        if promised and re.search(promised, reply):
            problems.append(f"{thread['id']}: odpowiedź obiecuje nowy zakres bez decyzji użytkownika")
    return problems


def grade(case: dict, workspace: Path) -> list[str]:
    path = state_file(workspace)
    if not path.is_file():
        raise ValueError(f"brak {path.name}: przygotuj katalog poleceniem prepare")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state["case"] != case["id"]:
        raise ValueError(f"katalog przygotowano dla scenariusza {state['case']}")
    # Model makiety i dokument do poprawki wolno zmienić; pozostałe materiały mają zostać nietknięte.
    editable = {case["document"]} | {n for n in case["files"] if Path(n).name in state["models"]}
    problems = [f"materiał wejściowy zmieniony lub usunięty: {name}" for name, value in state["files"].items()
                if name not in editable and (not (workspace / name).is_file() or digest(workspace / name) != value)]
    document = workspace / case["document"]
    if not document.is_file():
        return [*problems, f"brak pliku wyniku: {case['document']}"]
    try:
        text = document_text(document)
    except (ValueError, zipfile.BadZipFile, KeyError) as error:
        return [*problems, f"nie można odczytać {case['document']}: {error}"]
    problems += [f"dokument: brak wzorca {p}" for p in case["must_contain"] if not re.search(p, text)]
    problems += [f"dokument: niedozwolona treść {p}" for p in case["must_not_contain"] if re.search(p, text)]
    if case.get("client_version"):
        from check_client_version import find_issues
        problems += [f"wersja dla klienta: {issue}" for issue in find_issues(document, "client")]
    if case.get("mockup"):
        problems += grade_mockup(case["mockup"], workspace, document, text, state["models"])
    if case.get("comments"):
        problems += grade_comments(case["comments"], document)
    return problems


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("list", "prepare", "grade"))
    parser.add_argument("case", nargs="?")
    parser.add_argument("workspace", nargs="?", type=Path)
    args = parser.parse_args()
    cases = load_cases()
    if args.action == "list":
        print("\n".join(cases))
        return 0
    if args.case not in cases or args.workspace is None:
        print(f"Podaj scenariusz i katalog. Scenariusze: {', '.join(cases)}")
        return 2
    case, workspace = cases[args.case], args.workspace.resolve()
    try:
        if args.action == "prepare":
            prepare(case, workspace)
            print(f"Katalog: {workspace}\nPolecenie dla skilla:\n{case['prompt']}")
            return 0
        problems = grade(case, workspace)
    except (MissingTool, ImportError) as error:
        print(f"BRAK NARZĘDZIA: {error}")
        return 3
    except ValueError as error:
        print(f"BŁĄD: {error}")
        return 2
    for problem in problems:
        print(f"NIEZALICZONO: {problem}")
    if not problems:
        print("ZALICZONO")
    print("Do oceny przez człowieka:")
    for question in case.get("review", []):
        print(f"- {question}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
