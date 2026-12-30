"""Konwersja Markdown → DOCX dla FlowKit, lokalnie i bez sieci.

Użycie (przez executor):
  flowkit_exec.py --role <rola> -- md-to-docx <wejście.md> <wynik.docx> [opcje]

Opcje:
  --reference-doc PLIK   szablon .docx/.dotx; przejmowane są jego style i strona tytułowa (wszystko przed
                         pierwszym rozdziałem), a rozdziały szablonu są usuwane (Pandoc: same style)
  --styles-only          z --reference-doc: same style, bez strony tytułowej szablonu
  --template PLIK        szablon .docx/.dotx z treścią (strona tytułowa, metryczka, stopki);
                         dokument trafia w miejsce akapitu [[FLOWKIT:TREŚĆ]] albo na koniec szablonu.
                         Wymusza silnik python-docx.
  --engine auto|pandoc|python-docx   domyślnie auto: Pandoc, a gdy go brak – python-docx
  --keep-images          zachowaj wyrenderowane diagramy obok wyniku (<wynik>_diagrams/)
  --set POLE=WARTOŚĆ     wypełnia pole szablonu (powtarzalne)
  --title-page           strona tytułowa z tytułu (# …) i metryczki (pierwsza tabela pod tytułem), spis treści
                         i stopka z numerem strony. Strona tytułowa, nagłówek i stopka szablonu z --reference-doc
                         mają pierwszeństwo i zostają bez zmian. Wymusza python-docx.
  --pdf                  podgląd PDF przez LibreOffice (soffice); bez niego status NOT_RUN

Po zapisie wynik jest ponownie otwierany i porównywany ze źródłem (nagłówki, tabele, obrazy,
nagłówki i stopki stron szablonu).

Bloki ```mermaid są renderowane do PNG lokalnym mermaid-cli (`mmdc` w PATH albo
`npx --no -p @mermaid-js/mermaid-cli`, bez pobierania pakietów). Obrazy SVG są zamieniane
na PNG: gotowy plik .png obok .svg → Playwright → CairoSVG → rsvg-convert. Obrazy z adresów
http(s) nie są pobierane – zostaje tekst alternatywny.

Kody wyjścia: 0 = sukces (ostrzeżenia na wyjściu), 1 = błąd danych, 3 = brak silnika DOCX,
4 = dokument zapisany, ale kontrola struktury nie przeszła.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flowkit_exec import EXTRA_PATHS_ENV, allowed_roots, within_allowed  # noqa: E402

CONTENT_MARKER = "[[FLOWKIT:TREŚĆ]]"
MERMAID_BLOCK = re.compile(r"^```+\s*mermaid[^\n]*\n(.*?)^```+[ \t]*$", re.DOTALL | re.MULTILINE)
IMAGE = re.compile(r'!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(\s+"[^"]*")?\s*\)')
TEMPLATE_TYPE = b"wordprocessingml.template.main+xml"
DOCUMENT_TYPE = b"wordprocessingml.document.main+xml"
PNG_SCALE = 2
RENDER_TIMEOUT = 180


class Report:
    def __init__(self) -> None:
        self.warnings: list[str] = []
        self.notes: list[str] = []

    def warn(self, text: str) -> None:
        self.warnings.append(text)
        print(f"OSTRZEŻENIE: {text}")

    def note(self, text: str) -> None:
        self.notes.append(text)
        print(text)


# --- Szablony -------------------------------------------------------------------

def as_docx(template: Path, work_dir: Path) -> Path:
    """Zwraca ścieżkę .docx; szablon .dotx kopiuje z typem dokumentu. Plik źródłowy zostaje bez zmian."""
    if template.suffix.lower() != ".dotx":
        return template
    target = work_dir / (template.stem + "-szablon.docx")
    with zipfile.ZipFile(template) as source, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as copy:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(TEMPLATE_TYPE, DOCUMENT_TYPE)
            copy.writestr(item, data)
    return target


# --- Diagramy i obrazy ------------------------------------------------------------

def mermaid_commands() -> list[list[str]]:
    commands = []
    mmdc = shutil.which("mmdc")
    if mmdc:
        commands.append([mmdc])
    npx = shutil.which("npx")
    if npx:
        commands.append([npx, "--no", "-p", "@mermaid-js/mermaid-cli", "mmdc"])
    return commands


def render_mermaid(source: str, target: Path, report: Report) -> bool:
    source_file = target.with_suffix(".mmd")
    source_file.write_text(source, encoding="utf-8")
    for base in mermaid_commands():
        try:
            result = subprocess.run([*base, "-i", str(source_file), "-o", str(target), "-b", "white", "-s", str(PNG_SCALE)],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    timeout=RENDER_TIMEOUT, check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0 and target.exists():
            return True
    return False


def replace_mermaid(text: str, images_dir: Path, report: Report) -> str:
    counter = 0
    missing = 0

    def replace(match: re.Match) -> str:
        nonlocal counter, missing
        counter += 1
        target = images_dir / f"diagram-mermaid-{counter:02d}.png"
        if render_mermaid(match.group(1), target, report):
            return f"![Diagram {counter}]({target.as_posix()})"
        missing += 1
        return match.group(0)

    result = MERMAID_BLOCK.sub(replace, text)
    if counter:
        report.note(f"Diagramy mermaid: {counter - missing}/{counter} wyrenderowane do PNG.")
    if missing:
        report.warn(f"{missing} diagram(y) mermaid zostały jako blok kodu: brak lokalnego mermaid-cli. "
                    "Jednorazowo zainstaluj: npm install -g @mermaid-js/mermaid-cli")
    return result


def svg_to_png(svg: Path, png: Path) -> str | None:
    """Zwraca nazwę użytego renderera albo None."""
    if importlib.util.find_spec("playwright") is not None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                for options in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
                    try:
                        browser = playwright.chromium.launch(**options)
                    except Exception:  # brak tej przeglądarki: próbujemy kolejnej
                        continue
                    try:
                        page = browser.new_page(device_scale_factor=PNG_SCALE)
                        page.set_content("<!doctype html><html><body style='margin:0;background:white'>"
                                         f"{svg.read_text(encoding='utf-8')}</body></html>")
                        page.locator("svg").first.screenshot(path=str(png))
                        return "playwright"
                    finally:
                        browser.close()
        except Exception:  # renderer niedostępny w tym środowisku: kolejny w kolejności
            pass
    try:
        import cairosvg
        cairosvg.svg2png(url=str(svg), write_to=str(png), scale=PNG_SCALE)
        return "cairosvg"
    except Exception:  # brak CairoSVG albo bibliotek Cairo
        pass
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        result = subprocess.run([rsvg, "-z", str(PNG_SCALE), "-o", str(png), str(svg)], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=RENDER_TIMEOUT, check=False)
        if result.returncode == 0 and png.exists():
            return "rsvg-convert"
    return None


def resolve_images(text: str, base_dir: Path, images_dir: Path, report: Report) -> str:
    converted: dict[Path, Path] = {}
    roots = [*allowed_roots(), images_dir.resolve()]  # katalog roboczy, FLOWKIT_EXTRA_PATHS i wyrenderowane diagramy

    def replace(match: re.Match) -> str:
        alt, target, title = match.group(1), match.group(2), match.group(3) or ""
        if re.match(r"^[a-z][a-z0-9+.-]*://", target, re.I) or target.startswith("//"):
            report.warn(f"obraz z sieci nie jest pobierany: {target}")
            return alt or "[obraz]"
        path = Path(target)
        path = path if path.is_absolute() else (base_dir / path)
        path = path.resolve()
        if not within_allowed(path, roots):
            report.warn(f"obraz poza katalogiem roboczym nie jest osadzany: {target} (zmienna {EXTRA_PATHS_ENV})")
            return alt or "[obraz]"
        if not path.exists():
            report.warn(f"brak pliku obrazu: {target}")
            return match.group(0)
        if path.suffix.lower() == ".svg":
            sibling = path.with_suffix(".png")
            if sibling.exists():
                path = sibling
            elif path in converted:
                path = converted[path]
            else:
                png = images_dir / f"{path.stem}.png"
                renderer = svg_to_png(path, png)
                if renderer is None:
                    report.warn(f"nie skonwertowano {target} do PNG (brak Playwright, CairoSVG i rsvg-convert); "
                                "uruchom export_diagram.py albo zainstaluj: pip install playwright && playwright install chromium")
                    return match.group(0)
                report.note(f"SVG → PNG ({renderer}): {target}")
                converted[path] = png
                path = png
        return f"![{alt}]({path.as_posix()}{title})"

    return IMAGE.sub(replace, text)


# --- Silnik Pandoc ------------------------------------------------------------------

def pandoc_path() -> str | None:
    found = shutil.which("pandoc")
    if found:
        return found
    if importlib.util.find_spec("pypandoc") is not None:
        try:
            import pypandoc
            path = pypandoc.get_pandoc_path()
            return path if path and Path(path).exists() else None
        except (OSError, RuntimeError):
            return None
    return None


def convert_pandoc(pandoc: str, source: Path, output: Path, reference: Path | None, resource_dirs: list[Path]) -> None:
    command = [pandoc, str(source), "-f", "markdown", "-t", "docx", "-o", str(output), "--standalone",
               f"--resource-path={os.pathsep.join(str(d) for d in resource_dirs)}"]
    if reference is not None:
        command.append(f"--reference-doc={reference}")
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            timeout=RENDER_TIMEOUT, check=False)
    text = result.stdout.decode("utf-8", "replace").strip()
    if result.returncode != 0:
        raise RuntimeError(f"Pandoc zakończył się kodem {result.returncode}: {text}")
    for line in text.splitlines():
        print(f"pandoc: {line}")


# --- Silnik python-docx ---------------------------------------------------------------

INLINE = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\s][^*]*\*|_[^_\s][^_]*_|\[[^\]]+\]\([^)\s]+\))")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
IMAGE_LINE = re.compile(r'^\s*!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)\s*$')


# Nazwy stylów w szablonach angielskich i polskich; pierwszy istniejący w szablonie wygrywa.
STYLE_ALIASES = {
    "Heading": ("Heading {n}", "Nagłówek {n}", "Naglowek {n}"),
    "List Bullet": ("List Bullet", "Lista punktowana", "Punktor"),
    "List Number": ("List Number", "Lista numerowana"),
    "Quote": ("Quote", "Cytat", "Block Text", "Tekst blokowy"),
    "Caption": ("Caption", "Legenda", "Podpis"),
    "Source Code": ("Source Code", "Kod", "Code", "HTML Preformatted", "HTML - wstępnie sformatowany"),
    "Table": ("Table Grid", "Tabela - Siatka", "Tabela – Siatka", "Table"),
}


def style_or_none(doc, name: str):
    """Styl szablonu po nazwie, identyfikatorze lub polskim odpowiedniku; None, gdy szablon go nie ma."""
    level = re.search(r"\s(\d)$", name)
    family = name[:level.start()] if level else name
    if family == "Heading" and level:
        candidates = [c.format(n=level.group(1)) for c in STYLE_ALIASES["Heading"]]
    elif level:
        candidates = [name]
    else:
        candidates = list(STYLE_ALIASES.get(name, (name,)))
    by_name = {str(st.name).casefold(): st for st in doc.styles}
    by_id = {str(st.style_id).casefold(): st for st in doc.styles}
    found = None
    for candidate in candidates:
        wanted = candidate.casefold()
        found = by_name.get(wanted) or by_id.get(wanted.replace(" ", ""))
        if found is not None:
            break
    return found


def template_table_style(doc):
    """Styl tabeli użyty już w szablonie klienta; potem Table Grid / Tabela - Siatka."""
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    for table in doc.element.body.iter(f"{namespace}tbl"):
        style = table.find(f"{namespace}tblPr/{namespace}tblStyle")
        if style is not None:
            wanted = style.get(f"{namespace}val", "").casefold()
            for st in doc.styles:
                if str(st.style_id).casefold() == wanted:
                    return st
    return style_or_none(doc, "Table")


def add_inline(paragraph, text: str) -> None:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith(("**", "__")) and len(part) > 4:
            paragraph.add_run(part[2:-2]).bold = True
        elif part.startswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
        elif part.startswith(("*", "_")) and len(part) > 2:
            paragraph.add_run(part[1:-1]).italic = True
        elif link := re.fullmatch(r"\[([^\]]+)\]\(([^)\s]+)\)", part):
            label, url = link.groups()
            paragraph.add_run(label if label == url or url.startswith("#") else f"{label} ({url})")
        else:
            paragraph.add_run(part.replace("\\*", "*").replace("\\_", "_"))


def add_paragraph(doc, text: str, style: str | None = None):
    paragraph = doc.add_paragraph()
    resolved = style_or_none(doc, style) if style else None
    if resolved is not None:
        paragraph.style = resolved
    add_inline(paragraph, text)
    return paragraph


def usable_width(doc):
    section = doc.sections[-1]
    return section.page_width - section.left_margin - section.right_margin


def add_image(doc, alt: str, path: Path, report: Report) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.image.image import Image

    if path.suffix.lower() == ".svg" or not path.exists():
        report.warn(f"obraz pominięty w DOCX: {path.name}")
        add_paragraph(doc, f"[{alt or path.name}]")
        return
    width = min(Image.from_file(str(path)).width, usable_width(doc))
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_picture(str(path), width=width)
    if alt and not re.fullmatch(r"(diagram \d+|image|obraz)", alt, re.I):
        paragraph.paragraph_format.keep_with_next = True
        add_paragraph(doc, alt, "Caption").alignment = WD_ALIGN_PARAGRAPH.CENTER


def split_row(line: str) -> list[str]:
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


CELL_MARGIN = 2  # marginesy komórki w znakach; nie maleją z czcionką
MIN_TABLE_SCALE = 0.75


def column_widths(rows: list[list[str]], total: int, char: int = 74_000) -> tuple[list[int], float]:
    """Szerokości kolumn według treści: „ID” jest wąskie, opis szeroki, a najdłuższe słowo mieści się w wierszu.

    Druga wartość to skala czcionki: mniejsza od 1, gdy najdłuższe słowa nie mieszczą się obok siebie na stronie.
    """
    columns = max(len(row) for row in rows)
    texts = [[re.sub(r"\]\([^)]*\)|[*`\[]", "", row[c]) if c < len(row) else "" for row in rows] for c in range(columns)]
    # Zapas 3 znaków na marginesy komórki; bardzo długie słowo (adres, ścieżka) nie zabiera miejsca innym kolumnom.
    floors = [min(max(len(word) for text in column for word in [*text.split(), ""]), 24) + 3 for column in texts]
    wishes = [max(min(max(map(len, column)), 80) + 3, floor) for column, floor in zip(texts, floors)]
    space, scale = total / char, 1.0
    if sum(floors) >= space:
        margins = CELL_MARGIN * columns
        scale = min(max((space - margins) / (sum(floors) - margins), MIN_TABLE_SCALE), 1.0)
        needed = [(floor - CELL_MARGIN) * scale + CELL_MARGIN for floor in floors]
        parts = [value / sum(needed) for value in needed]
    else:
        extra = [wish - floor for wish, floor in zip(wishes, floors)]
        share = (space - sum(floors)) / (sum(extra) or 1)
        parts = [(floor + (e * share if sum(extra) else (space - sum(floors)) / columns)) / space
                 for floor, e in zip(floors, extra)]
    return [int(total * part) // 635 * 635 for part in parts], scale  # 635 EMU = 1/20 punktu, dokładność Worda


def style_font_size(doc, table) -> float:
    """Rozmiar czcionki tekstu w tabeli w punktach: styl tabeli, styl Normal, ustawienia domyślne dokumentu."""
    from docx.oxml.ns import qn
    for style in (table.style, doc.styles["Normal"]):
        while style is not None:
            if style.font.size:
                return style.font.size.pt
            style = style.base_style
    size = doc.styles.element.find(f"{qn('w:docDefaults')}/{qn('w:rPrDefault')}/{qn('w:rPr')}/{qn('w:sz')}")
    return int(size.get(qn("w:val"))) / 2 if size is not None else 10.0


def row_flag(row, name: str) -> None:
    from docx.oxml import OxmlElement
    row._tr.get_or_add_trPr().append(OxmlElement(f"w:{name}"))


def add_table(doc, rows: list[list[str]], table_style=None) -> None:
    from docx.shared import Pt

    columns = max(len(row) for row in rows)
    table = doc.add_table(rows=len(rows), cols=columns)
    if table_style is not None:
        table.style = table_style
    table.autofit = False
    widths, scale = column_widths(rows, usable_width(doc))
    # Mniejsza czcionka tylko w tabeli, w której inaczej Word łamałby słowa w środku.
    font_size = Pt(int(style_font_size(doc, table) * scale * 2) / 2) if scale < 1 else None
    for column, width in zip(table.columns, widths):
        column.width = width
        for cell in column.cells:
            cell.width = width
    for number, row in enumerate(table.rows):
        row_flag(row, "cantSplit")  # wiersz w całości na jednej stronie
        if number == 0 and len(rows) > 1:
            row_flag(row, "tblHeader")  # nagłówek powtórzony na następnej stronie
    for r, row in enumerate(rows):
        for c in range(columns):
            cell = table.cell(r, c)
            cell.paragraphs[0].text = ""
            add_inline(cell.paragraphs[0], row[c] if c < len(row) else "")
            if r == 0:
                cell.paragraphs[0].paragraph_format.keep_with_next = len(rows) > 1
                for run in cell.paragraphs[0].runs:
                    run.bold = True
            if font_size is not None:
                for run in cell.paragraphs[0].runs:
                    run.font.size = font_size


def add_code(doc, lines: list[str]) -> None:
    from docx.shared import Pt

    style = style_or_none(doc, "Source Code")
    for line in lines or [""]:
        paragraph = doc.add_paragraph()
        if style is not None:
            paragraph.style = style
        run = paragraph.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        paragraph.paragraph_format.space_after = Pt(0)


def render_markdown(doc, text: str, report: Report, table_style=None) -> None:
    lines = text.replace("\r\n", "\n").split("\n")
    table_style = table_style if table_style is not None else template_table_style(doc)
    i = 0
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            add_paragraph(doc, " ".join(part.strip() for part in buffer))
            buffer.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            fence = re.match(r"`+", stripped).group(0)
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                code.append(lines[i])
                i += 1
            add_code(doc, code)
            i += 1
            continue
        if not stripped:
            flush()
            i += 1
            continue
        heading = HEADING.match(line)
        if heading:
            flush()
            level = len(heading.group(1))
            style = style_or_none(doc, f"Heading {level}")
            paragraph = doc.add_paragraph()
            if style is None:
                report.warn(f"szablon nie ma stylu nagłówka poziomu {level}; zapisano pogrubiony akapit")
                paragraph.add_run(heading.group(2)).bold = True
            else:
                paragraph.style = style
                add_inline(paragraph, heading.group(2))
            i += 1
            continue
        if "|" in stripped and i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1]):
            flush()
            rows = [split_row(line)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            add_table(doc, rows, table_style)
            continue
        image = IMAGE_LINE.match(line)
        if image:
            flush()
            add_image(doc, image.group(1), Path(image.group(2)), report)
            i += 1
            continue
        item = LIST_ITEM.match(line)
        if item:
            flush()
            numbered = item.group(2)[0].isdigit()
            level = min(len(item.group(1).expandtabs(4)) // 2, 2)
            name = ("List Number" if numbered else "List Bullet") + (f" {level + 1}" if level else "")
            if style_or_none(doc, name) is None:
                name = "List Number" if numbered else "List Bullet"
            if style_or_none(doc, name) is None:
                add_paragraph(doc, ("  " * level) + ("• " if not numbered else item.group(2) + " ") + item.group(3))
            else:
                add_paragraph(doc, item.group(3), name)
            i += 1
            continue
        if stripped.startswith(">"):
            flush()
            add_paragraph(doc, stripped.lstrip("> "), "Quote")
            i += 1
            continue
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush()
            i += 1
            continue
        buffer.append(line)
        i += 1
    flush()


def fill_placeholders(doc, values: dict[str, str]) -> int:
    """Zastępuje pola szablonu w treści, tabelach, nagłówkach i stopkach, zachowując formatowanie fragmentów."""
    from docx.text.run import Run

    def replace(paragraph, key, value) -> int:
        count, offset = 0, 0
        while True:
            # Także fragmenty w kontrolkach zawartości: tak zbudowane są gotowe strony tytułowe Worda.
            runs = [Run(r, None) for r in paragraph.iter(f"{W_NS}r")
                    if next(r.iterancestors(f"{W_NS}p"), None) is paragraph]
            start = "".join(run.text for run in runs).find(key, offset)
            if start < 0:
                return count
            end, position, first = start + len(key), 0, True
            for run in runs:
                run_start, run_end = position, position + len(run.text)
                position = run_end
                if run_end <= start or run_start >= end:
                    continue
                before = run.text[:max(start - run_start, 0)]
                after = run.text[end - run_start:] if run_end > end else ""
                run.text = before + (value if first else "") + after
                for control in run._r.iterancestors(f"{W_NS}sdt"):
                    # Kontrolka powiązana z właściwością dokumentu: Word przywróciłby starą wartość przy otwarciu.
                    for binding in control.findall(f"{W_NS}sdtPr/{W_NS}dataBinding"):
                        binding.getparent().remove(binding)
                first = False
            count += 1
            offset = start + len(value)

    containers = [doc.element.body]
    for section in doc.sections:
        containers += [part._element for part in (section.header, section.footer, section.first_page_header,
                       section.first_page_footer, section.even_page_header, section.even_page_footer)]
    total = 0
    for container in containers:
        for paragraph in list(container.iter(f"{W_NS}p")):  # także tabele, pola tekstowe i kontrolki
            for key, value in values.items():
                total += replace(paragraph, key, value)
    return total


# --- Strona tytułowa (dokument bez szablonu z treścią) ---------------------------------

TITLE_FIELDS = ("Projekt / system", "Projekt", "System")
TITLE_SUMMARY = ("Klient", "Wersja dokumentu", "Data", "Status", "Autor")


def split_title_block(text: str) -> tuple[str | None, list[list[str]], str]:
    """Tytuł (pierwszy nagłówek #), metryczka (tabela tuż pod nim) i reszta dokumentu."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = next((i for i, line in enumerate(lines) if re.match(r"^#\s+\S", line)), None)
    if start is None:
        return None, [], text
    title = lines[start][1:].strip()
    i = start + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        if not TABLE_RULE.match(lines[i]):
            rows.append(split_row(lines[i]))
        i += 1
    return title, rows, "\n".join(lines[:start] + lines[i:])


def add_field(paragraph, instruction: str, placeholder: str = "") -> None:
    """Pole Worda (np. TOC, PAGE); Word przelicza je przy otwarciu dokumentu."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    def run_with(child):
        run = OxmlElement("w:r")
        run.append(child)
        paragraph._p.append(run)

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run_with(begin)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    run_with(instr)
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    run_with(separate)
    if placeholder:
        text = OxmlElement("w:t")
        text.text = placeholder
        run_with(text)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run_with(end)


def has_page_header_or_footer(doc) -> bool:
    """Czy dokument ma już własny nagłówek lub stopkę strony (tekst, pole, tabela albo grafika)."""
    for section in doc.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer,
                     section.even_page_header, section.even_page_footer):
            if part.is_linked_to_previous:
                continue
            for node in part._element.iter():
                name = str(node.tag).rsplit("}", 1)[-1]
                if name in ("drawing", "pict", "object", "tbl", "instrText", "fldSimple") or (
                        name == "t" and (node.text or "").strip()):
                    return True
    return False


def add_title_page(doc, title: str, rows: list[list[str]], table_style=None) -> None:
    """Strona tytułowa, spis treści i stopka z numerem strony (pierwsza strona bez stopki).

    Własny nagłówek lub stopka szablonu zostają bez zmian: stopka FlowKit powstaje tylko, gdy nie ma żadnych.
    """
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    if len(rows) == 2 and len(rows[0]) > 2:
        # Metryczka pozioma (nazwy pól w nagłówku, wartości w jednym wierszu): zamiana na pary pole-wartość.
        rows = [["Pole", "Wartość"], *([name, value] for name, value in zip(rows[0], rows[1]))]
    values = {row[0]: row[1] for row in rows[1:] if len(row) >= 2}
    for _ in range(6):
        doc.add_paragraph()
    heading = doc.add_paragraph(title, style=style_or_none(doc, "Title"))
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle = next((values[k] for k in TITLE_FIELDS if values.get(k)), "")
    if subtitle:
        para = doc.add_paragraph(subtitle, style=style_or_none(doc, "Subtitle"))
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for _ in range(4):
        doc.add_paragraph()
    fields = rows[1:] if rows and [c.casefold() for c in rows[0][:2]] == ["pole", "wartość"] else rows
    if fields:
        # Metryczka na stronie tytułowej: bez wiersza nagłówka, nazwy pól pogrubione.
        add_table(doc, fields, table_style)
        table = doc.tables[-1]
        for r, row in enumerate(table.rows):
            for c, cell in enumerate(row.cells):
                for run in cell.paragraphs[0].runs:
                    run.bold = c == 0
    doc.add_page_break()
    toc = doc.add_paragraph("Spis treści", style=style_or_none(doc, "TOC Heading"))
    if toc.style is None or toc.style.name != "TOC Heading":
        for run in toc.runs:
            run.bold, run.font.size = True, Pt(16)
    add_field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u',
              "Spis treści uzupełni się po otwarciu dokumentu (Word: F9).")
    doc.add_page_break()
    if not has_page_header_or_footer(doc):
        section = doc.sections[0]
        section.different_first_page_header_footer = True
        footer = section.footer.paragraphs[0]
        footer.text = f"{title} · strona "
        footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_field(footer, "PAGE", "1")
    update_fields_on_open(doc)


def update_fields_on_open(doc) -> None:
    """Word pyta przy otwarciu o aktualizację pól, więc spis treści i numery stron są od razu aktualne."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)


TOC_TITLES = {"spis treści", "table of contents", "contents"}


def is_page_break(element) -> bool:
    """Element kończy stronę: podział strony, koniec sekcji albo gotowa strona tytułowa Worda."""
    if any(br.get(f"{W_NS}type") == "page" for br in element.iter(f"{W_NS}br")):
        return True
    if any(True for _ in element.iter(f"{W_NS}sectPr")):
        return True
    return any("cover" in str(g.get(f"{W_NS}val")).casefold() for g in element.iter(f"{W_NS}docPartGallery"))


def front_matter(doc) -> list:
    """Elementy szablonu przed pierwszym rozdziałem (strona tytułowa, metryczka, spis treści) albo [].

    Początek szablonu jest stroną tytułową, gdy kończy się podziałem strony lub sekcji, ma akapit w stylu „Title”
    albo tabelę lub grafikę (metryczka, logo). Inaczej to zwykła treść szablonu i nie trafia do dokumentu.
    """
    names = {str(st.style_id): str(st.name).casefold() for st in doc.styles}
    title_style = style_or_none(doc, "Title")
    kept, breaks, titled, chapter = [], 0, False, None
    for child in doc.element.body:
        if child.tag == f"{W_NS}sectPr":
            break
        if child.tag == f"{W_NS}p":
            text = "".join(t.text or "" for t in child.iter(f"{W_NS}t")).strip()
            style = child.find(f"{W_NS}pPr/{W_NS}pStyle")
            style_id = style.get(f"{W_NS}val", "") if style is not None else ""
            heading = re.match(r"(heading|nagłówek)\s*\d", names.get(style_id, ""))
            if text == CONTENT_MARKER or (heading and text.casefold() not in TOC_TITLES):
                chapter = child
                break
            titled = titled or (title_style is not None and style_id == title_style.style_id and bool(text))
        kept.append(child)
        breaks = len(kept) if is_page_break(child) else breaks
    chapter_break = chapter is not None and chapter.find(f"{W_NS}pPr/{W_NS}pageBreakBefore") is not None
    if chapter is None:
        # Szablon bez rozdziałów i znacznika: stroną tytułową jest tylko część do ostatniego podziału strony.
        return kept[:breaks]
    designed = any(True for child in kept for _ in child.iter(f"{W_NS}tbl", f"{W_NS}drawing", f"{W_NS}pict"))
    return kept if breaks or titled or chapter_break or designed else []


def use_chapter_section(doc, front: list) -> None:
    """Ustawienia strony, nagłówek i stopka pierwszego rozdziału szablonu obowiązują w całym dokumencie.

    Word trzyma je na końcu sekcji, więc po usunięciu rozdziałów zostałyby ustawienia ostatniej sekcji szablonu,
    np. poziomego załącznika. Nagłówki i stopki dziedziczone z wcześniejszych sekcji są przepisywane wprost.
    """
    tag = f"{W_NS}sectPr"
    body = doc.element.body
    final = body.find(tag)
    if final is None:
        return
    sections = [s for child in body if child is not final for s in child.iter(tag)] + [final]
    index = min(sum(1 for child in front for _ in child.iter(tag)), len(sections) - 1)
    chapter = deepcopy(sections[index])
    kinds = (f"{W_NS}headerReference", f"{W_NS}footerReference")
    present = {(ref.tag, ref.get(f"{W_NS}type")) for ref in chapter if ref.tag in kinds}
    for previous in reversed(sections[:index]):
        for ref in previous:
            key = (ref.tag, ref.get(f"{W_NS}type"))
            if ref.tag in kinds and key not in present:
                present.add(key)
                chapter.insert(0, deepcopy(ref))
    body.replace(final, chapter)


def clear_body(doc, keep: list | None = None) -> None:
    use_chapter_section(doc, front_matter(doc))
    body = doc.element.body
    for child in list(body):
        if child.tag != f"{W_NS}sectPr" and not any(child is kept for kept in keep or []):
            body.remove(child)


def keep_title_page(doc, report: Report) -> bool:
    """Usuwa rozdziały szablonu, a zostawia jego stronę tytułową. Zwraca, czy szablon ją miał."""
    from docx.enum.text import WD_BREAK

    kept = front_matter(doc)
    following = kept[-1].getnext() if kept else None
    new_page = following is not None and following.find(f"{W_NS}pPr/{W_NS}pageBreakBefore") is not None
    had_content = any("".join(t.text or "" for t in child.iter(f"{W_NS}t")).strip() for child in doc.element.body)
    clear_body(doc, kept)
    if not kept:
        if had_content:
            report.warn("nie rozpoznano strony tytułowej w szablonie (brak podziału strony, stylu „Title”, tabeli "
                        "i grafiki przed pierwszym rozdziałem): zostały same style. Jeśli szablon ją ma, użyj --template ze znacznikiem "
                        f"{CONTENT_MARKER}; jeśli nie, użyj --title-page")
        return False
    if new_page:
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    if any("TOC" in (field.text or "") for field in doc.element.body.iter(f"{W_NS}instrText")):
        update_fields_on_open(doc)
    report.note("Strona tytułowa szablonu: zachowana (wszystko przed pierwszym rozdziałem).")
    return True


def warn_repeated_title(text: str, report: Report) -> None:
    first = next((line for line in text.splitlines() if line.strip()), "")
    if re.match(r"^#\s+\D", first) and len(re.findall(r"(?m)^#\s+\S", text)) == 1 and re.search(r"(?m)^##\s", text):
        report.warn("tytuł z Markdown („# …”) powtarza stronę tytułową szablonu: zacznij Markdown od pierwszego "
                    "rozdziału, a tytuł i metryczkę wpisz przez --set")


def convert_python_docx(source_text: str, output: Path, reference: Path | None, template: Path | None,
                        report: Report, values: dict[str, str] | None = None, title_page: bool = False,
                        styles_only: bool = False) -> bool:
    """Zapisuje dokument. Zwraca, czy strona tytułowa powstała z Markdown (--title-page)."""
    from docx import Document

    generated = False

    def fill(doc) -> None:
        if values:
            report.note(f"Pola szablonu: wypełniono {fill_placeholders(doc, values)} wystąpień ({len(values)} pól).")

    if template is not None:
        doc = Document(str(template))
        if front_matter(doc):
            warn_repeated_title(source_text, report)
        fill(doc)  # przed dodaniem treści: pola wypełniane są tylko w szablonie
        body = doc.element.body
        before = list(body)  # trzymamy referencje, więc porównanie obiektów lxml jest stabilne
        render_markdown(doc, source_text, report)
        created = [child for child in body if child not in before and not child.tag.endswith("}sectPr")]
        marker = next((p for p in doc.paragraphs if p.text.strip() == CONTENT_MARKER), None)
        if marker is not None:
            for element in created:
                marker._p.addprevious(element)
            marker._p.getparent().remove(marker._p)
        else:
            report.note(f"Brak znacznika {CONTENT_MARKER} w szablonie: treść dodana na końcu szablonu.")
    else:
        # Kopia szablonu bez rozdziałów: zostają strona tytułowa, style, numeracja, motyw, nagłówki, stopki
        # i ustawienia stron. --title-page nie zastępuje strony tytułowej szablonu: robi to tylko z --styles-only.
        doc = Document(str(reference)) if reference is not None else Document()
        table_style = template_table_style(doc)
        if reference is not None:
            if styles_only:
                clear_body(doc)
            elif keep_title_page(doc, report):
                if title_page:
                    title_page = False
                    report.note("--title-page pominięto: szablon ma własną stronę tytułową. Tytuł i metryczkę wpisz "
                                "przez --set.")
                warn_repeated_title(source_text, report)
        fill(doc)  # strona tytułowa, nagłówki i stopki szablonu
        if title_page:
            title, rows, source_text = split_title_block(source_text)
            if title is None:
                report.warn("--title-page: brak tytułu (# …) w dokumencie, strona tytułowa pominięta")
            else:
                own = has_page_header_or_footer(doc)
                add_title_page(doc, title, rows, table_style)
                generated = True
                if own:
                    report.note("Nagłówek i stopka szablonu: zachowane.")
                report.note(f"Strona tytułowa: „{title}”, metryczka {max(len(rows) - 1, 0)} pól, spis treści.")
        render_markdown(doc, source_text, report, table_style)
    if template is not None or reference is not None:
        headings = [s.name for s in (style_or_none(doc, f"Heading {n}") for n in (1, 2, 3)) if s is not None]
        table = template_table_style(doc)
        report.note(f"Style szablonu: nagłówki {', '.join(headings) or 'brak'}; tabele {table.name if table else 'brak'}; "
                    f"stylów w dokumencie: {len(doc.styles)}.")
    doc.save(str(output))
    return generated


# --- Główny przebieg ------------------------------------------------------------------

def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="md-to-docx", description="Markdown → DOCX (lokalnie).")
    parser.add_argument("input_md", type=Path)
    parser.add_argument("output_docx", type=Path)
    parser.add_argument("--reference-doc", type=Path)
    parser.add_argument("--styles-only", action="store_true",
                        help="z --reference-doc: same style, bez strony tytułowej szablonu")
    parser.add_argument("--template", type=Path)
    parser.add_argument("--engine", choices=("auto", "pandoc", "python-docx"), default="auto")
    parser.add_argument("--keep-images", action="store_true")
    parser.add_argument("--pdf", action="store_true", help="podgląd PDF przez LibreOffice, gdy jest dostępny")
    parser.add_argument("--title-page", action="store_true",
                        help="strona tytułowa z tytułu i metryczki, spis treści i numery stron (bez --template)")
    parser.add_argument("--set", action="append", default=[], metavar="POLE=WARTOŚĆ",
                        help="wypełnia pole szablonu, np. --set \"[TYTUŁ]=Analiza zmian\" (powtarzalne)")
    return parser.parse_args(argv)


