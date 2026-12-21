"""Sprawdza, czy dokument dla klienta nie zawiera dopisków roboczych.

Użycie:
  python check_client_version.py dokument.docx|dokument.md [--mode client|final] [--questions-heading TEKST]
                                 [--no-assumptions]

Tryb `client` (wersja dla klienta): w treści dokumentu nie ma oznaczeń źródeł (SRC-NNN, plik:linia,
kolumna „Źródło”), identyfikatorów roboczych (ASSUMPTION, OPEN, Q, REC), sformułowań „DO POTWIERDZENIA”,
„Brak danych”, „Nie analizowano”, interpretacji ani placeholderów. Wątpliwości są wyłącznie w sekcji
końcowej („Kwestie do wyjaśnienia”) jako K-01, K-02…; każde odwołanie (K-NN) w treści ma tam swój punkt.
Gdy są kwestie, dokument ma rozdział „Założenia realizacji”, a każda kwestia K-NN ma w nim założenie Z-NN
(albo wpis „Nie wpływa na realizację”). Rezygnacja na prośbę użytkownika: --no-assumptions.
Tryb `final` (dokument końcowy bez dopisków): te same zakazy w całym dokumencie, bez odwołań K-NN.
W obu trybach: gdy dokument ma założenia Z-01, Z-02…, ma też klauzulę, że akceptacja dokumentu w całości
zatwierdza założenia do realizacji; założenie jest zdaniem oznajmującym, a każde odwołanie Z-NN ma swój punkt.

Kody wyjścia: 0 = dokument czysty, 1 = znaleziono dopiski, 3 = brak python-docx dla pliku .docx.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

QUESTION_HEADINGS = ("kwestie do wyjaśnienia", "tematy do wyjaśnienia", "otwarte kwestie", "pytania otwarte",
                     "kwestie otwarte")
WORKING_MARKERS = (
    (re.compile(r"\bSRC-\d+"), "oznaczenie źródła"),
    (re.compile(r"\bASSUMPTION-\d+"), "identyfikator założenia"),
    (re.compile(r"\bOPEN-\d+"), "identyfikator tematu otwartego"),
    (re.compile(r"\bQ-\d{3}\b"), "identyfikator pytania"),
    (re.compile(r"\bREC-\d+"), "identyfikator rekomendacji"),
    (re.compile(r"DO POTWIERDZENIA", re.I), "„DO POTWIERDZENIA”"),
    (re.compile(r"\bNie analizowano\b", re.I), "„Nie analizowano”"),
    (re.compile(r"\bBrak danych\b", re.I), "„Brak danych”"),
    (re.compile(r"\(interpretacja|\bInterpretacja:", re.I), "oznaczenie interpretacji"),
    (re.compile(r"\bTBD\b"), "„TBD”"),
    (re.compile(r"[\w./\\-]+\.(?:cs|py|java|kt|ts|tsx|js|sql|xml|json|ya?ml|config|properties|go|rb|php):\d+"),
     "odwołanie plik:linia"),
    (re.compile(r"\[(?:WPISZ[^\]]*|[A-ZĄĆĘŁŃÓŚŹŻ][A-ZĄĆĘŁŃÓŚŹŻ /_-]{2,}|\.\.\.)\](?!\()"), "placeholder szablonu"),
    (re.compile(r"<!--"), "komentarz"),
)
SOURCE_HEADER = re.compile(r"^\s*źródł[oa]\s*$", re.I)
# Elementy kodu, które w dokumencie dla klienta zastępuje nazwa biznesowa (szczegóły: rejestr pochodzenia).
CODE_EXTENSIONS = r"(?:py|cs|java|kt|ts|tsx|js|jsx|vue|sql|html?|css|scss|xml|ya?ml|json|config|properties|go|rb|php)"
CODE_MARKERS = (
    (re.compile(rf"(?<![\w/])(?:[\w.-]+/)*[\w-]+(?:\.[\w-]+)*\.{CODE_EXTENSIONS}\b"), "plik lub biblioteka kodu"),
    (re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b"), "identyfikator kodu"),
    (re.compile(r"\b[A-Za-z_][\w.]*\(\)"), "wywołanie funkcji"),
    (re.compile(r"(?<![\w@/.-])[a-z]{2,}(?:\.[a-z]{2,})+(?![\w/-])"), "klucz konfiguracji lub uprawnienia"),
    (re.compile(r"(?<![\w/.:-])/[a-z][\w-]*(?:/[\w<>{}.-]+)*/?(?![\w/])"), "adres strony lub endpointu"),
)
# Domeny i skróty, które nie są kluczami (np. „np.pl” nie wystąpi, ale „firma.pl” tak).
NOT_KEYS = re.compile(r"\.(?:pl|com|eu|org|net|io|gov|edu|info|biz|de|uk)$|^(?:np|tj|ok|tzw|ul|godz)\.", re.I)
# Sekcje, w których elementy techniczne (endpointy, pola kontraktu, encje) są treścią dokumentu.
TECHNICAL_SECTIONS = re.compile(r"\bAPI\b|integracj|swagger|kontrakt|model danych|migracj", re.I)
QUESTION_REF = re.compile(r"\bK-\d{2,3}\b")
QUESTION_ITEM = re.compile(r"^\W*(K-\d{2,3})\b")
ASSUMPTION_HEADING = re.compile(r"założenia (?:do )?realizacji", re.I)
ASSUMPTION_REF = re.compile(r"\bZ-\d{2,3}\b")
ASSUMPTION_ITEM = re.compile(r"^\W*(Z-\d{2,3})\b\W*(.*)$")
EXCLUSION_CLAUSE = re.compile(r"akceptacj\w*\s+nie\s+obejmuje\b", re.I)
ACCEPTANCE_CLAUSE = re.compile(r"akceptacj\w*\b.{0,80}\bw całości|w całości\b.{0,80}\bakceptacj", re.I | re.S)


class Block:
    def __init__(self, where: str, text: str, heading: int = 0, cells: list[str] | None = None) -> None:
        self.where, self.text, self.heading, self.cells = where, text, heading, cells or []


def markdown_blocks(path: Path) -> list[Block]:
    blocks, fenced = [], False
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or not line.strip():
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)", line)
        stripped = line.strip()
        if stripped.startswith("|"):
            if re.fullmatch(r"[|:\-\s]+", stripped):
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", stripped.strip("|"))]
            blocks.append(Block(f"wiersz {number}", stripped, cells=cells))
        else:
            blocks.append(Block(f"wiersz {number}", heading.group(2) if heading else line,
                                len(heading.group(1)) if heading else 0))
    return blocks


def docx_blocks(path: Path) -> list[Block]:
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from docx_support import open_document

    doc = open_document(path)
    blocks, paragraph_no, table_no = [], 0, 0
    for element in doc.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph_no += 1
            paragraph = Paragraph(element, doc)
            if not paragraph.text.strip():
                continue
            style = (paragraph.style.name if paragraph.style is not None else "") or ""
            level = re.search(r"(?:heading|nag\w*)\s*(\d)", style, re.I)
            blocks.append(Block(f"akapit {paragraph_no}", paragraph.text, int(level.group(1)) if level else int(style.lower() == "title")))
        elif tag == "tbl":
            table_no += 1
            for row_no, row in enumerate(Table(element, doc).rows, 1):
                cells = [cell.text.strip() for cell in row.cells]
                blocks.append(Block(f"tabela {table_no}, wiersz {row_no}", " | ".join(cells), cells=cells))
    return blocks


def looks_like_code(text: str) -> bool:
    """Wiersz przykładu komunikatu (JSON, XML) albo bloku kodu w dokumencie DOCX."""
    stripped = text.strip()
    return bool(re.match(r'^[{}\[\]"<]', stripped)) or '": ' in stripped


def code_issues(blocks: list[Block]) -> list[str]:
    """Elementy kodu poza sekcjami technicznymi (API, integracje, model danych)."""
    issues, stack = [], []
    for block in blocks:
        if block.heading:
            while stack and stack[-1][0] >= block.heading:
                stack.pop()
            stack.append((block.heading, block.text))
        if any(TECHNICAL_SECTIONS.search(text) for _, text in stack) or looks_like_code(block.text):
            continue
        for pattern, label in CODE_MARKERS:
            for match in pattern.finditer(block.text):
                token = match.group(0)
                if label.startswith("klucz") and NOT_KEYS.search(token):
                    continue
                if any(f"„{token}”" in issue and issue.startswith(f"{block.where}:") for issue in issues):
                    continue  # ścieżka pliku zawiera też identyfikator: jedno zgłoszenie na element
                start, end = match.span()
                if any(other.start() <= start and end <= other.end() and other.span() != match.span()
                       for p, _ in CODE_MARKERS for other in p.finditer(block.text)):
                    continue  # część dłuższego elementu (np. nazwa modułu w ścieżce pliku)
                issues.append(f"{block.where}: {label} „{token}” w treści dla klienta "
                              "(użyj nazwy biznesowej; szczegóły w rejestrze pochodzenia)")
    return issues


def split_questions(blocks: list[Block], heading_text: str | None) -> tuple[list[Block], list[Block]]:
    """Zwraca (treść dokumentu, sekcja wątpliwości)."""
    wanted = [heading_text.casefold()] if heading_text else list(QUESTION_HEADINGS)
    start = next((i for i, b in enumerate(blocks) if b.heading and any(w in b.text.casefold() for w in wanted)), None)
    if start is None:
        return blocks, []
    level = blocks[start].heading
    end = next((i for i in range(start + 1, len(blocks)) if 0 < blocks[i].heading <= level), len(blocks))
    return blocks[:start] + blocks[end:], blocks[start:end]


SUMMARY_HEADING = re.compile(r"streszczenie|executive summary|podsumowanie zarządcze", re.I)
SUMMARY_FORBIDDEN = [
    (QUESTION_REF, "odwołanie do kwestii"),
    (ASSUMPTION_REF, "odwołanie do założenia"),
    (re.compile(r"\bdo ustalenia\b", re.I), "luka"),
    (re.compile(r"\bkwesti\w*\s+(?:wymagaj\w*\s+decyzji|do\s+wyjaśnienia|otwart\w*)", re.I), "zdanie o kwestiach"),
]


def front_issues(blocks: list[Block]) -> list[str]:
    """Metryczka i streszczenie zarządcze bez odwołań do kwestii i założeń (wersja dla klienta)."""
    start = next((i for i, b in enumerate(blocks) if b.heading and SUMMARY_HEADING.search(b.text)), None)
    if start is None:
        return []
    level = blocks[start].heading
    end = next((i for i in range(start + 1, len(blocks)) if 0 < blocks[i].heading <= level), len(blocks))
    issues = []
    for block in blocks[:end]:
        for pattern, label in SUMMARY_FORBIDDEN:
            match = pattern.search(block.text)
            if match:
                issues.append(f"{block.where}: {label} „{match.group(0)}” w metryczce lub streszczeniu "
                              "(ta część ma być czysta; nieznane pole: „Do wskazania”)")
    return issues


def find_issues(path: Path, mode: str = "client", heading_text: str | None = None,
                assumptions: bool = True) -> list[str]:
    blocks = docx_blocks(path) if path.suffix.lower() in (".docx", ".dotx") else markdown_blocks(path)
    if not any(not b.heading and re.search(r"\w", b.text) for b in blocks):
        return ["brak treści poza nagłówkami"]
    body, questions = split_questions(blocks, heading_text) if mode == "client" else (blocks, [])
    issues = []
    internal = re.compile(r"\b(?:K|Z)-\d{2,3}\b[\s|:()–—-]+(CONFIRMED|APPROVED|PROPOSED|OPEN|CONFLICT|SUPERSEDED)\b")
    for block in blocks:
        if internal.search(block.text):
            issues.append(f"{block.where}: wewnętrzny status decyzji")
    for block in body:
        for pattern, label in WORKING_MARKERS:
            match = pattern.search(block.text)
            if match:
                issues.append(f"{block.where}: {label} „{match.group(0)}” w treści dokumentu")
        if any(SOURCE_HEADER.match(cell) for cell in block.cells):
            issues.append(f"{block.where}: kolumna „Źródło” w treści dokumentu")
        ref = QUESTION_REF.search(block.text) if mode == "final" else None
        if ref:
            issues.append(f"{block.where}: odwołanie do kwestii otwartej {ref.group(0)} w dokumencie końcowym")
    issues += code_issues(body)
    if mode == "client":
        for block in questions:
            for pattern, label in WORKING_MARKERS[:5]:
                match = pattern.search(block.text)
                if match:
                    issues.append(f"{block.where}: {label} „{match.group(0)}” w sekcji wątpliwości (użyj K-NN)")
        defined = set()
        for block in questions:
            first = block.cells[0] if block.cells else block.text
            item = QUESTION_ITEM.match(first)
            if item:
                defined.add(item.group(1))
        for block in body:
            for ref in QUESTION_REF.findall(block.text):
                if ref not in defined:
                    issues.append(f"{block.where}: odwołanie {ref} bez punktu w sekcji wątpliwości")
        if assumptions:
            issues += assumption_coverage(blocks, defined)
        else:
            issues += exclusion_issues(blocks, defined, questions[0].text if questions else "")
        issues += front_issues(blocks)
    issues.extend(assumption_issues(blocks))
    return issues


def assumption_items(blocks: list[Block]) -> list[tuple[Block, re.Match]]:
    found = []
    for block in blocks:
        match = ASSUMPTION_ITEM.match(block.cells[0] if block.cells else block.text)
        if match:
            found.append((block, match))
    return found


def assumption_coverage(blocks: list[Block], questions: set[str]) -> list[str]:
    """Każda kwestia K-NN ma założenie realizacji Z-NN (albo „Nie wpływa na realizację”)."""
    if not questions:
        return []
    heading = next((b for b in blocks if b.heading and ASSUMPTION_HEADING.search(b.text)), None)
    if heading is None:
        return ["brak rozdziału „Założenia realizacji” z założeniem dla każdej kwestii "
                "(pomiń go tylko na prośbę użytkownika: --no-assumptions)"]
    items = assumption_items(blocks)
    covered = {ref for block, _ in items for ref in QUESTION_REF.findall(block.text)}
    issues = [f"{heading.where}: kwestia {ref} bez założenia realizacji (albo wpisu „Nie wpływa na realizację”)"
              for ref in sorted(questions - covered)]
    for block, _ in items:
        if block.cells and not all(cell.strip() for cell in block.cells[1:]):
            issues.append(f"{block.where}: założenie realizacji z pustą komórką")
    return issues


def exclusion_issues(blocks: list[Block], questions: set[str], heading: str = "") -> list[str]:
    """--no-assumptions: kwestie bez założenia są wprost wyłączone z akceptacji dokumentu."""
    covered = {ref for block, _ in assumption_items(blocks) for ref in QUESTION_REF.findall(block.text)}
    open_items = sorted(questions - covered)
    clauses = [b.text for b in blocks if EXCLUSION_CLAUSE.search(b.text)]
    excluded = {ref for clause in clauses for ref in QUESTION_REF.findall(clause)}
    if excluded and excluded != set(open_items):
        return [f"wyłączenie z akceptacji musi wskazywać dokładnie: {', '.join(open_items)}"]
    if not open_items or excluded:
        return []
    number = re.match(r"^(\d+(?:\.\d+)*)\b[.)]?\s*", heading.strip())
    title = heading.strip()[number.end():].casefold() if number else heading.strip().casefold()
    labels = {title, heading.strip().casefold()}
    if number:
        labels.add(number.group(1))
    if title == "kwestie do wyjaśnienia":
        labels.add("kwestie")
    references = [m.group(1).strip(" „”\".").casefold() for clause in clauses
                  for m in re.finditer(r"kwestii z rozdziału\s+([^:;\n]+)", clause, re.I)]
    if references and all(ref and ref in labels for ref in references):
        return []
    return [f"kwestie bez założenia ({', '.join(open_items)}) bez zdania „Akceptacja nie obejmuje kwestii z rozdziału "
            "<numer>…” (wymagane przy --no-assumptions)"]


def assumption_issues(blocks: list[Block]) -> list[str]:
    """Założenia Z-NN: klauzula akceptacji, forma oznajmująca, odwołania z punktem."""
    issues, defined = [], set()
    items = assumption_items(blocks)
    for block, match in items:
        defined.add(match.group(1))
        statement = block.cells[1] if len(block.cells) > 1 else match.group(2)
        if statement.rstrip().endswith("?"):
            issues.append(f"{block.where}: założenie {match.group(1)} jest pytaniem (zapisz jako ustalenie albo K-NN)")
    if not items:
        return issues
    rows = [block for block, _ in items]
    if not ACCEPTANCE_CLAUSE.search(" ".join(b.text for b in blocks if b not in rows)):
        issues.append(f"{rows[0].where}: założenia bez klauzuli, że akceptacja dokumentu w całości je zatwierdza")
    for block in blocks:
        if block in rows:
            continue
        for ref in ASSUMPTION_REF.findall(block.text):
            if ref not in defined:
                issues.append(f"{block.where}: odwołanie {ref} bez punktu w założeniach")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("document", type=Path)
    parser.add_argument("--mode", choices=("client", "final"), default="client")
    parser.add_argument("--questions-heading", help="nagłówek sekcji wątpliwości, gdy szablon nazywa ją inaczej")
    parser.add_argument("--no-assumptions", action="store_true",
                        help="nie wymagaj założenia dla każdej kwestii (użytkownik z tego zrezygnował)")
    args = parser.parse_args()
    try:
        issues = find_issues(args.document, args.mode, args.questions_heading, not args.no_assumptions)
    except ImportError:
        print("BRAK python-docx: nie można sprawdzić pliku .docx.")
        return 3
    for issue in issues:
        print(issue)
    print(f"Kontrola treści i dopisków (bez weryfikacji źródeł), problemów: {len(issues)} — {'PASS' if not issues else 'FAIL'}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
