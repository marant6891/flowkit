"""Sprawdza kompletność i spójność dokumentu PT/PRD (checklista końcowa, sekcje C, D i E2).

Użycie: python check_pt_quality.py dokument.md|dokument.docx [--mode auto|working|client|final]
                                   [--register rejestr-pochodzenia.md]

Skrypt tylko czyta plik. Błąd (FAIL) trzeba poprawić przed oddaniem dokumentu. Uwagę (WARN) popraw albo
uzasadnij w odpowiedzi; brak pokrycia testem zostaje luką albo staje się OPEN-NNN, bez dopisywania powiązań.

Błędy (FAIL):
  - identyfikator zdefiniowany dwa razy;
  - odwołanie do identyfikatora, którego dokument nie definiuje (np. OPEN-004 w treści bez wiersza w tabeli);
  - pusta komórka w wierszu z identyfikatorem (zamiast niej „Brak danych”, „Do wskazania” albo OPEN);
  - FR bez kryterium akceptacji;
  - FR, NFR, US, INT, DATA lub RISK bez źródła w wersji roboczej, a w pozostałych (także Z-NN) bez wpisu w rejestrze
    pochodzenia (--register); pusta komórka w tabeli „Pochodzenie danych”; źródło spoza listy materiałów;
  - user story bez scenariusza Given-When-Then albo scenariusz z pustym krokiem;
  - placeholder lub komentarz szablonu, angielska nazwa statusu w tabeli (check_status_labels.py);
  - angielskie słowa kluczowe scenariusza (Given, When, Then, And) zamiast „Mając …, gdy …, wtedy …”.
Uwagi (WARN):
  - FR bez scenariusza lub testu (UNCOVERED), test bez wymagania (ORPHAN), user story bez FR;
  - numer o innej długości niż NNN (K-NN i Z-NN: NN): w istniejącym dokumencie numeracja klienta zostaje;
  - luka w numeracji, powtórzony scenariusz, OPEN lub założenie poza sekcją końcową;
  - streszczenie dłuższe niż 5 zdań, kontekst dłuższy niż akapit, tabela z mniej niż 3 wierszami
    (poza metryczką, historią zmian, źródłami, tematami do wyjaśnienia i scenariuszami Given-When-Then);
  - wymaganie pokazuje dane bez wpisu o ich pochodzeniu, źródło bez odwołania;
  - wypełniacze i sformułowania bagatelizujące, objętość ponad tabelę z references/writing-rules.md;
  - wymaganie dotyczące ekranu przy zrzucie ekranu w źródłach, a w dokumencie brak makiety (screen-mockup).

Kolumnę z identyfikatorami skrypt rozpoznaje po nagłówku (ID, Identyfikator, Nr, Numer, Kod), także gdy nie jest
pierwsza, np. w szablonie klienta z kolumną „Lp.”.

Tryb `auto` (domyślny) rozpoznaje wersję roboczą po oznaczeniach SRC-NNN; w pozostałych przypadkach
przyjmuje wersję dla klienta. Kody wyjścia: 0 = brak błędów, 1 = są błędy, 3 = brak python-docx, 4 = INCOMPLETE (kontrola niepełna).
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
WORKING_PREFIXES = ("FR", "NFR", "US", "AC", "TEST", "RISK", "OPEN", "ASSUMPTION", "GOAL", "SC", "OOS", "CHG", "INT",
                    "DATA", "REC", "SRC")
CLIENT_PREFIXES = ("K", "Z")
ID_RE = re.compile(r"(?<![\w-])(" + "|".join(WORKING_PREFIXES + CLIENT_PREFIXES) + r")-(\d+)(?![\w])")
ID_HEADER = re.compile(r"^(?:id|identyfikator|nr\.?|numer|kod)(?:\s+\w+)?$", re.I)
LEADING_ID = re.compile(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)?(?:\*\*|__)?\s*(" + "|".join(WORKING_PREFIXES + CLIENT_PREFIXES)
                        + r")-(\d+)\b")
SOURCES_LINE = re.compile(r"^\s*(?:\*\*)?Źródła:", re.I)
PLACEHOLDER_UPPER = re.compile(r"\[(?:WPISZ[^\]]*|[A-ZĄĆĘŁŃÓŚŹŻ][A-ZĄĆĘŁŃÓŚŹŻ /_-]{2,}|\.\.\.)\](?!\()")
TEMPLATE_CELLS = {"proponowane / zaakceptowane", "roboczy / do akceptacji / zaakceptowany",
                  "otwarte / w toku / zamknięte"}
FILLERS = re.compile(r"\b(niniejsz\w+ dokument\w*|w ramach (?:niniejszej )?zmiany|poniższ\w+ tabel\w*|"
                     r"jak wspomniano|podsumowując|warto zaznaczyć|należy podkreślić)\b", re.I)
MINIMIZING = re.compile(r"\b(wystarczy|trywialn\w*|gotow\w+ podstaw\w*|drobn\w+ zmian\w*|po prostu|"
                        r"prost(?:e|a|y|o)\b|łatw\w+ (?:reuży\w*|zmian\w*))", re.I)
GIVEN = re.compile(r"given|mając", re.I)
# Angielskie słowo kluczowe na początku zdania, punktu lub komórki; „Mając (Given)” w nagłówku jest dozwolone.
ENGLISH_GHERKIN = re.compile(r"(?:^|(?<=[.;:!?|]\s)|(?<=[-*•]\s))\s*(Given|When|Then|And|But)\b(?!\s*\))")
WHEN = re.compile(r"\bwhen\b|\bgdy\b", re.I)
THEN = re.compile(r"\bthen\b|wtedy", re.I)
WORDS_PER_PAGE = 350


@dataclass
class Para:
    where: str
    text: str
    level: int = 0
    section: tuple[str, ...] = ()


@dataclass
class Table:
    where: str
    header: list[str]
    rows: list[tuple[str, list[str]]] = field(default_factory=list)
    section: tuple[str, ...] = ()


@dataclass
class Definition:
    ident: str
    where: str
    text: str
    section: tuple[str, ...]
    table: Table | None = None
    cells: list[str] | None = None
    index: int = 0
    id_col: int = 0


def clean(cell: str) -> str:
    return re.sub(r"[*_`]", "", cell).strip()


def split_row(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?[\s|:\-]+\|?\s*", line)) and "-" in line


def markdown_elements(path: Path) -> tuple[list, list[str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    elements, comments, stack = [], [], []
    fenced = in_comment = False
    table: Table | None = None
    para: Para | None = None

    def section() -> tuple[str, ...]:
        return tuple(text for _, text in stack)

    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if in_comment:
            in_comment = "-->" not in line
            continue
        if "<!--" in line:
            comments.append(f"wiersz {number}")
            in_comment = "-->" not in line.split("<!--", 1)[1]
            continue
        if stripped.startswith("```"):
            fenced, para, table = not fenced, None, None
            continue
        if fenced:
            continue
        if not stripped:
            para = None
            if table is not None and not (number < len(lines) and lines[number].strip().startswith("|")):
                table = None
            continue
        if stripped.startswith("|"):
            para = None
            if is_separator(stripped):
                continue
            next_line = lines[number] if number < len(lines) else ""
            if table is None or is_separator(next_line):
                table = Table(f"wiersz {number}", split_row(stripped), section=section())
                elements.append(table)
                if not is_separator(next_line):
                    table.rows.append((f"wiersz {number}", table.header))
            else:
                table.rows.append((f"wiersz {number}", split_row(stripped)))
            continue
        table = None
        heading = re.match(r"^(#{1,6})\s+(.*)", stripped)
        if heading:
            level = len(heading.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, heading.group(2)))
            elements.append(Para(f"wiersz {number}", heading.group(2), level, section()))
            para = None
            continue
        if re.match(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", line) or para is None:
            para = Para(f"wiersz {number}", stripped, 0, section())
            elements.append(para)
        else:
            para.text += " " + stripped
    return elements, comments


def docx_elements(path: Path) -> tuple[list, list[str]]:
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph
    from docx_support import open_document

    doc = open_document(path)
    elements, stack, paragraph_no, table_no = [], [], 0, 0
    for element in doc.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph_no += 1
            paragraph = Paragraph(element, doc)
            text = paragraph.text.strip()
            if not text:
                continue
            style = (paragraph.style.name if paragraph.style is not None else "") or ""
            match = re.search(r"(?:heading|nag\w*)\s*(\d)", style, re.I)
            level = int(match.group(1)) if match else (1 if style.lower() == "title" else 0)
            if level:
                while stack and stack[-1][0] >= level:
                    stack.pop()
                stack.append((level, text))
            elements.append(Para(f"akapit {paragraph_no}", text, level, tuple(t for _, t in stack)))
        elif tag == "tbl":
            table_no += 1
            rows = []
            for row in DocxTable(element, doc).rows:
                cells, previous = [], None
                for cell in row.cells:
                    # Scaloną komórkę (gridSpan) python-docx powtarza jako ten sam element w:tc.
                    # Porównanie treści zgubiłoby sąsiednie komórki o tej samej wartości („Wysoki” | „Wysoki”).
                    if cell._tc is not previous:
                        cells.append(cell.text.strip())
                    previous = cell._tc
                rows.append(cells)
            if rows:
                table = Table(f"tabela {table_no}", rows[0], section=tuple(t for _, t in stack))
                table.rows = [(f"tabela {table_no}, wiersz {n}", r) for n, r in enumerate(rows[1:], 2)]
                elements.append(table)
    return elements, []


def template_placeholders() -> set[str]:
    found = set()
    for template in TEMPLATES.glob("*.md"):
        for match in re.finditer(r"\[([^\]\n]{2,120})\](?!\()", template.read_text(encoding="utf-8")):
            found.add(match.group(1).strip().casefold())
    return found


def id_column(table: Table) -> int | None:
    """Kolumna z identyfikatorami: pierwsza, której nagłówek to ID, Identyfikator, Nr, Numer albo Kod."""
    return next((i for i, header in enumerate(table.header) if ID_HEADER.match(clean(header))), None)


def column(table: Table, *names: str) -> int | None:
    for index, header in enumerate(table.header):
        value = clean(header).casefold()
        if any(name in value for name in names):
            return index
    return None


def texts(elements) -> list[tuple[str, str, tuple[str, ...]]]:
    """Każdy akapit i każdy wiersz tabeli jako (miejsce, tekst, sekcja)."""
    out = []
    for element in elements:
        if isinstance(element, Para):
            out.append((element.where, element.text, element.section))
        else:
            for where, cells in element.rows:
                out.append((where, " | ".join(cells), element.section))
    return out


def in_section(section: tuple[str, ...], pattern: str) -> bool:
    return any(re.search(pattern, heading, re.I) for heading in section)


def collect_definitions(elements) -> list[Definition]:
    found = []
    for element in elements:
        if isinstance(element, Table):
            col = id_column(element)
            if col is None:
                continue
            for index, (where, cells) in enumerate(element.rows):
                match = ID_RE.fullmatch(clean(cells[col])) if col < len(cells) else None
                if match:
                    found.append(Definition(match.group(0), where, " | ".join(cells), element.section, element,
                                            cells, index, col))
        elif SOURCES_LINE.match(element.text):
            for match in ID_RE.finditer(element.text):
                if match.group(1) == "SRC":
                    found.append(Definition(match.group(0), element.where, element.text, element.section))
        else:
            match = LEADING_ID.match(element.text)
            if match:
                found.append(Definition(f"{match.group(1)}-{match.group(2)}", element.where, element.text,
                                        element.section, index=element.level))
    return found


def check_ids(elements, definitions, fail, warn) -> None:
    seen: dict[str, str] = {}
    for definition in definitions:
        if definition.ident in seen:
            fail(definition.where, f"{definition.ident} zdefiniowano drugi raz (pierwszy raz: {seen[definition.ident]})")
        else:
            seen[definition.ident] = definition.where
    reported, format_reported = set(), set()
    for where, text, _ in texts(elements):
        for match in ID_RE.finditer(text):
            prefix, digits = match.groups()
            ident = match.group(0)
            expected = (2, 3) if prefix in CLIENT_PREFIXES else (3,)
            if len(digits) not in expected and ident not in format_reported:
                warn(where, f"{ident}: numer ma inną długość niż {'NN' if expected[0] == 2 else 'NNN'}; w istniejącym "
                            "dokumencie zostaw numerację klienta, w nowym użyj formatu FlowKit")
                format_reported.add(ident)
            if ident not in seen and ident not in reported:
                fail(where, f"{ident}: odwołanie bez definicji (brak wiersza tabeli, nagłówka lub punktu z tym ID)")
                reported.add(ident)
    by_prefix: dict[str, set[int]] = {}
    for ident in seen:
        prefix, digits = ident.split("-")
        by_prefix.setdefault(prefix, set()).add(int(digits))
    for prefix, numbers in sorted(by_prefix.items()):
        width = 2 if prefix in CLIENT_PREFIXES else 3
        missing = sorted(set(range(min(numbers), max(numbers) + 1)) - numbers)
        if missing:
            warn("-", f"luka w numeracji {prefix}: brak " + ", ".join(f"{prefix}-{n:0{width}d}" for n in missing))


def check_rows(definitions, working: bool, fail) -> None:
    for definition in definitions:
        if definition.table is None:
            if definition.ident.startswith("FR-"):
                if not re.search(r"akceptacj|mając|given", definition.text, re.I):
                    fail(definition.where, f"{definition.ident}: brak kryterium akceptacji")
            continue
        table, cells = definition.table, definition.cells or []
        for index, header in enumerate(table.header):
            if index == definition.id_col:
                continue
            if index >= len(cells) or not clean(cells[index]):
                fail(definition.where, f"{definition.ident}: pusta kolumna „{clean(header)}”")
        if definition.ident.startswith("FR-"):
            if column(table, "akceptac", "kryteri") is None:
                fail(definition.where, f"{definition.ident}: tabela wymagań nie ma kolumny z kryterium akceptacji")
            if working and column(table, "źródło", "zrodlo") is None:
                fail(definition.where, f"{definition.ident}: tabela wymagań nie ma kolumny „Źródło”")


def scenario_tables(elements, start: int, level: int) -> list[Table]:
    found = []
    for element in elements[start + 1:]:
        if isinstance(element, Para) and 0 < element.level <= level:
            break
        if isinstance(element, Table) and any(GIVEN.search(h) for h in element.header):
            found.append(element)
    return found


def check_stories(elements, fail, warn) -> None:
    scenarios: dict[tuple[str, ...], str] = {}
    for position, element in enumerate(elements):
        if not isinstance(element, Para):
            continue
        match = LEADING_ID.match(element.text)
        if not match or match.group(1) != "US":
            continue
        ident = f"US-{match.group(2)}"
        if not re.search(r"\bFR-\d+", element.text):
            warn(element.where, f"{ident}: user story bez odwołania do FR")
        if element.level:
            tables = scenario_tables(elements, position, element.level)
        else:
            tables = []
            for following in elements[position + 1:position + 4]:
                if isinstance(following, Para) and LEADING_ID.match(following.text):
                    break
                if isinstance(following, Table) and any(GIVEN.search(h) for h in following.header):
                    tables.append(following)
        rows = [(where, cells, table) for table in tables for where, cells in table.rows]
        if not rows:
            inline = [e for e in elements[position:position + 6] if isinstance(e, Para)
                      and GIVEN.search(e.text) and WHEN.search(e.text) and THEN.search(e.text)]
            if not inline:
                fail(element.where, f"{ident}: brak scenariusza Given-When-Then")
            continue
        for where, cells, table in rows:
            steps = [column(table, *names) for names in (("given", "mając"), ("when", "gdy"), ("then", "wtedy"))]
            if any(i is None or i >= len(cells) or not clean(cells[i]) for i in steps):
                fail(where, f"{ident}: scenariusz z pustym krokiem Given, When albo Then")
                continue
            key = tuple(clean(cells[i]).casefold() for i in steps)
            if key in scenarios:
                warn(where, f"{ident}: scenariusz powtarza {scenarios[key]} (każdy ma opisywać inne zachowanie)")
            else:
                scenarios[key] = f"{ident} ({where})"


def check_coverage(elements, definitions, warn) -> str:
    requirements = [d.ident for d in definitions if d.ident.startswith("FR-")]
    tests = [d for d in definitions if d.ident.startswith("TEST-")]
    stories = {d.ident for d in definitions if d.ident.startswith("US-")}
    if not requirements:
        return "Pokrycie: brak wymagań FR"
    covering: list[str] = [d.text for d in tests]
    test_section = False
    current_story = None
    for element in elements:
        if isinstance(element, Para):
            match = LEADING_ID.match(element.text)
            if match:
                current_story = element.text if match.group(1) == "US" else None
            elif element.level:
                current_story = None
            if current_story or in_section(element.section, r"test|odbi[oó]r"):
                covering.append(element.text)
        else:
            if current_story or in_section(element.section, r"test|odbi[oó]r|macierz|śledzeni"):
                covering.extend(" | ".join(cells) for _, cells in element.rows)
                test_section = test_section or not current_story
    for definition in definitions:
        if definition.ident.startswith("FR-"):
            covering.extend(definition.text for us in re.findall(r"\bUS-\d+", definition.text) if us in stories)
    joined = "\n".join(covering)
    uncovered = [fr for fr in requirements if not re.search(rf"(?<![\w-]){fr}(?!\d)", joined)]
    if not tests and not stories and not test_section:
        return f"Pokrycie: {len(requirements)} FR, dokument nie ma scenariuszy ani testów"
    for fr in uncovered:
        warn("-", f"UNCOVERED: {fr} bez scenariusza lub testu")
    for test in tests:
        if not re.search(r"\b(?:FR|NFR|US)-\d+", test.text.split("|", 1)[-1]):
            warn(test.where, f"ORPHAN: {test.ident} bez wymagania")
    covered = len(requirements) - len(uncovered)
    return f"Pokrycie: {covered}/{len(requirements)} FR ma scenariusz lub test"


def check_open_section(definitions, warn) -> None:
    for definition in definitions:
        if definition.ident.split("-")[0] in ("OPEN", "ASSUMPTION", "K", "Z") and not in_section(
                definition.section, r"wyjaśnieni|otwart|założeni|kwesti|pytani"):
            warn(definition.where, f"{definition.ident}: zdefiniowany poza sekcją końcową z tematami do wyjaśnienia")


def check_style(elements, fail, warn) -> None:
    placeholders = template_placeholders()
    for where, text, _ in texts(elements):
        for match in re.finditer(r"\[([^\]\n]{2,120})\](?!\()", text):
            if match.group(1).strip().casefold() in placeholders or PLACEHOLDER_UPPER.fullmatch(match.group(0)):
                fail(where, f"placeholder szablonu „{match.group(0)}”")
                break
        for cell in text.split(" | "):
            if clean(cell).casefold() in TEMPLATE_CELLS:
                fail(where, f"wartość przykładowa z szablonu „{clean(cell)}”")
        gherkin = ENGLISH_GHERKIN.search(text)
        if gherkin:
            fail(where, f"angielskie słowo kluczowe scenariusza „{gherkin.group(1)}”: pisz „Mając …, gdy …, wtedy …”")
        for pattern, label in ((FILLERS, "wypełniacz"), (MINIMIZING, "sformułowanie bagatelizujące")):
            match = pattern.search(text)
            if match:
                warn(where, f"{label} „{match.group(0)}”")
    for position, element in enumerate(elements):
        if isinstance(element, Para) and element.level:
            body = []
            for following in elements[position + 1:]:
                if isinstance(following, Para) and 0 < following.level <= element.level:
                    break
                if isinstance(following, Para) and not following.level and not LEADING_ID.match(following.text):
                    body.append(following.text)
            if re.search(r"streszczenie", element.text, re.I):
                sentences = len(re.findall(r"[.!?](?=\s|$)", " ".join(body)))
                if sentences > 5:
                    warn(element.where, f"streszczenie ma {sentences} zdań (najwyżej 5)")
            if re.search(r"kontekst", element.text, re.I) and len(body) > 1:
                warn(element.where, f"kontekst ma {len(body)} akapity (najwyżej jeden)")
        if isinstance(element, Table):
            first = clean(element.header[0]).casefold() if element.header else ""
            rows = [r for _, r in element.rows if r is not element.header]
            col = id_column(element)
            match = ID_RE.fullmatch(clean(rows[0][col])) if rows and col is not None and col < len(rows[0]) else None
            prefix = match.group(1) if match else ""
            scenarios = any(GIVEN.search(h) for h in element.header)
            exempt = scenarios or first in ("pole", "wersja") or prefix in ("SRC", "OPEN", "ASSUMPTION", "K", "Z") \
                or in_section(element.section, r"historia|metryczk")
            if len(rows) < 3 and not exempt:
                warn(element.where, f"tabela ma {len(rows)} wiersz(e) danych: przy mniej niż 3 użyj listy "
                                    "(chyba że tabelę narzuca szablon użytkownika)")


SCREEN_SOURCE = re.compile(r"zrzut\w* ekranu|screenshot", re.I)
SCREEN_CHANGE = re.compile(r"\b(pol[eai]\w*|przycisk\w*|kolumn\w*|formularz\w*|ekran\w*|zakładk\w*)\b", re.I)


def check_mockup(elements, definitions, warn) -> None:
    """Zrzut ekranu w źródłach i wymaganie dotyczące ekranu, a w dokumencie brak makiety."""
    text = "\n".join(t for _, t, _ in texts(elements))
    if not SCREEN_SOURCE.search(text) or re.search(r"makiet|screen-mockup", text, re.I):
        return
    screens = [d.ident for d in definitions if d.ident.startswith("FR-") and SCREEN_CHANGE.search(d.text)]
    if screens:
        warn("-", f"wymagania {', '.join(screens)} dotyczą ekranu, a dokument ma zrzut ekranu i nie ma makiety "
                  "(screen-mockup): rozważ ją albo uzasadnij rezygnację")


# Sekcja końcowa (kwestie i założenia do realizacji) rośnie z liczbą luk w źródłach, nie z wielkością zmiany:
# nie wlicza się do objętości treści, a podsumowanie podaje ją osobno.
CLOSING_SECTION = r"(kwestie|tematy) do wyjaśnienia|założenia (do )?realizacji"


def check_volume(elements, definitions, warn) -> str:
    words = closing = 0
    for _, text, section in texts(elements):
        count = len(re.findall(r"\w+", text))
        if in_section(section, CLOSING_SECTION):
            closing += count
        else:
            words += count
    pages = words / WORDS_PER_PAGE
    requirements = sum(1 for d in definitions if d.ident.startswith("FR-"))
    limit = 3 if requirements <= 3 else 8 if requirements <= 10 else 15
    if pages > limit:
        warn("-", f"objętość około {pages:.1f} stron przy {requirements} FR (orientacyjny limit {limit}): "
                  "skróć albo uzasadnij w odpowiedzi")
    extra = f"; kwestie i założenia: {closing} słów poza limitem" if closing else ""
    return f"Objętość: około {pages:.1f} stron ({words} słów), {requirements} FR, limit orientacyjny {limit}{extra}"


MONOSPACE = {"consolas", "courier new", "courier", "cascadia code", "cascadia mono", "lucida console", "menlo",
             "monaco", "source code pro", "jetbrains mono"}
FIELD_HEADER = re.compile(r"^(pole|parametr|atrybut|field|nazwa pola|ścieżka)\b", re.I)


@dataclass
class CodeBlock:
    where: str
    text: str
    section: tuple[str, ...] = ()


def markdown_code_blocks(path: Path) -> list[CodeBlock]:
    blocks, stack, current, start = [], [], None, 0
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            if current is None:
                current, start = [], number
            else:
                blocks.append(CodeBlock(f"wiersz {start}", "\n".join(current), tuple(t for _, t in stack)))
                current = None
            continue
        if current is not None:
            current.append(line)
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)", stripped)
        if heading:
            while stack and stack[-1][0] >= len(heading.group(1)):
                stack.pop()
            stack.append((len(heading.group(1)), heading.group(2)))
    return blocks


def docx_code_blocks(path: Path) -> list[CodeBlock]:
    """Kolejne akapity w stylu kodu albo pisane czcionką o stałej szerokości tworzą jeden blok."""
    from docx.text.paragraph import Paragraph
    from docx_support import open_document

    doc = open_document(path)
    blocks, stack, current, number = [], [], None, 0
    for element in doc.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag != "p":
            current = None
            continue
        number += 1
        paragraph = Paragraph(element, doc)
        style = (paragraph.style.name if paragraph.style is not None else "") or ""
        level = re.search(r"(?:heading|nag\w*)\s*(\d)", style, re.I)
        runs = [r for r in paragraph.runs if r.text.strip()]
        code = not level and (re.search(r"code|kod|preformat", style, re.I) is not None or (
            bool(runs) and all((r.font.name or "").casefold() in MONOSPACE for r in runs)))
        if code:
            if current is None:
                current = CodeBlock(f"akapit {number}", paragraph.text, tuple(t for _, t in stack))
                blocks.append(current)
            else:
                current.text += "\n" + paragraph.text
            continue
        if paragraph.text.strip():
            current = None
        if level:
            while stack and stack[-1][0] >= int(level.group(1)):
                stack.pop()
            stack.append((int(level.group(1)), paragraph.text.strip()))
    return blocks


def message_fields(text: str) -> list[str] | None:
    """Nazwy pól przykładu JSON albo XML (elementy i atrybuty); None, gdy blok nie jest komunikatem."""
    import json
    import xml.etree.ElementTree as ET

    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, (dict, list)):
        names: list[str] = []

        def walk(value) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key not in names:
                        names.append(key)
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        walk(data)
        return names
    try:
        root = ET.fromstring(text.strip())
    except ET.ParseError:
        return None
    names = []
    for node in root.iter():
        for name in [node.tag.rsplit("}", 1)[-1], *(a.rsplit("}", 1)[-1] for a in node.attrib)]:
            if name not in names:
                names.append(name)
    return names


def check_message_fields(elements, blocks: list[CodeBlock], fail) -> None:
    """Każde pole przykładu komunikatu ma opis w tabeli pól tej samej sekcji."""
    for block in blocks:
        fields = message_fields(block.text)
        if not fields:
            continue
        described: set[str] = set()
        for element in elements:
            if not isinstance(element, Table) or element.section != block.section:
                continue
            if not element.header or not FIELD_HEADER.match(clean(element.header[0])):
                continue
            for _, cells in element.rows:
                if cells:
                    # „items[].label”, „items.label” albo „label” opisują pole „label”.
                    described.update(re.split(r"[.\[\]/@\s`*]+", cells[0].strip()))
        missing = [name for name in fields if name not in described]
        if not described:
            fail(block.where, "przykład komunikatu bez tabeli opisu pól (Pole | Typ | Wymagane | Opis) w tej samej "
                              "sekcji")
        elif missing:
            fail(block.where, "pola przykładu bez opisu w tabeli pól: " + ", ".join(missing))


def read_elements(path: Path) -> tuple[list, list[str]]:
    return docx_elements(path) if path.suffix.lower() in (".docx", ".dotx") else markdown_elements(path)


def check_document(path: Path, mode: str = "auto", register: Path | None = None) -> tuple[list[str], list[str], list[str]]:
    docx = path.suffix.lower() in (".docx", ".dotx")
    elements, comments = read_elements(path)
    errors: list[str] = []
    warnings: list[str] = []

    def fail(where: str, message: str) -> None:
        errors.append(f"[FAIL] {where}: {message}")

    def warn(where: str, message: str) -> None:
        warnings.append(f"[WARN] {where}: {message}")

    def incomplete(message: str) -> None:
        warnings.append(f"[INCOMPLETE] {message}")

    if not any((not e.level and re.search(r"\w", e.text)) if isinstance(e, Para)
               else any(re.search(r"\w", cell) for _, row in e.rows for cell in row) for e in elements):
        fail("dokument", "brak treści poza nagłówkami")
    if mode == "auto":
        mode = "working" if any(re.search(r"\bSRC-\d+", t) for _, t, _ in texts(elements)) else "client"
    for where in comments:
        fail(where, "komentarz szablonu <!-- -->")
    definitions = collect_definitions(elements)
    check_ids(elements, definitions, fail, warn)
    check_rows(definitions, mode == "working", fail)
    from source_check import check_sources
    from zipfile import BadZipFile
    evidence = None
    if register is not None:
        try:
            if register.samefile(path):
                incomplete("rejestr musi być osobnym plikiem")
            else:
                evidence = read_elements(register)[0]
        except (OSError, UnicodeError, BadZipFile) as exc:
            incomplete(f"nie można odczytać rejestru: {exc}")
    sources = check_sources(elements, definitions, mode, evidence, fail, warn, incomplete)
    check_stories(elements, fail, warn)
    coverage = check_coverage(elements, definitions, warn)
    check_open_section(definitions, warn)
    check_style(elements, fail, warn)
    check_mockup(elements, definitions, warn)
    check_message_fields(elements, docx_code_blocks(path) if docx else markdown_code_blocks(path), fail)
    volume = check_volume(elements, definitions, warn)
    from check_status_labels import find_issues as english_labels
    for issue in english_labels(path):
        fail(issue.split(":", 1)[0], "angielska nazwa w tabeli " + issue.split(":", 1)[1].strip())
    return errors, warnings, [f"Tryb: {mode}", coverage, sources, volume]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("document", type=Path)
    parser.add_argument("--mode", choices=("auto", "working", "client", "final"), default="auto")
    parser.add_argument("--register", type=Path, help="rejestr pochodzenia (wersja dla klienta i dokument końcowy)")
    args = parser.parse_args()
    try:
        errors, warnings, summary = check_document(args.document, args.mode, args.register)
    except ImportError:
        print("BRAK python-docx: nie można sprawdzić pliku .docx.")
        return 3
    for line in errors + warnings + summary:
        print(line)
    if not errors and any(line.startswith("[INCOMPLETE]") for line in warnings):
        print("Wynik: INCOMPLETE (nie zakończono kontroli)")
        return 4
    verdict = "FAIL" if errors else "PASS z uwagami" if warnings else "PASS"
    print(f"Wynik: {verdict} (błędy: {len(errors)}, uwagi: {len(warnings)})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