def placeholder_values(items: list[str]) -> dict[str, str]:
    values = {}
    for item in items:
        key, separator, value = item.partition("=")
        if not separator or not key:
            raise ValueError(f"--set wymaga postaci POLE=WARTOŚĆ: {item}")
        values[key] = value
    return values


def validate(args: argparse.Namespace) -> str | None:
    if args.input_md.suffix.lower() not in (".md", ".markdown", ".txt"):
        return "plik wejściowy musi mieć rozszerzenie .md"
    if not args.input_md.is_file():
        return f"brak pliku: {args.input_md}"
    if args.output_docx.suffix.lower() != ".docx":
        return "plik wynikowy musi mieć rozszerzenie .docx"
    if args.output_docx.resolve() == args.input_md.resolve():
        return "plik wynikowy nie może nadpisać źródła"
    for option in ("reference_doc", "template"):
        path = getattr(args, option)
        if path is not None and (path.suffix.lower() not in (".docx", ".dotx") or not path.is_file()):
            return f"--{option.replace('_', '-')} wymaga istniejącego pliku .docx lub .dotx"
        if path is not None and path.resolve() == args.output_docx.resolve():
            return "plik wynikowy nie może nadpisać szablonu"
    if args.template is not None and args.reference_doc is not None:
        return "użyj --template albo --reference-doc, nie obu naraz"
    if args.styles_only and args.reference_doc is None:
        return "--styles-only wymaga --reference-doc"
    if args.title_page and args.template is not None:
        return "--title-page jest dla dokumentu bez szablonu z treścią: strona tytułowa pochodzi z --template"
    if args.title_page and args.engine == "pandoc":
        return "--title-page wymaga silnika python-docx"
    if (args.template is not None or args.set) and args.engine == "pandoc":
        return "--template i --set wymagają silnika python-docx"
    try:
        placeholder_values(args.set)
    except ValueError as error:
        return str(error)
    if not args.output_docx.parent.resolve().is_dir():
        return f"brak katalogu wynikowego: {args.output_docx.parent}"
    return None


