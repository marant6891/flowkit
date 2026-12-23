"""Model pośredni diagramu, motywy i pomiar tekstu (Documentation Diagrams Engine).

Moduł nie ma zależności poza PyYAML. Nie renderuje grafiki: patrz generate_diagram.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path

import yaml

from check_status_labels import lookup as english_status

MODEL_VERSION = "1.0"
UNKNOWN = "DO POTWIERDZENIA"

LAYERED_TYPES = {
    "architecture", "component", "flowchart", "state-machine", "er", "data-flow",
    "swimlane", "deployment", "dependency", "integration",
}
SEQUENCE_TYPES = {"sequence"}
TIMELINE_TYPES = {"timeline", "user-journey"}
MATRIX_TYPES = {"requirement-traceability", "security-matrix"}
MOCKUP_TYPES = {"screen-mockup"}
DIAGRAM_TYPES = LAYERED_TYPES | SEQUENCE_TYPES | TIMELINE_TYPES | MATRIX_TYPES | MOCKUP_TYPES

TYPE_LABELS = {
    "architecture": "Architektura", "component": "Komponenty", "flowchart": "Proces",
    "state-machine": "Stany i przejścia", "er": "Model danych", "data-flow": "Przepływ danych",
    "swimlane": "Proces i role", "deployment": "Wdrożenie", "dependency": "Zależności",
    "integration": "Integracje", "sequence": "Sekwencja", "timeline": "Oś czasu",
    "user-journey": "Ścieżka użytkownika", "requirement-traceability": "Śledzenie wymagań",
    "security-matrix": "Macierz uprawnień", "screen-mockup": "Makieta ekranu",
}

# Makieta ekranu: kontrolki, status elementu i pochodzenie miejsca nowego elementu.
CONTROL_TYPES = {"text-field", "select", "date", "checkbox", "button", "table", "label", "image",
                 "textarea", "radio"}
# Tylko w makiecie na zrzucie (screen.image): karta z wykresem lub listą, okno modalne i nowa kolumna
# wstawiona w tabelę ze zrzutu.
CONTAINER_TYPES = {"card", "modal"}
IMAGE_CONTROL_TYPES = CONTAINER_TYPES | {"table-column"}
MAX_NEW_COLUMNS_SHARE = 0.4  # nowe kolumny zajmują najwyżej tyle szerokości tabeli: dalej zrzut jest nieczytelny
CHART_PLACEHOLDERS = {"bar", "hbar", "doughnut", "none"}
BUTTON_VARIANTS = {"primary", "secondary"}
ELEMENT_STATUSES = {"existing", "new", "changed", "removed"}
PLACEMENTS = {"marked": "SRC", "described": "SRC", "proposed": "ASSUMPTION"}
PROPOSAL_TEXT = "Propozycja układu do akceptacji"
# Podstawa makiety: zrzut ekranu (domyślnie) albo kod widoku, gdy zrzutu nie ma (szkic z kodu).
SCREEN_BASES = {"screenshot", "code"}
# Wygląd aplikacji w 'screen.style'; inne pola nie mają wpływu na rysunek.
SCREEN_STYLE_KEYS = {"page", "card", "card_head", "border", "ink", "head_ink", "muted", "primary", "on_primary",
                     "placeholder", "field", "radius", "font", "font_size", "label_size", "label_weight",
                     "label_ink", "control_radius", "control_height"}
STYLE_NUMBERS = {"radius", "font_size", "label_size", "label_weight", "control_radius", "control_height"}
MODEL_FILES = ("image", "file", "icon", "style_from")  # pola modelu ze ścieżką względem jego katalogu
CODE_SKETCH_TEXT = "Szkic na podstawie kodu ekranu"
# Sekcja złożona wyłącznie z przycisków i grafik (np. pasek flag) może mieć do 6 kolumn.
COMPACT_TYPES = {"button", "image"}
# Urządzenie makiety bez zrzutu: okno (desktop) albo telefon (mobile).
SCREEN_DEVICES = {"desktop", "mobile"}
REQUIREMENT_RE = re.compile(r"^[A-Z]{1,6}-\d{1,4}$")
MOCKUP_BADGES = {"new": "Nowe", "changed": "Zmiana", "removed": "Usunięte"}

NODE_TYPES = {
    "application", "service", "database", "external", "actor", "queue", "process",
    "decision", "state", "start", "end", "entity", "step", "item", "participant",
}
DIRECTIONS = {"forward", "both", "none"}
THEMES = {"minimal-light", "minimal-dark", "full-editorial"}
SOURCE_RE = re.compile(r"^(SRC|ASSUMPTION|OPEN)-\d{3}$")
ID_RE = re.compile(r"^D-\d{2,3}$")
# Obraz i jego opisy zawierają wyłącznie informacje potwierdzone. Uwagi trafiają do pola remarks.
UNCERTAIN_RE = re.compile(
    r"\b(TBD|TBC|TODO|N/A|lorem ipsum)\b|\bdo\s+(potwierdzenia|ustalenia|uzgodnienia|wyjaśnienia|weryfikacji)\b"
    r"|\b(nieokreślon|nieustalon|niepotwierdzon|nieznan)\w*|\b(SRC|ASSUMPTION|OPEN|Q|REC)-\d{3}\b",
    re.IGNORECASE,
)
# Etykiety nie mogą przemycać mechanizmów bez źródła tylko przez brak pola "source".
MARKER_RE = re.compile(r"(SRC|ASSUMPTION|OPEN|Q|REC)-\d{3}|DO POTWIERDZENIA|Nie analizowano|Brak danych")

FONT_STACK = "'Segoe UI', 'Helvetica Neue', Arial, 'Liberation Sans', sans-serif"
MONO_STACK = "'Cascadia Mono', Consolas, 'DejaVu Sans Mono', monospace"
SERIF_STACK = "Georgia, 'Times New Roman', serif"

THEME_TOKENS = {
    "minimal-light": {
        "paper": "#FFFFFF", "paper2": "#F5F4F1", "node": "#FFFFFF", "ink": "#262A31",
        "muted": "#59616D", "rule": "#BFC4CB", "line": "#59616D", "accent": "#B4492F",
        "external": "#F1F0ED",
    },
    "minimal-dark": {
        "paper": "#1D2128", "paper2": "#272C35", "node": "#242932", "ink": "#ECEEF1",
        "muted": "#B3BBC7", "rule": "#535C69", "line": "#A5AEBB", "accent": "#EE9379",
        "external": "#2B313B",
    },
    "full-editorial": {
        "paper": "#FBF9F5", "paper2": "#F2EEE6", "node": "#FFFFFF", "ink": "#23262C",
        "muted": "#59606B", "rule": "#BDB9AF", "line": "#59606B", "accent": "#A8412A",
        "external": "#EFEBE3",
    },
}


class ModelError(ValueError):
    """Model diagramu jest niepoprawny; lista błędów w atrybucie ``errors``."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def sources_of(element: dict) -> list[str]:
    value = element.get("source")
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def load_model(path: str | Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("diagram"), dict):
        raise ModelError([f"{path}: plik musi zawierać główny klucz 'diagram'"])
    # Katalog modelu: względem niego szukamy zrzutu ekranu makiety (screen.image).
    model = data["diagram"]
    model["_dir"] = str(Path(path).resolve().parent)
    inherit_style(model, path)
    return model


