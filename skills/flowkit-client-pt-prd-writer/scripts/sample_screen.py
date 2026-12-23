"""Odczytuje wygląd aplikacji z próbki interfejsu (zrzut PNG): blok 'style' dla makiety i wymiary tabeli.

Użycie (każdy obszar to x,y,szerokość,wysokość w pikselach całego zrzutu):
  python sample_screen.py zrzut.png --page 0,50,20,300 --card 40,120,400,8
      --card-head 40,75,300,30 --field 45,149,323,32 --button 45,450,71,32
      --label "Kontrahent=45,129,120,16" --text "Zapisz=60,455,45,20"

  --field, --button  pole i przycisk główny razem z krawędzią, bez etykiety
  --label            etykieta pola: dokładny tekst i obszar, w którym jest tylko ten tekst
  --table            tabela od nagłówka do ostatniego wiersza: wypisuje pola 'table', 'head', 'row' i 'like'
                     węzła 'table-column' oraz granice kolumn i wierszy
  --crop             wycinek z 'screen.crop': wymiary tabeli są wtedy w pikselach wycinka, jak w modelu
  --text             tekst w kontrolce lub zwykły tekst ekranu (wielkość pisma, a poza przyciskiem także kolor)
Podaj tylko obszary, które są na zrzucie. Wynik sprawdź na rysunku: wielkość pisma jest szacowana.
Kody wyjścia: 0 = sukces, 1 = błędne dane, 3 = brak Pillow.
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_core import blank_runs, open_pixels  # noqa: E402

TOLERANCE = 24
DESCENDERS = set("gjpqyąęQ,;")
ASCENT, DESCENT, X_HEIGHT = 0.72, 0.21, 0.52  # udział w wielkości pisma, typowy dla czcionek bezszeryfowych

EDGE_STEP = 4  # różnica koloru sąsiednich pikseli, od której liczy się granica (linie tabel bywają bardzo jasne)
EDGE_SHARE = 0.6  # część długości tabeli, na której granica musi być widoczna; tekst tylu pikseli nie zajmuje
SNAP = 6  # tyle pikseli może się mylić podany obszar tabeli
MIN_GAP = 10  # węższy pusty pas to odstęp między słowami, nie między kolumnami


def parse_box(value: str) -> tuple[int, int, int, int]:
    parts = value.split(",")
    if len(parts) != 4 or not all(re.fullmatch(r"\s*\d+\s*", p) for p in parts) or int(parts[2]) < 1 or int(parts[3]) < 1:
        raise argparse.ArgumentTypeError(f"obszar '{value}' musi mieć postać x,y,szerokość,wysokość")
    return tuple(int(p) for p in parts)


def parse_text(value: str) -> tuple[str, tuple[int, int, int, int]]:
    text, _, box = value.rpartition("=")
    if not text.strip():
        raise argparse.ArgumentTypeError(f"'{value}' musi mieć postać \"Tekst=x,y,szerokość,wysokość\"")
    return text.strip(), parse_box(box)


def distance(a, b) -> int:
    return max(abs(x - y) for x, y in zip(a, b))


def to_hex(color) -> str:
    return "#{:02X}{:02X}{:02X}".format(*color)


def main_color(image, box) -> tuple[int, int, int]:
    x, y, w, h = box
    return max(image.crop((x, y, x + w, y + h)).getcolors(w * h))[1]


def inner(box, margin: int):
    x, y, w, h = box
    margin = min(margin, (w - 1) // 2, (h - 1) // 2)
    return x + margin, y + margin, w - 2 * margin, h - 2 * margin


def control(image, box) -> dict:
    """Kolor wnętrza, kolor krawędzi, zaokrąglenie i wysokość pola albo przycisku."""
    x, y, w, h = box
    fill = main_color(image, inner(box, max(2, h // 8)))
    middle = (x + w // 4, w // 2)
    # Krawędź: skrajny wiersz obszaru na środkowym odcinku, poza zaokrągleniem.
    border = main_color(image, (middle[0], y, middle[1], 1))
    return {"fill": to_hex(fill), "border": to_hex(border), "radius": corner_radius(image, box, border), "height": h}


def corner_radius(image, box, border) -> int:
    """Promień rogu z brakującej części krawędzi w skrajnym wierszu; uwzględnia wygładzone piksele."""
    x, y, w, h = box
    outside = image.getpixel((max(0, x - 1), max(0, y - 1)))
    span = distance(outside, border)
    if span <= TOLERANCE:
        return 0  # tło ma kolor krawędzi: zaokrąglenia nie widać
    limit = min(w, h) // 2
    missing = sum(min(1.0, distance(image.getpixel((x + i, y)), border) / span) for i in range(limit))
    # Łuk o promieniu r odsłania w skrajnym wierszu około r - 2/3 * sqrt(2r) piksela.
    return min(range(limit + 1), key=lambda r: abs(r - 2 / 3 * (2 * r) ** 0.5 - missing) if r else missing)


def text_look(image, text: str, box) -> dict:
    """Kolor i szacowana wielkość pisma; znany tekst mówi, które litery wystają nad i pod wiersz."""
    x, y, w, h = box
    background = main_color(image, box)
    area = image.crop((x, y, x + w, y + h))
    pixels = [(n, c) for n, c in area.getcolors(w * h) if distance(c, background) > TOLERANCE]
    if not pixels:
        raise ValueError(f"w obszarze tekstu '{text}' nie ma tekstu: popraw współrzędne")
    # Wygładzanie subpikselowe barwi krawędzie liter: kolor pisma to w każdym kanale wartość najdalsza od tła.
    ink = tuple(max((c[k] for _n, c in pixels), key=lambda v: abs(v - background[k])) for k in range(3))
    limit = distance(ink, background) / 3
    rows = [r for r in range(h) if any(distance(area.getpixel((c, r)), background) > limit for c in range(w))]
    if rows[0] == 0 and rows[-1] == h - 1:
        raise ValueError(f"obszar tekstu '{text}' jest za ciasny albo obejmuje krawędź: tekst ma mieć nad lub pod sobą tło")
    tall = any(c.isupper() or c.isdigit() or c in "bdfhkltłćńóśźżij" for c in text)
    share = (ASCENT if tall else X_HEIGHT) + (DESCENT if DESCENDERS & set(text) else 0)
    return {"ink": to_hex(ink), "size": round((rows[-1] - rows[0] + 1) / share)}


def table_lines(image, box, vertical: bool) -> list[tuple[int, int]]:
    """Linie i granice tła biegnące przez tabelę: (pierwszy piksel, pierwszy piksel za linią); bez linii oba są równe."""
    from PIL import Image, ImageChops

    x, y, w, h = box
    if vertical:
        start, length = x - SNAP, w + 2 * SNAP + 1
        area, before, size = (start, y, start + length, y + h), (start - 1, y, start + length - 1, y + h), (length, 1)
    else:
        start, length = y - SNAP, h + 2 * SNAP + 1
        area, before, size = (x, start, x + w, start + length), (x, start - 1, x + w, start + length - 1), (1, length)
    red, green, blue = ImageChops.difference(image.crop(area), image.crop(before)).split()
    steps = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda v: 255 if v > EDGE_STEP else 0)
    shares = steps.resize(size, Image.Resampling.BOX).tobytes()
    lines: list[tuple[int, int]] = []
    for position in (start + i for i, share in enumerate(shares) if share >= 255 * EDGE_SHARE):
        if lines and position - lines[-1][1] <= 3:
            lines[-1] = (lines[-1][0], position)
        else:
            lines.append((position, position))
    return lines


def table_bands(lines: list[tuple[int, int]], start: int, end: int) -> tuple[int, int, list[tuple[int, int]]]:
    """Początek i koniec tabeli dosunięte do jej krawędzi oraz pasy między liniami (początek, koniec)."""
    first = min((line for line in lines if abs(line[0] - start) <= SNAP), key=lambda v: abs(v[0] - start), default=(start, start))
    last = min((line for line in lines if abs(line[1] - end) <= SNAP), key=lambda v: abs(v[1] - end), default=(end, end))
    inside = [line for line in lines if line[0] > first[1] and line[1] < last[0]]
    edges = [first, *inside, last]
    return first[0], last[1], [(a[1], b[0]) for a, b in zip(edges, edges[1:]) if b[0] > a[1]]


def split_at_gaps(gaps: list[tuple[int, int]], start: int, end: int) -> list[tuple[int, int]]:
    """Pasy rozdzielone środkami pustych miejsc; puste miejsce przy krawędzi tabeli niczego nie dzieli."""
    cuts = [a + width // 2 for a, width in gaps if a > start and a + width < end]
    return list(zip([start, *cuts], [*cuts, end]))


def column_gaps(image, box) -> list[tuple[int, int]]:
    """Pasy tła między kolumnami tabeli bez linii. Jednolity element (np. kolorowa etykieta statusu) to treść, nie tło."""
    x, y, w, h = box
    looks: dict[bytes, list[tuple[int, int]]] = {}
    for start, width in blank_runs(image, box):
        looks.setdefault(image.crop((x + start, y, x + start + 1, y + h)).tobytes(), []).append((x + start, width))
    background = max(looks.values(), key=lambda runs: sum(width for _x, width in runs), default=[])
    return [run for run in background if run[1] >= MIN_GAP]


def text_rows(image, columns, top: int, bottom: int) -> list[tuple[int, int]]:
    """Wiersze tabeli bez linii: granica w połowie odstępu między wierszami tekstu."""
    def blank(y: int) -> bool:
        return all(distance(low, high) <= TOLERANCE for a, b in columns
                   for low, high in [zip(*image.crop((a, y, b, y + 1)).getextrema())])

    gaps, start = [], None
    for y in range(top, bottom + 1):
        if y < bottom and blank(y):
            start = y if start is None else start
        elif start is not None:
            if y - start >= 4:
                gaps.append((start, y - start))
            start = None
    return split_at_gaps(gaps, top, bottom)


def measure_table(image, box) -> dict:
    """Granice kolumn i wierszy w pikselach zrzutu; 'guessed' wymienia to, co wynika z odstępów, a nie z linii."""
    guessed = []
    left, right, columns = table_bands(table_lines(image, box, True), box[0], box[0] + box[2])
    top, bottom, rows = table_bands(table_lines(image, box, False), box[1], box[1] + box[3])
    if len(columns) < 2:
        columns = split_at_gaps(column_gaps(image, (left, top, right - left, bottom - top)), left, right)
        guessed.append("kolumny")
    if len(columns) < 2:
        raise ValueError("w obszarze tabeli nie widać granic kolumn: obejmij nagłówek i wypełnione wiersze")
    if len(rows) < 3:  # bez linii między wierszami; granica pod nagłówkiem może być widoczna
        head = rows[:1] if len(rows) == 2 else []
        rows = head + text_rows(image, columns, rows[-1][0] if head else top, bottom)
        guessed.append("wiersze")
    if len(rows) < 2:
        raise ValueError("w obszarze tabeli nie widać wierszy: obejmij nagłówek i co najmniej jeden wiersz")
    # Wiersz razem z linią pod nim, żeby kolejne wiersze się stykały; najczęstsza wysokość pomija wiersz filtra.
    starts = [top, *(start for start, _end in rows[1:]), bottom]
    bands = [(a, b - a) for a, b in zip(starts, starts[1:])]
    return {"box": (left, top, right - left, bottom - top), "columns": [(a, b - a) for a, b in columns], "rows": bands,
            "row": statistics.multimode(height for _y, height in bands[1:])[0], "guessed": guessed}


def table_report(found: dict, crop) -> list[str]:
    """Wiersze YAML do węzła 'table-column'; współrzędne względem wycinka, gdy go podano."""
    dx, dy = crop[:2] if crop else (0, 0)
    x, y, w, h = found["box"]
    if crop and not (x >= dx and y >= dy and x + w <= dx + crop[2] and y + h <= dy + crop[3]):
        raise ValueError("tabela wychodzi poza wycinek z --crop")
    like_x, like_w = found["columns"][-1]
    scope = "wycinka" if crop else "całego zrzutu (podaj --crop, gdy model ma 'screen.crop')"
    lines = [f"    # tabela: y {y - dy}, wysokość {h}; piksele {scope}", f"      table: [{x - dx}, {w}]",
             f"      head: {found['rows'][0][1]}", f"      row: {found['row']}",
             f"      like: [{like_x - dx}, {like_w}]  # ostatnia kolumna; możesz wybrać inną z listy",
             "    # kolumny [x, szerokość]: " + ", ".join(f"[{a - dx}, {b}]" for a, b in found["columns"]),
             "    # wiersze [y, wysokość]: " + ", ".join(f"[{a - dy}, {b}]" for a, b in found["rows"])]
    if found["guessed"]:
        lines.append(f"    # UWAGA: {' i '.join(found['guessed'])} bez widocznych linii, granice szacowane z odstępów: "
                     "sprawdź je na zrzucie")
    return lines


def sample(image, args) -> dict:
    style: dict = {}
    for key, box in (("page", args.page), ("card", args.card), ("card_head", args.card_head)):
        if box:
            style[key] = to_hex(main_color(image, box))
    if args.field:
        look = control(image, args.field)
        style |= {"field": look["fill"], "border": look["border"], "control_radius": look["radius"],
                  "control_height": look["height"]}
    if args.button:
        look = control(image, args.button)
        style["primary"] = look["fill"]
        style.setdefault("control_radius", look["radius"])
    if args.label:
        look = text_look(image, *args.label)
        style |= {"label_ink": look["ink"], "label_size": look["size"]}
    if args.text:
        look = text_look(image, *args.text)
        style["font_size"] = look["size"]
        x, y, _w, _h = args.text[1]
        in_button = args.button and args.button[0] <= x <= args.button[0] + args.button[2] \
            and args.button[1] <= y <= args.button[1] + args.button[3]
        style["on_primary" if in_button else "ink"] = look["ink"]
    return style


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", type=Path)
    for name in ("page", "card", "card-head", "field", "button", "table", "crop"):
        parser.add_argument(f"--{name}", type=parse_box)
    for name in ("label", "text"):
        parser.add_argument(f"--{name}", type=parse_text)
    args = parser.parse_args()
    boxes = [b for b in (args.page, args.card, args.card_head, args.field, args.button, args.table) if b]
    boxes += [t[1] for t in (args.label, args.text) if t]
    if not boxes:
        parser.error("podaj co najmniej jeden obszar, np. --field 45,149,323,32")
    if not args.image.is_file():
        print(f"BŁĄD: brak pliku {args.image}")
        return 1
    image = open_pixels(args.image)
    if image is None:
        print("BRAK Pillow: zainstaluj pillow albo odczytaj kolory z kodu aplikacji.")
        return 3
    for x, y, w, h in [*boxes, *([args.crop] if args.crop else [])]:
        if x + w > image.width or y + h > image.height:
            print(f"BŁĄD: obszar {x},{y},{w},{h} wychodzi poza zrzut {image.width}x{image.height}")
            return 1
    try:
        style = sample(image, args)
        table = table_report(measure_table(image, args.table), args.crop) if args.table else []
    except ValueError as error:
        print(f"BŁĄD: {error}")
        return 1
    if style:
        print(f"    style:  # odczytane ze zrzutu {args.image.name}")
    for key, value in style.items():
        print(f"      {key}: " + (f'"{value}"' if isinstance(value, str) else str(value)))
    for line in table:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