def choose_engine(args: argparse.Namespace) -> tuple[str | None, str | None]:
    has_docx = importlib.util.find_spec("docx") is not None
    pandoc = pandoc_path()
    if args.template is not None or args.set or args.title_page or args.engine == "python-docx":
        return ("python-docx", None) if has_docx else (None, None)
    if args.engine == "pandoc":
        return ("pandoc", pandoc) if pandoc else (None, None)
    # Z szablonem dokument powstaje na kopii szablonu: komplet stylów, numeracja, nagłówki, stopki i motyw.
    # Pandoc przejmuje z --reference-doc tylko część stylów, więc jest wtedy drugim wyborem.
    order = ("python-docx", "pandoc") if args.reference_doc is not None else ("pandoc", "python-docx")
    for engine in order:
        if engine == "python-docx" and has_docx:
            return engine, None
        if engine == "pandoc" and pandoc:
            return engine, pandoc
    return None, None


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
HEADING_STYLE = re.compile(r"(?:heading|nag\w*?)\s*(\d)", re.I)


def markdown_structure(text: str) -> dict[str, int]:
    """Liczba nagłówków, tabel i obrazów w Markdown (poza blokami kodu)."""
    counts = {"nagłówki": 0, "tabele": 0, "obrazy": 0}
    lines, fenced = text.replace("\r\n", "\n").split("\n"), False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if HEADING.match(line):
            counts["nagłówki"] += 1
        if "|" in line and i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1]):
            counts["tabele"] += 1
        counts["obrazy"] += sum(1 for m in IMAGE.finditer(line) if not m.group(2).lower().endswith(".svg"))
    return counts


