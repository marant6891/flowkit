"""Kontrola źródeł dokumentu PT/PRD: skąd wiemy, że element jest potrzebny, i skąd system weźmie jego dane.

Moduł skryptu check_pt_quality.py. Wersja robocza ma źródła w treści; wersja dla klienta i dokument końcowy mają je
w rejestrze pochodzenia (--register). Zasady i wzór rejestru: references/source-check.md.
Skrypt sprawdza, czy źródło jest podane. Czy potwierdza treść, ocenia autor po otwarciu źródła.
"""
from __future__ import annotations

import re

SOURCED = ("FR", "NFR", "US", "INT", "DATA", "RISK")
IDENT = r"(?<![\w-])(?:FR|NFR|US|INT|DATA|RISK|Z)-\d+(?!\w)"
RANGE = re.compile(r"(?<![\w-])(FR|NFR|US|INT|DATA|RISK|Z)-(\d+)\s*(?:-|–|do)\s*(?:\1-)?(\d+)(?!\w)")
MARKER = re.compile(r"\b(?:SRC|ASSUMPTION|OPEN)-\d+\b|\w\.\w+:\d+|(?:^|[;(])\s*(?:decyzja|analiza|interpretacja)\b[ :]+(?=\w{2,})", re.I)
SOURCE_ID = re.compile(r"\bSRC-\d+\b", re.I)
EMPTY = {"", "-", "–", "—", "?", "brak", "brak danych", "brak źródła", "do potwierdzenia", "do ustalenia", "nie dotyczy",
         "n/d", "tbd"}
OPEN_TOPIC = re.compile(r"\b(?:OPEN|ASSUMPTION|K|Z)-\d+")
# Wymagania, które pokazują użytkownikowi wartości: trzeba wiedzieć, skąd system je weźmie.
SHOWS_DATA = re.compile(r"\b(?:pol(?:e|a|u|ami|ach)|kolumn\w*|licznik\w*|raport\w*|zestawieni\w*|wykres\w*|"
                        r"wskaźnik\w*)\b", re.I)
DATA_LINE = re.compile(r"^\W*pochodzenie danych\b", re.I)


def plain(text: str) -> str:
    return re.sub(r"[*_`]", "", text).strip()


def is_empty(text: str) -> bool:
    return plain(text).rstrip(".").casefold() in EMPTY


def idents(text: str) -> set[str]:
    found = set(re.findall(IDENT, text))
    for prefix, first, last in RANGE.findall(text):
        if int(last) - int(first) < 200:
            found |= {f"{prefix}-{n:0{len(first)}d}" for n in range(int(first), int(last) + 1)}
    return found


def is_table(element) -> bool:
    return hasattr(element, "rows")


def find_column(table, word: str) -> int | None:
    return next((i for i, header in enumerate(table.header) if word in plain(header).casefold()), None)


def lines_of(elements) -> list[tuple[str, str]]:
    result = []
    for element in elements:
        if is_table(element):
            result += [(where, " | ".join(cells)) for where, cells in element.rows]
        else:
            result.append((element.where, element.text))
    return result


def story_text(definition, elements) -> str:
    """Nagłówek user story razem z treścią do następnego nagłówka tego samego lub wyższego poziomu."""
    parts, inside = [], False
    for element in elements:
        if not inside:
            inside = element.where == definition.where
        elif not is_table(element) and 0 < element.level <= max(definition.index, 1):
            break
        if inside:
            parts.append(" ".join(text for _, text in lines_of([element])))
    return " ".join(parts)


def own_source(definition, elements) -> bool:
    """Źródło podane w dokumencie: w kolumnie „Źródło” albo dopiskiem w treści elementu."""
    if definition.table is not None:
        index = find_column(definition.table, "źródło")
        if index is not None:
            return index < len(definition.cells) and not is_empty(definition.cells[index])
        return bool(MARKER.search(definition.text))
    text = story_text(definition, elements) if definition.ident.startswith("US-") else definition.text
    return bool(MARKER.search(text))


