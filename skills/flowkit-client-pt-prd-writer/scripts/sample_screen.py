"""Odczytuje wygląd aplikacji z próbki interfejsu (zrzut PNG) i wypisuje gotowy blok 'style' dla makiety.

Użycie (każdy obszar to x,y,szerokość,wysokość w pikselach całego zrzutu):
  python sample_screen.py zrzut.png --page 0,50,20,300 --card 40,120,400,8
      --card-head 40,75,300,30 --field 45,149,323,32 --button 45,450,71,32
      --label "Kontrahent=45,129,120,16" --text "Zapisz=60,455,45,20"

  --field, --button  pole i przycisk główny razem z krawędzią, bez etykiety
  --label            etykieta pola: dokładny tekst i obszar, w którym jest tylko ten tekst
  --text             tekst w kontrolce lub zwykły tekst ekranu (wielkość pisma, a poza przyciskiem także kolor)
Podaj tylko obszary, które są na zrzucie. Wynik sprawdź na rysunku: wielkość pisma jest szacowana.
Kody wyjścia: 0 = sukces, 1 = błędne dane, 3 = brak Pillow.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_core import open_pixels  # noqa: E402

TOLERANCE = 24
DESCENDERS = set("gjpqyąęQ,;")
ASCENT, DESCENT, X_HEIGHT = 0.72, 0.21, 0.52  # udział w wielkości pisma, typowy dla czcionek bezszeryfowych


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
    for name in ("page", "card", "card-head", "field", "button"):
        parser.add_argument(f"--{name}", type=parse_box)
    for name in ("label", "text"):
        parser.add_argument(f"--{name}", type=parse_text)
    args = parser.parse_args()
    boxes = [b for b in (args.page, args.card, args.card_head, args.field, args.button) if b]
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
    for x, y, w, h in boxes:
        if x + w > image.width or y + h > image.height:
            print(f"BŁĄD: obszar {x},{y},{w},{h} wychodzi poza zrzut {image.width}x{image.height}")
            return 1
    try:
        style = sample(image, args)
    except ValueError as error:
        print(f"BŁĄD: {error}")
        return 1
    print(f"    style:  # odczytane ze zrzutu {args.image.name}")
    for key, value in style.items():
        print(f"      {key}: " + (f'"{value}"' if isinstance(value, str) else str(value)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