def docx_structure(path: Path) -> tuple[dict[str, int], int]:
    """Liczba nagłówków, tabel i obrazów w DOCX oraz liczba części nagłówków i stopek stron."""
    import xml.etree.ElementTree as ET

    with zipfile.ZipFile(path) as archive:
        body = ET.fromstring(archive.read("word/document.xml"))
        parts = sum(1 for n in archive.namelist() if re.match(r"word/(header|footer)\d*\.xml$", n))
    headings = 0
    for paragraph in body.iter(f"{W_NS}p"):
        style = paragraph.find(f"{W_NS}pPr/{W_NS}pStyle")
        if style is not None and HEADING_STYLE.search(style.get(f"{W_NS}val", "")):
            headings += 1
    counts = {"nagłówki": headings, "tabele": sum(1 for _ in body.iter(f"{W_NS}tbl")),
              "obrazy": sum(1 for _ in body.iter(f"{W_NS}drawing"))}
    return counts, parts


def verify_output(text: str, output: Path, template: Path | None, report: Report) -> bool:
    """Ponowne otwarcie wyniku i porównanie struktury z Markdown oraz z szablonem (nagłówki i stopki stron)."""
    try:
        found, parts = docx_structure(output)
    except Exception as error:  # uszkodzony plik wynikowy
        report.warn(f"kontrola DOCX: nie można ponownie otworzyć wyniku: {error}")
        return False
    expected = markdown_structure(text)
    base = {"nagłówki": 0, "tabele": 0, "obrazy": 0}
    template_parts = 0
    if template is not None:
        base, template_parts = docx_structure(template)
    ok = True
    details = []
    for key, value in expected.items():
        # W trybie --template wynik zawiera też elementy szablonu; przy --reference-doc zostaje z niego tylko strona tytułowa.
        minimum = value + (base[key] if template is not None and key != "nagłówki" else 0)
        status = "PASS" if found[key] >= minimum else "FAIL"
        ok = ok and status == "PASS"
        details.append(f"{key} {found[key]}/{minimum} {status}")
    if template_parts and parts < template_parts:
        ok = False
        details.append(f"nagłówki/stopki stron {parts}/{template_parts} FAIL")
    report.note(f"Kontrola DOCX: {'; '.join(details)} — {'PASS' if ok else 'FAIL'}")
    return ok