DOT_RANGE = re.compile(r"\b(SRC|FR|NFR|US|INT|DATA|RISK|Z)-(\d{1,4})\.\.(?:\1-)?(\d{1,4})\b", re.I)


def expand_ranges(text: str) -> str:
    """Starszy zapis FR-001..006 i SRC-002..SRC-006. Nie rozwijaj niepewnych zakresów."""
    def expand(match):
        prefix, first, last = match.groups()
        if len(first) != len(last) or not 0 <= int(last) - int(first) < 200:
            return ""
        return " ".join(f"{prefix}-{i:0{len(first)}d}" for i in range(int(first), int(last) + 1))

    return DOT_RANGE.sub(expand, text)


def legacy_sources(register):
    """Rozpoznaj wyłącznie jawne mapowania. Sam numer rozdziału nie dowodzi pokrycia jego elementów."""
    for e in register:
        if is_table(e):
            if [plain(h).casefold() for h in e.header] not in (
                ["klient", "wewnętrzne", "podstawa"],
                ["założenie", "pozycja robocza", "podstawa wyboru"],
            ):
                continue
            for where, cells in e.rows:
                if len(cells) != 3 or is_empty(cells[2]):
                    continue
                for ident in re.findall(r"\bZ-\d+\b", cells[0]):
                    yield ident, where, " ".join(cells[1:]), False
        elif not e.level and any("rozdział" in h.lower() and "źródł" in h.lower() for h in e.section):
            left, sep, right = e.text.partition(":")
            if sep and SOURCE_ID.search(right) and re.match(r"^[-*•]\s+", e.text):
                for ident in sorted(idents(expand_ranges(left))):
                    yield ident, e.where, right, True


def register_sources(register) -> dict[str, tuple[str, str]]:
    """Elementy z rejestru: numer → (miejsce, źródło). Tabela musi mieć kolumnę „Źródło”."""
    found: dict[str, tuple[str, str]] = {}
    for element in register:
        if not is_table(element) or find_column(element, "skąd") is not None:
            continue
        index = find_column(element, "źródło")
        if index is None or SOURCE_ID.fullmatch(plain(element.rows[0][1][0]) if element.rows else ""):
            continue  # lista materiałów źródłowych też ma kolumnę „Źródło”
        for where, cells in element.rows:
            source = cells[index] if index < len(cells) else ""
            for ident in idents(" | ".join(cells[:index])):
                if ident not in found or is_empty(found[ident][1]):
                    found[ident] = (where, source)
    return found


def check_data_origin(requirements, elements, place: str, fail, warn) -> None:
    """Tabela „Pochodzenie danych”: każda pokazywana wartość ma podane, skąd się bierze."""
    covered: set[str] = set()
    for element in elements:
        if not is_table(element):
            if DATA_LINE.match(element.text) and not element.level:
                covered |= idents(element.text)
            continue
        origin = find_column(element, "skąd")
        if origin is None:
            continue
        for where, cells in element.rows:
            row = " | ".join(cells)
            covered |= idents(row)
            if OPEN_TOPIC.search(row):
                continue  # luka jest już pytaniem albo założeniem
            for index, header in enumerate(element.header):
                if index >= len(cells) or (is_empty(cells[index]) if index == origin else not plain(cells[index])):
                    fail(f"{place}{where}", f"pochodzenie danych: brak wartości „{plain(header)}”. Uzupełnij ze źródła "
                                            "albo wskaż pytanie (OPEN-NNN, K-NN)")
    missing = [d.ident for d in requirements
               if d.ident.startswith("FR-") and SHOWS_DATA.search(d.text) and d.ident not in covered]
    if missing:
        warn("-", f"{', '.join(missing)}: wymaganie pokazuje dane, a nie ma wpisu „Pochodzenie danych” (skąd system "
                  "weźmie wartość). Dopisz go albo uzasadnij, dlaczego nie dotyczy")