def inherit_style(model: dict, path: str | Path) -> None:
    """'screen.style_from': wygląd aplikacji z innej makiety; własny 'screen.style' ma pierwszeństwo."""
    screen = model.get("screen") if isinstance(model.get("screen"), dict) else {}
    if not screen.get("style_from"):
        return
    source = Path(model["_dir"]) / str(screen["style_from"])
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
        style = data["diagram"]["screen"]["style"]
    except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError):
        style = None
    if not isinstance(style, dict) or not style:
        raise ModelError([f"{path}: 'screen.style_from: {screen['style_from']}' musi wskazywać istniejący model makiety "
                          "z wypełnionym 'screen.style' (ścieżka względem tego modelu)"])
    screen["style"] = {**style, **(screen.get("style") or {})}


def model_state(model: dict) -> dict:
    """Model bez pól pomocniczych, ze ścieżkami niezależnymi od katalogu (do porównań wersji i odcisku)."""
    folder = Path(model.get("_dir") or ".")

    def clean(value, key=""):
        if isinstance(value, dict):
            return {k: clean(v, k) for k, v in value.items() if not str(k).startswith("_")}
        if isinstance(value, list):
            return [clean(v) for v in value]
        if key in MODEL_FILES and isinstance(value, str) and value:
            return (folder / value).resolve().as_posix()
        return value

    return clean(model)