def export_pdf(output: Path, report: Report) -> None:
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office is None:
        report.note("Podgląd PDF: NOT_RUN (brak LibreOffice: soffice). Sprawdź dokument wizualnie w Word.")
        return
    try:
        result = subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", str(output.parent), str(output)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                timeout=RENDER_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        report.warn("podgląd PDF: przekroczono czas (UNKNOWN)")
        return
    pdf = output.with_suffix(".pdf")
    if result.returncode == 0 and pdf.exists():
        report.note(f"Podgląd PDF: PASS — {pdf}")
    else:
        report.warn(f"podgląd PDF: FAIL — {result.stdout.decode('utf-8', 'replace').strip()[-300:]}")


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    problem = validate(args)
    if problem:
        print(f"BŁĄD: {problem}")
        return 1
    engine, pandoc = choose_engine(args)
    if engine is None:
        print("BRAK SILNIKA DOCX: zainstaluj python-docx (pip install python-docx) albo Pandoc "
              "(winget install JohnMacFarlane.Pandoc). Dokument pozostaje w Markdown.")
        return 3
    report = Report()
    report.note(f"Silnik: {engine}")
    source_dir = args.input_md.resolve().parent
    work_dir = Path(tempfile.mkdtemp(prefix="flowkit_md2docx_"))
    images_dir = work_dir / "diagrams"
    images_dir.mkdir()
    try:
        text = args.input_md.read_text(encoding="utf-8-sig")
        text = replace_mermaid(text, images_dir, report)
        text = resolve_images(text, source_dir, images_dir, report)
        reference = as_docx(args.reference_doc, work_dir) if args.reference_doc else None
        template = as_docx(args.template, work_dir) if args.template else None
        output = args.output_docx.resolve()
        generated = False
        if engine == "pandoc":
            if reference is not None and not args.styles_only:
                report.warn("Pandoc nie przenosi strony tytułowej szablonu, tylko style; zainstaluj python-docx "
                            "(pip install python-docx) albo użyj --engine python-docx")
            rendered = work_dir / "dokument.md"
            rendered.write_text(text, encoding="utf-8")
            convert_pandoc(pandoc, rendered, output, reference, [source_dir, images_dir])
        else:
            generated = convert_python_docx(text, output, reference, template, report, placeholder_values(args.set),
                                            args.title_page, args.styles_only)
        if args.keep_images and any(images_dir.iterdir()):
            keep = output.with_name(output.stem + "_diagrams")
            shutil.copytree(images_dir, keep, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.mmd"))
            report.note(f"Diagramy zachowane w: {keep}")
        # Tytuł z --title-page jest w stylu „Title”, nie nagłówka: kontrola liczy nagłówki bez niego.
        checked = split_title_block(text)[2] if generated else text
        verified = verify_output(checked, output, template, report)
        if args.pdf:
            export_pdf(output, report)
    except Exception as error:  # każdy błąd konwersji kończy się czytelnym komunikatem, bez śladu stosu
        print(f"BŁĄD: {error}")
        return 1
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    print(f"ZAPISANO: {output} (ostrzeżeń: {len(report.warnings)})")
    if not verified:
        print("KONTROLA: FAIL — dokument zapisany, ale jego struktura nie zgadza się ze źródłem; sprawdź go przed oddaniem.")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