def check_sources(elements, definitions, mode: str, register, fail, warn, incomplete) -> str:
    """Źródło każdego elementu z numerem, pochodzenie danych i nieużywane źródła. Zwraca wiersz podsumowania."""
    prefixes = SOURCED if mode == "working" else (*SOURCED, "Z")
    items, seen = [], set()
    for definition in definitions:
        if definition.ident.split("-")[0] in prefixes and definition.ident not in seen:
            seen.add(definition.ident)
            items.append(definition)
    if mode != "working" and register is None:
        incomplete("nie sprawdzono źródeł: podaj rejestr pochodzenia (--register <plik>)")
        return "Źródła: nie sprawdzono (brak rejestru pochodzenia)"
    if register is not None:
        materials = [cells for e in register if is_table(e) for _, cells in e.rows
                     if cells and SOURCE_ID.fullmatch(plain(cells[0]))]
        if not materials or any(len(row) < 2 or is_empty(row[1]) for row in materials):
            incomplete("brak opisanych materiałów SRC w rejestrze lub pusty opis")
    listed = register_sources(register) if register is not None else {}
    grouped = set()
    for ident, where, source, group in legacy_sources(register or []):
        if ident not in listed:
            listed[ident] = (where, source)
            if group:
                grouped.add(ident)
    sourced = 0
    for item in items:
        if item.ident in listed:
            where, source = listed[item.ident]
            if is_empty(source):
                fail(f"rejestr, {where}", f"{item.ident}: brak źródła w rejestrze pochodzenia")
                continue
            if item.ident in grouped:
                incomplete(f"{item.ident}: wpis grupowy ({where}, {source.strip()}). Sprawdź podstawę osobno")
                continue
            if not MARKER.search(source):
                incomplete(f"{item.ident}: nie rozpoznano wskazania źródła w rejestrze")
                continue
        elif mode != "working":
            fail(item.where, f"{item.ident}: element dokumentu bez wpisu w rejestrze pochodzenia")
            continue
        elif not own_source(item, elements):
            fail(item.where, f"{item.ident}: brak źródła (SRC-NNN, plik:linia, założenie albo temat otwarty)")
            continue
        sourced += 1
    stale = sorted(set(listed) - {d.ident for d in definitions})
    if stale:
        warn("-", f"rejestr opisuje elementy, których nie ma w dokumencie: {', '.join(stale)}")
    evidence = [*elements, *(register or [])]
    check_data_origin(items, evidence, "" if register is None else "dokument lub rejestr, ", fail, warn)
    check_source_list(elements if register is None else register, fail if register is not None else None, warn)
    if not items:
        incomplete("brak numerowanych elementów do kontroli, zweryfikuj treść ręcznie")
        return "Źródła: dokument nie ma elementów z numerem, sprawdź je ręcznie"
    return f"Źródła: {sourced}/{len(items)} elementów ma podane źródło"


def check_source_list(elements, fail, warn) -> None:
    """Źródło spoza listy to błąd (w wersji roboczej zgłasza go już kontrola odwołań), a nieużywane to uwaga."""
    defined, used = set(), set()

    def references(text):
        for match in DOT_RANGE.finditer(text):
            if match.group(1).upper() == "SRC" and not expand_ranges(match.group()):
                (fail or warn)("rejestr", f"nieprawidłowy zakres źródeł: {match.group()}")
        return {ident.upper() for ident in SOURCE_ID.findall(expand_ranges(text))}

    for element in elements:
        if is_table(element):
            for _, cells in element.rows:
                own = SOURCE_ID.fullmatch(plain(cells[0])) if cells else None
                if own:
                    defined.add(own.group(0).upper())
                used |= references(" | ".join(cells[1:] if own else cells))
        elif re.match(r"^\W*Źródła:", element.text, re.I):
            defined |= references(element.text)
        else:
            used |= references(element.text)
    if fail is not None and used - defined:
        fail("rejestr", f"źródła spoza listy materiałów: {', '.join(sorted(used - defined))}")
    if defined - used:
        warn("-", f"źródła bez odwołania: {', '.join(sorted(defined - used))}. Sprawdź, czy nie pominięto materiału")
