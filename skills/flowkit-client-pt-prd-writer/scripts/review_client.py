"""REVIEW CLIENT: arkusz oceny analityka i recenzja w osobnym katalogu."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import BadZipFile

import check_pt_quality as quality
from check_client_version import find_issues
from source_check import find_column, is_empty

REF = re.compile(r"\b(?:US-\d+(?:/S\d+)?|TEST-\d+)\b")
ACCEPTANCE = "/ODBIÓR"
INTERNAL = re.compile(r"\b(?:SRC|OPEN|ASSUMPTION|Q)-\d+|PROPOSED|APPROVED|CONFLICT|SUPERSEDED|DO POTWIERDZENIA", re.I)



def acceptance_check(definition):
    """Opis odbioru założenia z kolumny „Jak sprawdzimy…”. Same numery testów to odwołania, nie opis."""
    index = find_column(definition.table, "jak sprawdzimy") if definition.table is not None else None
    if index is None or index >= len(definition.cells):
        return ""
    text = quality.clean(definition.cells[index])
    return "" if is_empty(text) or not re.search(r"[^\W\d_]{2,}", REF.sub("", text)) else text


def inventory(path):
    elements, _ = quality.read_elements(path)
    evidence, rows = {}, {}
    story = None
    for e in elements:
        if isinstance(e, quality.Para):
            match = quality.LEADING_ID.match(e.text)
            if match and match.group(1) == "US":
                story = f"US-{match.group(2)}"
            elif e.level:
                story = None
        elif story and any(quality.GIVEN.search(h) for h in e.header):
            for _, cells in e.rows:
                match = re.match(r"(S\d+)\b", quality.clean(cells[0])) if cells else None
                if match:
                    key = f"{story}/{match.group(1)}"
                    if key in evidence:
                        raise ValueError(f"powtórzony scenariusz {key}")
                    evidence[key] = " | ".join(cells)
    for d in quality.collect_definitions(elements):
        if d.ident.startswith(("TEST-", "US-")):
            evidence[d.ident] = d.text
        if d.ident.startswith(("FR-", "NFR-", "Z-")):
            if d.ident in rows:
                raise ValueError(f"powtórzony identyfikator {d.ident}")
            links = sorted(set(REF.findall(d.text)))
            check = acceptance_check(d) if d.ident.startswith("Z-") else ""
            if check:
                evidence[d.ident + ACCEPTANCE] = check
                links.append(d.ident + ACCEPTANCE)
            rows[d.ident] = {"text": d.text, "links": links, "result": "", "reason": ""}
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "reviews": rows,
            "evidence": evidence, "findings": [], "questions": []}


def required(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("brak treści oceny, uwagi lub pytania")
    return text.strip()


def validate(current, review):
    if not isinstance(review, dict) or review.get("sha256") != current["sha256"]:
        raise ValueError("inna wersja dokumentu")
    rows = review.get("reviews")
    if not isinstance(rows, dict) or rows.keys() != current["reviews"].keys():
        raise ValueError("niepełna lista FR, NFR lub Z")
    if review.get("evidence") != current["evidence"]:
        raise ValueError("zmieniona treść testów lub scenariuszy")
    for ident, original in current["reviews"].items():
        row = rows[ident]
        if not isinstance(row, dict) or row.get("text") != original["text"]:
            raise ValueError(f"{ident}: zmieniona treść")
        if row.get("result") not in ("OK", "GAP", "CONFLICT", "OPEN"):
            raise ValueError(f"{ident}: brak oceny semantycznej")
        required(row.get("reason"))
        links = row.get("links")
        if not isinstance(links, list) or not all(isinstance(link, str) for link in links):
            raise ValueError(f"{ident}: nieprawidłowe odwołania")
        if not set(original["links"]).issubset(links):
            raise ValueError(f"{ident}: pominięte odwołanie")
        if row["result"] == "OK" and (not links or set(links) - current["evidence"].keys()
                                      or not any("/S" in link or link.startswith("TEST-") or link == ident + ACCEPTANCE
                                                 for link in links)):
            raise ValueError(f"{ident}: brak rozpoznanego testu lub scenariusza")
    for key in ("findings", "questions"):
        if not isinstance(review.get(key), list):
            raise ValueError(f"brak listy {key}")
    for item in review["findings"]:
        if not isinstance(item, dict) or item.get("severity") not in ("BLOCKER", "NOTE"):
            raise ValueError("wymagana ważność BLOCKER lub NOTE")
        required(item.get("anchor"))
        required(item.get("comment"))
    for question in review["questions"]:
        if INTERNAL.search(required(question)) or len(question.splitlines()) != 1:
            raise ValueError("pytanie zawiera oznaczenie wewnętrzne lub podział wiersza")


def annotate(path, findings):
    from docx import Document
    doc = Document(path)
    if findings and not hasattr(doc, "add_comment"):
        raise ValueError("komentarze wymagają python-docx >= 1.2")
    paragraphs = list(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.extend(cell.paragraphs)
    for item in findings:
        matches = {p._p: p for p in paragraphs if p.text.strip() == item["anchor"].strip()}
        if len(matches) != 1:
            raise ValueError("kotwica komentarza musi wskazywać jeden pełny akapit lub tekst komórki")
        runs = [r for r in next(iter(matches.values())).runs if r.text.strip()]
        if not runs:
            raise ValueError("nie można przypisać komentarza do treści pola")
        doc.add_comment(runs, item["comment"], author="Recenzja PT", initials="PT")
    return doc


def publish(path, register, review, output, *, questions_heading=None, no_assumptions=False):
    current = inventory(path)
    validate(current, review)
    errors, warnings, summary = quality.check_document(path, "client", register)
    issues = find_issues(path, "client", questions_heading, not no_assumptions)
    rows = review["reviews"]
    blocked = (not rows or errors or issues or any(w.startswith("[INCOMPLETE]") for w in warnings)
               or any(r["result"] != "OK" for r in rows.values()) or review["questions"]
               or any(f["severity"] == "BLOCKER" for f in review["findings"]))
    verdict = "WSTRZYMAJ AKCEPTACJĘ" if blocked else "DO KOŃCOWEJ WERYFIKACJI"
    lines = ["# Recenzja PT/PRD", "", verdict, "", f"SHA-256: {current['sha256']}", *summary,
             "", "## Kontrola automatyczna", *[f"- {s}" for s in errors + warnings + issues],
             "", "## Ocena wymagań i założeń"]
    if not rows:
        lines.append("Brak rozpoznanych ID. Wymagana ręczna kontrola treści.")
    for ident, row in rows.items():
        lines.append(f"- {ident} ({row['result']}, {', '.join(row['links']) or 'bez testu'}): {row['reason']}")
    lines.extend(["", "## Ustalenia"])
    for item in review["findings"]:
        lines.append(f"- {item['severity']} · {item['anchor']} | {item['comment']}")
    lines.extend(["", "Oddzielnie sprawdź język, rysunki, układ i oryginalne materiały źródłowe."])
    doc = annotate(path, review["findings"]) if path.suffix.lower() == ".docx" else None
    output.mkdir(exist_ok=False)
    if doc is not None:
        doc.save(output / "recenzja.docx")
    (output / "raport.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    questions = [f"{i}. {q}" for i, q in enumerate(review["questions"], 1)]
    (output / "pytania.md").write_text("# Pytania przed akceptacją\n\n" + "\n\n".join(questions) + "\n",
                                       encoding="utf-8")
    print(verdict)
    return 4 if blocked else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("--register", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--questions-heading")
    parser.add_argument("--no-assumptions", action="store_true")
    args = parser.parse_args()
    if args.document.suffix.lower() not in (".docx", ".md"):
        parser.error("podaj DOCX lub MD")
    try:
        if not args.review:
            sheet = inventory(args.document)
            args.output.mkdir(exist_ok=False)
            (args.output / "ocena.json").write_text(json.dumps(sheet, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Do oceny: {len(sheet['reviews'])} pozycji")
            return 0
        review = json.loads(args.review.read_text(encoding="utf-8-sig"))
        return publish(args.document, args.register, review, args.output,
                       questions_heading=args.questions_heading, no_assumptions=args.no_assumptions)
    except (OSError, ValueError, ImportError, BadZipFile, KeyError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
