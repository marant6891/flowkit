"""Kontrola UPDATE. Bez --plan wypisuje różnice do recenzji, nigdy nie zapisuje dokumentu."""
import argparse
import hashlib
import json
import re
import sys
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blocks(path):
    """Zachowaj kolejność i duplikaty. Osobno porównaj wiersze tabel i pozostałe części Worda."""
    if path.suffix.lower() == ".md":
        content = path.read_bytes()
        if not content.strip():
            raise ValueError("pusta treść Markdown")
        return [("line", digest(line)) for line in content.splitlines(keepends=True)]
    if path.suffix.lower() not in {".docx", ".dotx"}:
        raise ValueError("obsługiwane formaty: MD, DOCX, DOTX")
    from lxml import etree

    result = []
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("powtórzona część pakietu")
        main = "word/document.xml"
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        try:
            root = etree.fromstring(archive.read(main), parser)
        except etree.XMLSyntaxError as exc:
            raise ValueError("nieprawidłowy XML dokumentu") from exc
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        body = root.find(ns + "body")
        if body is None:
            raise ValueError("brak treści Word")

        def emit(node):
            result.append((etree.QName(node).localname, digest(etree.tostring(node))))

        if not any(t.text and t.text.strip() for t in body.iter(ns + "t")):
            raise ValueError("pusta treść Word")
        for child in list(body):
            if child.tag == ns + "tbl":
                rows = child.findall(ns + "tr")
                for row in rows:
                    child.replace(row, etree.Element(ns + "tr"))
                emit(child)
                for row in rows:
                    emit(row)
            else:
                emit(child)
            body.remove(child)
        emit(root)
        for name in sorted(names):
            if name != main and not name.endswith("/"):
                result.append((name, digest(archive.read(name))))
    return result


def compare(before, after):
    if before.samefile(after) or before.suffix.lower() != after.suffix.lower():
        raise ValueError("podaj dwa różne pliki tego samego formatu")
    old, new = blocks(before), blocks(after)
    if not old or not new:
        raise ValueError("pusty plik")
    changes = []
    for op, i, end, j, stop in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for offset, (a, b) in enumerate(zip_longest(old[i:end], new[j:stop])):
            changes.append({
                "op": "MODIFY" if a and b else "REMOVE" if a else "ADD",
                "before": [i + offset + 1, *a] if a else None,
                "after": [j + offset + 1, *b] if b else None,
            })
    return {"baseline": digest(before.read_bytes()), "changes": changes}


def verify(report, plan):
    if not isinstance(plan, dict) or plan.get("baseline") != report["baseline"]:
        raise ValueError("niezgodna wersja bazowa")
    expected = []
    if not isinstance(plan.get("changes"), list):
        raise ValueError("brak listy changes")
    for item in plan["changes"]:
        if not isinstance(item, dict):
            raise ValueError("nieprawidłowa zmiana")
        change = item.copy()
        source = change.pop("source", None)
        reason = change.pop("reason", None)
        if not isinstance(source, str) or not re.fullmatch(r"SRC-\d{3}", source):
            raise ValueError("wymagane źródło SRC-NNN")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("wymagane uzasadnienie zmiany")
        expected.append(change)
    if expected != report["changes"]:
        raise ValueError("różnice poza planem lub brak planowanej zmiany")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    try:
        report = compare(args.baseline, args.candidate)
        print(json.dumps(report, indent=2))
        if args.plan is None:
            print("REVIEW: porównaj z zakresem, brak weryfikacji planu", file=sys.stderr)
            return 4
        verify(report, json.loads(args.plan.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, ImportError, KeyError, BadZipFile, RuntimeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: zmiany zgodne z planem ({len(report['changes'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