def model_digest(model: dict) -> str:
    """Odcisk treści modelu i użytych grafik; po zmianie zrzutu rysunek też jest nieaktualny."""
    state = model_state(model)
    files = []

    def strip(value, key=""):
        if isinstance(value, dict):
            return {k: strip(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [strip(v) for v in value]
        if key in MODEL_FILES and isinstance(value, str) and value:
            if key != "style_from" and Path(value).is_file():
                files.append(hashlib.sha256(Path(value).read_bytes()).hexdigest())
            return ""
        return value

    text = json.dumps(strip(state), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256((text + "".join(files)).encode("utf-8")).hexdigest()


def model_changes(old: dict, new: dict) -> list[str]:
    """Różnice między wersjami modelu, np. „nodes.nip.label: 'NIP' -> 'Numer NIP'”."""
    changes: list[str] = []

    def keyed(items: list) -> dict | None:
        ids = [i.get("id") if isinstance(i, dict) else None for i in items]
        return dict(zip(ids, items)) if all(ids) and len(set(ids)) == len(ids) else None

    def walk(a, b, where: str) -> None:
        if a == b:
            return
        if isinstance(a, list) and isinstance(b, list):
            left, right = keyed(a), keyed(b)
            if left is not None and right is not None:
                common = [k for k in left if k in right]
                if common != [k for k in right if k in left]:
                    changes.append(f"{where}: zmieniona kolejność elementów")
                a, b = left, right
        if isinstance(a, dict) and isinstance(b, dict):
            for key in list(a) + [k for k in b if k not in a]:
                path = f"{where}.{key}" if where else str(key)
                if key not in b:
                    changes.append(f"{path}: usunięto")
                elif key not in a:
                    changes.append(f"{path}: dodano" + ("" if isinstance(b[key], (dict, list)) else f" {b[key]!r}"))
                else:
                    walk(a[key], b[key], path)
            return
        changes.append(f"{where}: {a!r} -> {b!r}")

    walk(model_state(old), model_state(new), "")
    return changes


def old_names(old: dict, new: dict) -> list[str]:
    """Poprzednia etykieta zmienionego elementu, która została w opisach rysunku (np. w tekście alternatywnym)."""
    before = {n.get("id"): str(n.get("label") or "") for n in old.get("nodes") or []}
    labels = {str(n.get("label") or "") for n in new.get("nodes") or []}
    found = []
    for node in new.get("nodes") or []:
        name, current = before.get(node.get("id"), ""), str(node.get("label") or "")
        if not name or name == current or name in labels:
            continue
        for key in ("title", "purpose", "caption", "explanation", "alt"):
            # Nowa nazwa może zawierać starą („Kwota” -> „Kwota netto”): takie wystąpienia pomijamy.
            text = str(new.get(key) or "")
            if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text.replace(current, "")):
                found.append(f"pole '{key}' zawiera poprzednią nazwę '{name}' (teraz '{current}')")
    return found


def used_style_keys(model: dict) -> set[str]:
    """Pola 'screen.style', z których korzystają dorysowane elementy tej makiety."""
    nodes = model.get("nodes") or []
    if screen_image(model) is None:
        keys = {"page"} if screen_device(model) == "mobile" else set()
        for node in nodes:
            if node.get("type") == "button" and node.get("variant") == "primary" \
                    and node.get("status", "existing") == "existing":
                keys.add("primary")
            if node.get("hint"):
                keys.add("field")
        return keys
    keys = {"page"} if model["screen"].get("extend") else set()
    for node in nodes:
        ctype = node.get("type", "text-field")
        if node.get("status") == "removed":
            continue  # element jest na zrzucie, nic nie dorysowujemy w stylu aplikacji
        if ctype == "button":
            keys.add("primary")
        elif ctype == "label":
            keys.add("muted" if node.get("muted") else "ink")
        else:
            keys |= {"card", "border", "ink"}
            if ctype in CONTAINER_TYPES | {"table-column"}:
                keys.add("card_head")
    return keys


def style_warnings(models: list[dict]) -> list[str]:
    """Ryzyko niezgodności makiet z aplikacją: brak kolorów, nieznane pola i różne wartości między makietami."""
    warnings, seen = [], {}
    for model in models:
        if model.get("type") not in MOCKUP_TYPES or not isinstance(model.get("screen"), dict):
            continue
        name, style = model.get("id"), model["screen"].get("style") or {}
        missing = sorted(key for key in used_style_keys(model) if not style.get(key))
        if missing:
            warnings.append(f"{name}: brak w 'screen.style': {', '.join(missing)}. Nowe elementy mają domyślne kolory "
                            "zamiast kolorów aplikacji. Odczytaj je z kodu albo ze zrzutu")
        unknown = sorted(set(style) - SCREEN_STYLE_KEYS)
        if unknown:
            warnings.append(f"{name}: nieznane pola w 'screen.style' (bez wpływu na rysunek): {', '.join(unknown)}")
        if model["screen"].get("style_from"):
            continue  # różnica względem wskazanej makiety jest świadoma
        for key in sorted((SCREEN_STYLE_KEYS - STYLE_NUMBERS) & set(style)):  # piksele zależą od skali zrzutu
            first, value = seen.setdefault(key, (name, style[key]))
            if str(value).casefold() != str(style[key]).casefold():
                warnings.append(f"{name}: '{key}' ma wartość {style[key]}, a w {first} {value}. Dla tej samej aplikacji "
                                "użyj 'screen.style_from'")
    return warnings


def screen_image(model: dict) -> Path | None:
    """Ścieżka zrzutu ekranu makiety albo None (makieta szkicowa)."""
    screen = model.get("screen") if isinstance(model.get("screen"), dict) else {}
    if not screen.get("image"):
        return None
    return Path(model.get("_dir") or ".") / str(screen["image"])


def screen_basis(model: dict) -> str:
    screen = model.get("screen") if isinstance(model.get("screen"), dict) else {}
    return str(screen.get("basis") or "screenshot")


def screen_device(model: dict) -> str:
    screen = model.get("screen") if isinstance(model.get("screen"), dict) else {}
    return str(screen.get("device") or "desktop")


def control_icon(model: dict, node: dict) -> Path | None:
    """Ikona w polu z podpowiedzią (np. ikona użytkownika przy polu logowania) albo None."""
    if not node.get("icon"):
        return None
    return Path(model.get("_dir") or ".") / str(node["icon"])


def node_image(model: dict, node: dict) -> Path | None:
    """Plik grafiki kontrolki 'image' (PNG z zasobów aplikacji) albo None."""
    if node.get("type") != "image" or not node.get("file"):
        return None
    return Path(model.get("_dir") or ".") / str(node["file"])


def image_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path.name} nie jest plikiem PNG")
    return struct.unpack(">II", header[16:24])


def screen_frame(model: dict) -> tuple[list[int], int]:
    """Wycinek zrzutu [x, y, szerokość, wysokość] i dopisany obszar pod nim (px)."""
    screen = model["screen"]
    crop = screen.get("crop")
    if not crop:
        width, height = image_size(screen_image(model))
        crop = [0, 0, width, height]
    return [int(v) for v in crop], int(screen.get("extend") or 0)


def screen_inserts(model: dict) -> list[tuple[int, int]]:
    """Wolne miejsce rozsunięte na zrzucie: (y na wycinku, wysokość), od góry."""
    return sorted((int(i["y"]), int(i["height"])) for i in model["screen"].get("insert") or [])


def screen_segments(model: dict) -> list[tuple[int, int, int, bool]]:
    """Części ekranu od góry: (y na wycinku, y na rysunku, wysokość na rysunku, czy wstawione miejsce)."""
    (_x, _y, _w, height), _extend = screen_frame(model)
    segments, source, target = [], 0, 0
    for y, gap in screen_inserts(model):
        if y > source:
            segments.append((source, target, y - source, False))
            target += y - source
        segments.append((y, target, gap, True))
        source, target = y, target + gap
    if height > source:
        segments.append((source, target, height - source, False))
    return segments


def open_pixels(path: Path):
    """Zrzut jako obraz RGB z Pillow albo None, gdy biblioteki nie ma lub pliku nie da się odczytać."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            return image.convert("RGB")
    except OSError:
        return None


def busy_share(image, box: tuple[float, float, float, float]) -> float:
    """Udział pikseli różnych od koloru dominującego: 0 = gładkie tło."""
    x, y, w, h = (round(v) for v in box)
    area = image.crop((x, y, x + max(1, w), y + max(1, h)))
    colors = area.getcolors(area.width * area.height)
    main = max(colors)[1]
    differ = sum(n for n, color in colors if max(abs(a - b) for a, b in zip(color, main)) > 24)
    return differ / (area.width * area.height)


def coverage_warnings(model: dict) -> list[str]:
    """Nowy element na treści zrzutu albo miejsce wstawione w środku tekstu lub kontrolki."""
    if model.get("type") not in MOCKUP_TYPES or screen_image(model) is None:
        return []
    marked = [n for n in marked_elements(model) if n.get("status") == "new"
              and n.get("type") not in {"modal", "table-column"}]
    grown = [group for group in table_column_groups(model) if table_grow(group)]
    if not marked and not grown and not screen_inserts(model):
        return []
    name = model.get("id")
    image = open_pixels(screen_image(model))
    if image is None:
        return [f"{name}: kontrola zasłaniania zrzutu POMINIĘTA (brak Pillow albo uszkodzony plik): sprawdź to na PNG"]
    (cx, cy, cw, _ch), _extend = screen_frame(model)
    warnings = []
    for group in grown:
        (table_x, table_w), (_bx, y, _bw, h) = group[0]["table"], group[0]["box"]
        if busy_share(image, (cx + table_x + table_w, cy + y, table_grow(group), h)) > 0.004:
            warnings.append(f"{name}: 'grow' rozszerza tabelę na treść zrzutu; zmniejsz wartość")
    for y, _gap in screen_inserts(model):
        rows = [image.crop((cx, cy + row, cx + cw, cy + row + 1)).tobytes() for row in (max(0, y - 1), y)]
        differ = sum(max(abs(rows[0][i + k] - rows[1][i + k]) for k in range(3)) > 24 for i in range(0, 3 * cw, 3))
        if differ > cw * 0.005:
            warnings.append(f"{name}: 'insert' na y={y} przecina treść zrzutu; wybierz wiersz pikseli w odstępie "
                            "między elementami")
    for node in marked:
        x, y, w, h = node["box"]
        for source, target, height, inserted in screen_segments(model):
            top, bottom = max(y, target), min(y + h, target + height)
            if inserted or bottom - top < 1:
                continue
            if busy_share(image, (cx + x, cy + source + top - target, w, bottom - top)) > 0.004:
                warnings.append(f"{name}: '{node['label']}' zasłania treść zrzutu; przesuń 'box' albo zrób miejsce "
                                "przez 'screen.insert'")
                break
    return warnings


def _check_source(element: dict, where: str, errors: list[str], known_only: bool = True) -> None:
    refs = sources_of(element)
    if not refs:
        errors.append(f"{where}: brak pola 'source' (SRC-NNN, ASSUMPTION-NNN lub OPEN-NNN)")
    for ref in refs:
        if not SOURCE_RE.match(str(ref)):
            errors.append(f"{where}: niepoprawne oznaczenie źródła '{ref}'")
        elif known_only and not str(ref).startswith("SRC-"):
            errors.append(f"{where}: na obrazie mogą być tylko elementy potwierdzone SRC-NNN; "
                          f"przenieś {ref} do pola 'remarks'")


def _check_text(text: object, where: str, errors: list[str]) -> None:
    value = str(text or "")
    if UNCERTAIN_RE.search(value):
        errors.append(f"{where}: niepewna treść '{value}' nie może być na diagramie; przenieś ją do pola 'remarks'")


def validate_model(model: dict, mode: str = "working") -> list[str]:
    """Zwraca listę błędów merytorycznych modelu (pusta = model poprawny)."""
    errors: list[str] = []
    for key in ("id", "title", "type", "purpose", "caption", "explanation", "alt"):
        if not str(model.get(key) or "").strip():
            errors.append(f"brak wymaganego pola '{key}'")
    for key in ("title", "caption", "explanation", "alt"):
        _check_text(model.get(key), f"pole '{key}'", errors)
    if str(model.get("model_version")) != MODEL_VERSION:
        errors.append(f"'model_version' musi mieć wartość \"{MODEL_VERSION}\"")
    if model.get("id") and not ID_RE.match(str(model["id"])):
        errors.append(f"'id' musi mieć format D-01, otrzymano '{model['id']}'")
    dtype = model.get("type")
    if dtype not in DIAGRAM_TYPES:
        errors.append(f"nieobsługiwany typ diagramu '{dtype}'")
    section = (model.get("source") or {}).get("section") if isinstance(model.get("source"), dict) else None
    if not section:
        errors.append("brak 'source.section' (sekcja dokumentu, której dotyczy diagram)")
    theme = (model.get("output") or {}).get("theme", "minimal-light")
    if theme not in THEMES:
        errors.append(f"nieobsługiwany motyw '{theme}'")

    nodes = model.get("nodes") or []
    conns = model.get("connections") or []
    # Makieta bazowa: sam wycinek zrzutu, jeszcze bez nowych elementów.
    base = model.get("type") in MOCKUP_TYPES and screen_image(model) is not None
    if not nodes and not base:
        errors.append("diagram nie ma żadnych elementów ('nodes')")
    seen: set[str] = set()
    for i, node in enumerate(nodes):
        nid = node.get("id")
        where = f"węzeł '{nid or i}'"
        if not nid:
            errors.append(f"{where}: brak 'id'")
        elif nid in seen:
            errors.append(f"{where}: powielony identyfikator")
        seen.add(nid)
        if not str(node.get("label") or "").strip():
            errors.append(f"{where}: brak 'label'")
        allowed = (CONTROL_TYPES | IMAGE_CONTROL_TYPES if dtype in MOCKUP_TYPES and screen_image(model)
               else CONTROL_TYPES if dtype in MOCKUP_TYPES else NODE_TYPES)
        if node.get("type", "service") not in allowed:
            errors.append(f"{where}: nieznany typ '{node.get('type')}'"
                          + (f" (makieta: {', '.join(sorted(CONTROL_TYPES))})" if dtype in MOCKUP_TYPES else ""))
        _check_source(node, where, errors, known_only=not _is_proposed_element(model, node))
        for field in ("label", "sublabel", "date"):
            _check_text(node.get(field), where, errors)

    containers = {}
    for key in ("groups", "lanes"):
        for item in model.get(key) or []:
            containers[item.get("id")] = key
            _check_source(item, f"{key} '{item.get('id')}'", errors,
                          known_only=not (key == "groups" and _is_proposed_group(model, item)))
            _check_text(item.get("label"), f"{key} '{item.get('id')}'", errors)
    for node in nodes:
        for field, key in (("group", "groups"), ("lane", "lanes")):
            if node.get(field) and containers.get(node[field]) != key:
                errors.append(f"węzeł '{node.get('id')}': nieznane '{field}' = '{node[field]}'")
    if dtype == "swimlane":
        if not model.get("lanes"):
            errors.append("swimlane wymaga listy 'lanes'")
        for node in nodes:
            if not node.get("lane"):
                errors.append(f"węzeł '{node.get('id')}': swimlane wymaga pola 'lane'")
    if dtype in MATRIX_TYPES:
        for node in nodes:
            if node.get("axis") not in ("row", "column"):
                errors.append(f"węzeł '{node.get('id')}': macierz wymaga 'axis: row' lub 'axis: column'")

    if dtype in MOCKUP_TYPES:
        _validate_mockup(model, errors)

    for i, conn in enumerate(conns):
        where = f"połączenie {conn.get('from')}→{conn.get('to')}"
        for end in ("from", "to"):
            if conn.get(end) not in seen:
                errors.append(f"{where}: nieznany węzeł '{conn.get(end)}'")
        if conn.get("from") == conn.get("to") and dtype not in SEQUENCE_TYPES:
            errors.append(f"{where}: pętla własna jest obsługiwana tylko w diagramie sekwencji")
        direction = conn.get("direction", "forward")
        if direction not in DIRECTIONS:
            errors.append(f"{where}: niedozwolony kierunek '{direction}'; połączenie o nieznanym kierunku opisz w polu 'remarks'")
        if direction == "none" and dtype != "er" and dtype not in MATRIX_TYPES:
            errors.append(f"{where}: brak kierunku dozwolony tylko w ER i macierzach; "
                          "połączenie o nieznanym kierunku opisz w polu 'remarks'")
        _check_source(conn, where, errors)
        _check_text(conn.get("label"), where, errors)
    for i, note in enumerate(model.get("annotations") or []):
        _check_source(note, f"adnotacja {i + 1}", errors)
        _check_text(note.get("text"), f"adnotacja {i + 1}", errors)
    for i, remark in enumerate(model.get("remarks") or []):
        _check_source(remark, f"uwaga {i + 1}", errors, known_only=False)
        if not str(remark.get("text") or "").strip():
            errors.append(f"uwaga {i + 1}: brak pola 'text'")

    labelled = [(n.get(f), n) for n in nodes for f in ("label", "sublabel", "date")]
    labelled += [(c.get("label"), c) for c in conns]
    labelled += [(i.get("label"), i) for key in ("groups", "lanes") for i in model.get(key) or []]
    for text, _element in labelled:
        polish = english_status(str(text)) if text else None
        if polish:
            errors.append(f"użyj polskiej nazwy '{polish}' zamiast '{text}'")

    if mode == "final":
        errors.extend(final_mode_errors(model))
    return errors


def _box(value) -> list[float] | None:
    if isinstance(value, (list, tuple)) and len(value) == 4 and all(isinstance(v, (int, float)) for v in value):
        return [float(v) for v in value]
    return None


def _validate_screen_image(model: dict, image: Path, errors: list[str]) -> None:
    """Makieta na zrzucie: plik PNG, wycinek, położenie elementów w pikselach wycinka."""
    screen = model["screen"]
    if not image.is_file():
        errors.append(f"makieta: brak pliku zrzutu '{screen['image']}' (ścieżka względem modelu)")
        return
    try:
        width, height = image_size(image)
    except ValueError as error:
        errors.append(f"makieta: {error}")
        return
    crop = screen.get("crop")
    if crop is not None:
        box = _box(crop)
        if box is None or box[2] <= 0 or box[3] <= 0 or box[0] < 0 or box[1] < 0 \
                or box[0] + box[2] > width or box[1] + box[3] > height:
            errors.append(f"makieta: 'crop' musi mieć postać [x, y, szerokość, wysokość] w granicach zrzutu "
                          f"{width}x{height}")
            return
    extend = screen.get("extend", 0)
    if not isinstance(extend, int) or extend < 0:
        errors.append("makieta: 'extend' musi być liczbą całkowitą >= 0 (piksele dopisane pod zrzutem)")
        return
    (_x, _y, frame_w, frame_h), extend = screen_frame(model)
    inserts = screen.get("insert") or []
    if not isinstance(inserts, list) or not all(
            isinstance(i, dict) and all(isinstance(i.get(k), int) for k in ("y", "height"))
            and 0 < i["y"] < frame_h and i["height"] > 0 for i in inserts):
        errors.append("makieta: 'insert' to lista {y: wiersz wycinka, height: wysokość} w granicach wycinka")
        return
    if inserts and any(n.get("type") == "table-column" for n in model.get("nodes") or []):
        errors.append("makieta: 'insert' i 'table-column' nie łączą się w jednym rysunku; zrób osobne makiety")
    frame_h += sum(i["height"] for i in inserts)
    for node in model.get("nodes") or []:
        where = f"element '{node.get('id')}'"
        box = _box(node.get("box"))
        if box is None:
            errors.append(f"{where}: makieta na zrzucie wymaga 'box: [x, y, szerokość, wysokość]' w pikselach wycinka")
            continue
        # Kolumna tabeli: x to miejsce wstawienia, a końcowe położenie wylicza układ tabeli.
        right = box[0] if node.get("type") == "table-column" else box[0] + box[2]
        if box[0] < 0 or box[1] < 0 or right > frame_w or box[1] + box[3] > frame_h + extend:
            errors.append(f"{where}: 'box' wychodzi poza obraz {frame_w}x{frame_h + extend}")
        if node.get("status", "existing") == "existing" and box[1] < frame_h:
            errors.append(f"{where}: element istniejący jest już na zrzucie; dorysuj go tylko pod zrzutem "
                          "(obszar 'extend'), gdy zrzut go nie obejmuje")
        if node.get("type") == "table-column":
            _validate_table_column(node, box, where, errors)
        if node.get("chart") is not None and node.get("chart") not in CHART_PLACEHOLDERS:
            errors.append(f"{where}: 'chart' musi mieć wartość {', '.join(sorted(CHART_PLACEHOLDERS))}")
        if node.get("variant") is not None and node.get("variant") not in BUTTON_VARIANTS:
            errors.append(f"{where}: 'variant' musi mieć wartość primary albo secondary")


def _validate_table_column(node: dict, box: list[float], where: str, errors: list[str]) -> None:
    if node.get("status") != "new":
        errors.append(f"{where}: 'table-column' to nowa kolumna (status: new); istniejące kolumny są na zrzucie")
    table = node.get("table")
    if not (isinstance(table, (list, tuple)) and len(table) == 2
            and all(isinstance(v, (int, float)) for v in table) and table[1] > 0):
        errors.append(f"{where}: 'table-column' wymaga 'table: [x, szerokość]' tabeli na zrzucie, w pikselach wycinka")
        return
    if not table[0] <= box[0] <= table[0] + table[1]:
        errors.append(f"{where}: 'box' kolumny zaczyna się poza tabelą; x to krawędź, przy której wstawiasz kolumnę")
    grow, like, keep = node.get("grow", 0), node.get("like"), node.get("keep")
    if isinstance(grow, bool) or not isinstance(grow, (int, float)) or grow < 0:
        errors.append(f"{where}: 'grow' to liczba pikseli wolnego miejsca po prawej stronie tabeli")
    for name, pair in (("like", like), ("keep", keep)):
        if pair is not None and not (isinstance(pair, (list, tuple)) and len(pair) == 2
                                     and all(isinstance(v, (int, float)) for v in pair) and pair[1] > 4):
            errors.append(f"{where}: '{name}' musi mieć postać [początek, rozmiar] w pikselach")
            return
    if like and not (table[0] <= like[0] and like[0] + like[1] <= table[0] + table[1]):
        errors.append(f"{where}: 'like' ([x, szerokość] istniejącej kolumny) wychodzi poza tabelę")
    if keep and (not like or keep[0] < box[1] or keep[0] + keep[1] > box[1] + box[3]):
        errors.append(f"{where}: 'keep' ([y, wysokość] wiersza) wymaga 'like' i mieści się w wysokości tabeli")
    for key in ("head",) if like else ("head", "row"):
        value = node.get(key)
        if not isinstance(value, (int, float)) or not 0 < value <= box[3]:
            errors.append(f"{where}: 'table-column' wymaga '{key}' (wysokość {'nagłówka' if key == 'head' else 'wiersza'} "
                          "tabeli w pikselach)")


def table_column_groups(model: dict) -> list[list[dict]]:
    """Nowe kolumny tej samej tabeli (to samo 'table' i pionowe położenie), od lewej do prawej."""
    groups: dict[tuple, list[dict]] = {}
    for node in model.get("nodes") or []:
        if node.get("type") == "table-column":
            groups.setdefault((*node["table"], node["box"][1], node["box"][3]), []).append(node)
    return [sorted(nodes, key=lambda n: n["box"][0]) for nodes in groups.values()]


def table_grow(columns: list[dict]) -> float:
    """O ile tabela rozszerza się w wolne miejsce po prawej stronie."""
    return max(c.get("grow", 0) for c in columns)


def blank_runs(image, area: tuple[int, int, int, int]) -> list[tuple[int, int]]:
    """Pionowe pasy tabeli bez treści (kolejne kolumny pikseli są jednakowe): (przesunięcie od lewej, szerokość)."""
    x, y, w, h = area
    runs, start = [], 0
    previous = None
    for i in range(w + 1):
        current = image.crop((x + i, y, x + i + 1, y + h)).tobytes() if i < w else None
        if current != previous:
            if i - start > 1:
                runs.append((start, i - start))
            start = i
        previous = current
    return runs


def blank_cuts(columns: list[dict], runs: list[tuple[int, int]], keep: int = 6) -> list[tuple[float, float]] | None:
    """Pasy do wycięcia (x, szerokość), aby zmieścić nowe kolumny bez zwężania liter; None, gdy miejsca brakuje."""
    need = round(sum(c["box"][2] for c in columns) - table_grow(columns))
    spare = [(start, max(0, width - keep)) for start, width in runs]
    total = sum(s for _x, s in spare)
    if need <= 0:
        return []
    if total < need:
        return None
    cuts, done, passed = [], 0, 0
    for start, width in spare:
        passed += width
        cut = round(need * passed / total) - done
        done += cut
        if cut:
            cuts.append((columns[0]["table"][0] + start + keep / 2, cut))
    return cuts


def table_layout(columns: list[dict], cuts: list[tuple[float, float]] | None = None
                 ) -> tuple[list[tuple[float, float, float, float]], dict[str, list[float]]]:
    """Tabela po wstawieniu kolumn, w tej samej szerokości albo szersza o 'grow'.

    Miejsce powstaje z pustych pasów ('cuts'), a bez nich przez zwężenie istniejących części.

    Zwraca części zrzutu (x na zrzucie, szerokość na zrzucie, x na rysunku, szerokość na rysunku)
    oraz położenie nowych kolumn na rysunku.
    """
    table_x, table_w = columns[0]["table"]
    parts, boxes = [], {}
    if cuts is not None:
        source_x = target_x = table_x
        # Przy tym samym x najpierw cięcie, potem nowa kolumna.
        events = [(x, 0, width, None) for x, width in cuts] + [(c["box"][0], 1, c["box"][2], c) for c in columns]
        for x, _order, width, column in sorted(events, key=lambda e: e[:2]):
            if x > source_x:
                parts.append((source_x, x - source_x, target_x, x - source_x))
                target_x += x - source_x
                source_x = x
            if column is None:
                source_x = x + width
            else:
                boxes[column["id"]] = [target_x, column["box"][1], width, column["box"][3]]
                target_x += width
        rest = table_x + table_w - source_x
        if rest > 0:
            parts.append((source_x, rest, target_x, rest))
        return parts, boxes
    scale = min(1, (table_w + table_grow(columns) - sum(c["box"][2] for c in columns)) / table_w)
    source_x, target_x = table_x, table_x
    for column in columns:
        x, y, w, h = column["box"]
        if x > source_x:
            parts.append((source_x, x - source_x, target_x, (x - source_x) * scale))
            target_x += (x - source_x) * scale
            source_x = x
        boxes[column["id"]] = [target_x, y, w, h]
        target_x += w
    rest = table_x + table_w - source_x
    if rest > 0:
        parts.append((source_x, rest, target_x, rest * scale))
    return parts, boxes


def marked_elements(model: dict) -> list[dict]:
    """Elementy nowe i zmienione, które dostają na rysunku obwódkę i plakietkę.

    W makiecie na zrzucie element leżący w nowym oknie lub nowej karcie nie dostaje własnego
    oznaczenia: oznaczenie kontenera wystarcza.
    """
    changed = [n for n in model.get("nodes") or [] if n.get("status", "existing") != "existing"]
    if screen_image(model) is None:
        return changed

    def inside(node: dict, outer: dict) -> bool:
        a, b = _box(node.get("box")), _box(outer.get("box"))
        return (outer is not node and outer.get("type") in CONTAINER_TYPES and a is not None and b is not None
                and b[0] <= a[0] and b[1] <= a[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3])

    return [n for n in changed if not any(inside(n, other) for other in changed)]


def _is_proposed_element(model: dict, node: dict) -> bool:
    """Nowy element makiety w miejscu zaproponowanym przez autora.

    Taki element może wynikać z założenia (ASSUMPTION-NNN), bo rysunek jest podpisany jako
    „Propozycja układu do akceptacji”. Niewiadomych (OPEN-NNN) nie rysuje się nigdy.
    """
    return (model.get("type") in MOCKUP_TYPES and node.get("status") == "new"
            and node.get("placement") == "proposed"
            and all(str(ref).startswith(("SRC-", "ASSUMPTION-")) for ref in sources_of(node)))


def _is_proposed_group(model: dict, group: dict) -> bool:
    """Nowa sekcja makiety: wszystkie jej elementy są zaproponowanymi nowymi elementami."""
    members = [n for n in model.get("nodes") or [] if n.get("group") == group.get("id")]
    return (model.get("type") in MOCKUP_TYPES and bool(members)
            and all(_is_proposed_element(model, n) for n in members)
            and all(str(ref).startswith(("SRC-", "ASSUMPTION-")) for ref in sources_of(group)))


def _validate_mockup(model: dict, errors: list[str]) -> None:
    """Makieta: każdy element w sekcji ekranu, nowy lub zmieniony z wymaganiem, miejsce z pochodzeniem."""
    screen = model.get("screen") if isinstance(model.get("screen"), dict) else None
    if not screen or not str(screen.get("label") or "").strip():
        errors.append("makieta wymaga 'screen.label' (nazwa ekranu jak na zrzucie)")
    else:
        _check_source(screen, "ekran", errors)
        _check_text(screen.get("label"), "ekran", errors)
    if model.get("connections"):
        errors.append("makieta nie ma połączeń ('connections' musi być puste)")
    image = screen_image(model)
    basis = screen_basis(model)
    if basis not in SCREEN_BASES:
        errors.append("makieta: 'screen.basis' musi mieć wartość screenshot albo code")
    if basis == "code":
        if image is not None:
            errors.append("szkic z kodu nie ma 'screen.image': ze zrzutem użyj basis: screenshot")
        if not (screen or {}).get("code"):
            errors.append("szkic z kodu wymaga 'screen.code' (pliki widoku, z których odczytano ekran)")
        if CODE_SKETCH_TEXT.casefold() not in str(model.get("caption") or "").casefold():
            errors.append(f"szkic z kodu: podpis ('caption') musi zawierać „{CODE_SKETCH_TEXT}”")
    if screen_device(model) not in SCREEN_DEVICES:
        errors.append("makieta: 'screen.device' musi mieć wartość desktop albo mobile")
    style = (screen or {}).get("style") or {}
    for key in sorted(STYLE_NUMBERS & set(style)):
        if isinstance(style[key], bool) or not isinstance(style[key], (int, float)) or style[key] < 0:
            errors.append(f"makieta: 'screen.style.{key}' musi być liczbą")
    declared = (screen or {}).get("requirements")
    if declared is not None:
        used = {str(n.get("requirement")) for n in model.get("nodes") or [] if n.get("requirement")}
        if not isinstance(declared, list) or not all(REQUIREMENT_RE.match(str(r)) for r in declared):
            errors.append("makieta: 'screen.requirements' to lista ID wymagań, np. [FR-003, FR-004]")
        elif model.get("nodes"):  # makieta bazowa (nodes: []) pokazuje sam zrzut: komplet sprawdzamy po dodaniu zmiany
            listed = {str(r) for r in declared}
            errors += [f"wymaganie {r} z 'screen.requirements' nie ma elementu na makiecie" for r in sorted(listed - used)]
            errors += [f"wymaganie {r} jest na makiecie, a brakuje go w 'screen.requirements'" for r in sorted(used - listed)]
    for node in model.get("nodes") or []:
        icon = control_icon(model, node)
        if icon is not None:
            if image is not None or not node.get("hint"):
                errors.append(f"element '{node.get('id')}': 'icon' tylko w polu z 'hint: true' w makiecie bez zrzutu")
            try:
                image_size(icon)
            except (OSError, ValueError) as exc:
                errors.append(f"element '{node.get('id')}': ikona '{node['icon']}': {exc}")
        if node.get("icon_fill") and not re.match(r"^#[0-9A-Fa-f]{6}$", str(node["icon_fill"])):
            errors.append(f"element '{node.get('id')}': 'icon_fill' musi być kolorem #RRGGBB")
        if node.get("type") == "image":
            if node.get("align", "left") not in ("left", "center"):
                errors.append(f"element '{node.get('id')}': 'align' musi mieć wartość left albo center")
            if image is not None:
                errors.append(f"element '{node.get('id')}': 'image' tylko w makiecie bez zrzutu (grafika jest na zrzucie)")
            path = node_image(model, node)
            if path is not None:
                try:
                    image_size(path)
                except (OSError, ValueError) as exc:
                    errors.append(f"element '{node.get('id')}': grafika '{node['file']}': {exc}")
    if image is not None:
        before = len(errors)
        _validate_screen_image(model, image, errors)
        if len(errors) == before:
            for columns in table_column_groups(model):
                if sum(columns[0]["table"]) + table_grow(columns) > screen_frame(model)[0][2]:
                    errors.append("makieta: 'grow' wychodzi poza wycinek zrzutu")
                if sum(c["box"][2] for c in columns) > MAX_NEW_COLUMNS_SHARE * columns[0]["table"][1]:
                    errors.append(f"makieta: nowe kolumny zajmują ponad {MAX_NEW_COLUMNS_SHARE:.0%} szerokości tabeli; "
                                  "zmniejsz ich szerokość")
    elif not model.get("groups"):
        errors.append("makieta wymaga listy 'groups' (sekcje ekranu)")
    for group in model.get("groups") or []:
        members = [n for n in model.get("nodes") or [] if n.get("group") == group.get("id")]
        limit = 6 if members and all(n.get("type") in COMPACT_TYPES for n in members) else 3
        columns = group.get("columns", 2)
        if not isinstance(columns, int) or not 1 <= columns <= limit:
            errors.append(f"sekcja '{group.get('id')}': 'columns' musi być liczbą 1-{limit}")
        if not str(group.get("label") or "").strip() and basis != "code":
            errors.append(f"sekcja '{group.get('id')}': brak 'label' (nazwa sekcji jak na zrzucie)")
    proposed = False
    for node in model.get("nodes") or []:
        where = f"element '{node.get('id')}'"
        status = node.get("status", "existing")
        if status not in ELEMENT_STATUSES:
            errors.append(f"{where}: 'status' musi mieć wartość existing, new, changed albo removed")
            continue
        if not node.get("group") and image is None:
            errors.append(f"{where}: makieta wymaga pola 'group' (sekcja ekranu)")
        if node.get("type") == "table" and not node.get("attributes"):
            errors.append(f"{where}: tabela wymaga listy kolumn w 'attributes'")
        placement = node.get("placement")
        if status == "existing":
            if node.get("requirement") or placement:
                errors.append(f"{where}: element istniejący nie ma 'requirement' ani 'placement'")
            continue
        if not REQUIREMENT_RE.match(str(node.get("requirement") or "")):
            errors.append(f"{where}: element {status} wymaga 'requirement' z ID wymagania (np. FR-003)")
        if status != "new":
            if placement:
                errors.append(f"{where}: 'placement' ma tylko element nowy")
            continue
        if placement not in PLACEMENTS:
            errors.append(f"{where}: nowy element wymaga 'placement': marked (zaznaczone na zrzucie), "
                          "described (wynika z opisu) albo proposed (propozycja)")
            continue
        prefix = PLACEMENTS[placement]
        ref = str(node.get("placement_source") or "")
        if not re.match(rf"^{prefix}-\d{{3}}$", ref):
            errors.append(f"{where}: 'placement_source' dla placement: {placement} musi mieć postać {prefix}-NNN")
        proposed = proposed or placement == "proposed"
    if proposed and PROPOSAL_TEXT.casefold() not in str(model.get("caption") or "").casefold():
        errors.append(f"makieta z propozycją miejsca: podpis ('caption') musi zawierać „{PROPOSAL_TEXT}”")


def mockup_badge(node: dict) -> str:
    """Plakietka elementu nowego lub zmienionego, np. „Nowe · FR-003”."""
    label = MOCKUP_BADGES.get(node.get("status", "existing"))
    return f"{label} · {node.get('requirement')}" if label else ""


def is_proposal(model: dict) -> bool:
    return any(n.get("placement") == "proposed" for n in model.get("nodes") or [])


def visible_texts(model: dict) -> list[str]:
    """Wszystkie teksty, które trafią na grafikę."""
    texts: list[str] = []
    if isinstance(model.get("screen"), dict):
        texts.append(model["screen"].get("label"))
    if model.get("type") in MOCKUP_TYPES:
        texts += [mockup_badge(n) for n in model.get("nodes") or []]
        texts += [PROPOSAL_TEXT] if is_proposal(model) else []
        texts += [CODE_SKETCH_TEXT] if screen_basis(model) == "code" else []
    for node in model.get("nodes") or []:
        texts += [node.get("label"), node.get("sublabel"), node.get("date")]
        texts += [str(a) for a in node.get("attributes") or []]
    for conn in model.get("connections") or []:
        texts.append(conn.get("label"))
    for key in ("groups", "lanes"):
        texts += [item.get("label") for item in model.get(key) or []]
    texts += [note.get("text") for note in model.get("annotations") or []]
    return [str(t) for t in texts if t]


def final_mode_errors(model: dict) -> list[str]:
    errors = []
    document_texts = [str(model.get(k) or "") for k in ("title", "caption", "explanation", "alt")]
    document_texts += [str(r.get("text") or "") for r in model.get("remarks") or []]
    for text in visible_texts(model) + document_texts:
        if MARKER_RE.search(text):
            errors.append(f"tryb końcowy: oznaczenie robocze w treści diagramu: '{text}'")
    return errors


# --- Kolory ---------------------------------------------------------------

def _rgb(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c))) for c in rgb))


def mix(color: str, other: str, amount: float) -> str:
    a, b = _rgb(color), _rgb(other)
    return _hex(tuple(a[i] * amount + b[i] * (1 - amount) for i in range(3)))


def contrast(color_a: str, color_b: str) -> float:
    def lum(color: str) -> float:
        parts = []
        for channel in _rgb(color):
            c = channel / 255
            parts.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    hi, lo = sorted((lum(color_a), lum(color_b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def build_theme(model: dict, brand: dict | None = None) -> dict:
    output = model.get("output") or {}
    name = output.get("theme", "minimal-light")
    tokens = dict(THEME_TOKENS[name])
    tokens["name"] = name
    tokens["font"] = FONT_STACK
    tokens["mono"] = MONO_STACK
    tokens["heading"] = SERIF_STACK if name == "full-editorial" else FONT_STACK
    brand = {**(brand or {}), **{k: output[k] for k in ("accent", "font") if output.get(k)}}
    if brand.get("font"):
        tokens["font"] = f"'{brand['font']}', {FONT_STACK}"
        if name != "full-editorial":
            tokens["heading"] = tokens["font"]
    if brand.get("accent"):
        accent = str(brand["accent"])
        target = "#000000" if contrast(tokens["paper"], "#000000") > contrast(tokens["paper"], "#FFFFFF") else "#FFFFFF"
        step = 0
        while contrast(accent, tokens["paper"]) < 4.5 and step < 20:
            accent = mix(accent, target, 0.9)
            step += 1
        tokens["accent"] = accent
    tokens["accent_tint"] = mix(tokens["accent"], tokens["paper"], 0.10)
    return tokens


# --- Pomiar tekstu ---------------------------------------------------------

_NARROW = set("iljtfrI.,:;'|!()[] ")
_WIDE = set("mwMWŁ@%")


def text_width(text: str, size: float, bold: bool = False) -> float:
    total = 0.0
    for ch in text:
        if ch in _NARROW:
            total += 0.34
        elif ch in _WIDE:
            total += 0.90
        elif ch.isupper():
            total += 0.68
        else:
            total += 0.57
    return total * size * (1.07 if bold else 1.0)


def wrap(text: str, size: float, max_width: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in str(text).split():
        candidate = f"{current} {word}".strip()
        if current and text_width(candidate, size, bold) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def block_width(lines: list[str], size: float, bold: bool = False) -> float:
    return max((text_width(line, size, bold) for line in lines), default=0.0)


def snap(value: float, unit: int = 4) -> int:
    return int(round(value / unit) * unit)
