"""Lokalna anonimizacja danych osobowych (PII) dla agentów FlowKit.

Model nigdy nie widzi prawdziwych danych: anonimizacja i przywracanie działają lokalnie, a do modelu
trafiają tylko pseudonimy (np. `PII_PESEL_001`) i liczby wykrytych danych.

Użycie (przez executor albo bezpośrednio przez użytkownika):
  python pii_guard.py anonymize <plik|katalog> [...] [--out KATALOG] [--engine auto|presidio|regex]
                                [--entities TYP,TYP] [--add TYP,TYP] [--threshold 0.5]
  python pii_guard.py restore <plik> [...]          # podstawia prawdziwe wartości, wynik w strefie wrażliwej
  python pii_guard.py scan <plik> [...]              # ryzyko resztkowe: numer wiersza i typ, bez wartości
  python pii_guard.py status                         # tryb, strefa, sejf i dostępne silniki

Pojęcia:
- Strefa wrażliwa: katalogi z surowymi danymi (domyślnie `dane-wrazliwe/`, zmienna FLOWKIT_PII_ZONE).
  Agenci nie czytają jej w trybie `strict`. Tu trafiają też pliki przywrócone (`_przywrocone/`).
- Sejf: mapa pseudonim → wartość, poza projektem (domyślnie ~/.flowkit/pii-vault/, zmienna FLOWKIT_PII_VAULT).
  Agenci nigdy go nie czytają, także w trybie `off`.
- Tryb: FLOWKIT_PII=strict (domyślny), off (agent może czytać strefę; każde polecenie trafia do audytu z
  oznaczeniem) albo disabled (ochrona danych osobowych wyłączona w całości: brak strefy, polecenia pii-anonymize,
  pii-restore i pii-scan są niedostępne, agenci pracują na plikach bez anonimizacji). Tryb na stałe: klucz
  "pii" w pliku zgód ~/.flowkit/allow.json; zmienna FLOWKIT_PII ma pierwszeństwo. Zmienne i plik zgód zmienia
  tylko użytkownik: hook odrzuca przypisania zmiennych w poleceniach agentów i edycję pliku zgód.

Silniki: `presidio` (Presidio Analyzer i spaCy, rozpoznaje imiona, nazwiska i miejsca w tekście) oraz `regex`
(zawsze dostępny: identyfikatory z sumą kontrolną, kontakty, adresy, kolumny CSV, słownik użytkownika).
Kody wyjścia: 0 = sukces, 1 = są ustalenia (scan) lub nieznane pseudonimy (restore), 2 = błąd, 3 = brak biblioteki.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

MODE_ENV = "FLOWKIT_PII"
ZONE_ENV = "FLOWKIT_PII_ZONE"
VAULT_ENV = "FLOWKIT_PII_VAULT"
MODEL_ENV = "FLOWKIT_PII_MODEL"
DEFAULT_ZONE = "dane-wrazliwe"
DEFAULT_OUT = "dane-anon"
RESTORED_DIR = "_przywrocone"
TERMS_FILE = "_slownik.txt"
SPACY_MODELS = ("pl_core_news_lg", "pl_core_news_md", "pl_core_news_sm")
MAX_BYTES = 50_000_000
TOKEN = re.compile(r"\bPII_([A-Z]+(?:_[A-Z]+)*)_(\d{3,})\b")

# Typy danych. Domyślnie anonimizowane są wszystkie poza LOKALIZACJA i ORGANIZACJA (włącz je przez --add):
# nazwy miast i firm w dokumentach biznesowych zwykle są potrzebne do pracy i rzadko identyfikują osobę.
ENTITIES = ("OSOBA", "PESEL", "NIP", "REGON", "DOWOD", "PASZPORT", "IBAN", "KARTA", "EMAIL", "TELEFON", "IP",
            "ADRES", "KOD_POCZTOWY", "LOKALIZACJA", "ORGANIZACJA", "INNE")
DEFAULT_ENTITIES = tuple(e for e in ENTITIES if e not in ("LOKALIZACJA", "ORGANIZACJA"))
PRESIDIO_MAP = {"PERSON": "OSOBA", "LOCATION": "LOKALIZACJA", "ORGANIZATION": "ORGANIZACJA"}
SPACY_LABELS = {"persName": "PERSON", "placeName": "LOCATION", "geogName": "LOCATION", "orgName": "ORGANIZATION"}

# Kolumny CSV/XLSX, których cała zawartość jest daną osobową (porównanie bez wielkości liter i polskich znaków).
COLUMN_TYPES = {
    "OSOBA": ("imie", "imiona", "nazwisko", "imie_nazwisko", "imie i nazwisko", "first_name", "firstname", "last_name",
              "lastname", "surname", "full_name", "fullname", "name", "osoba", "klient", "pacjent", "pracownik",
              "kontakt", "wlasciciel", "odbiorca", "nadawca"),
    "EMAIL": ("email", "e-mail", "mail", "adres_email", "adres e-mail"),
    "TELEFON": ("telefon", "tel", "phone", "nr_telefonu", "numer telefonu", "komorka", "mobile"),
    "ADRES": ("adres", "address", "ulica", "street", "adres_zamieszkania", "adres zamieszkania"),
    "PESEL": ("pesel",),
    "NIP": ("nip",),
    "DOWOD": ("dowod", "nr_dowodu", "numer dowodu", "seria_dowodu"),
    "IBAN": ("iban", "nr_konta", "numer konta", "rachunek", "konto"),
}


# --- Konfiguracja -----------------------------------------------------------------

OFF_VALUES = ("off", "0", "false", "no", "wyłączony", "wylaczony")
DISABLED_VALUES = ("disabled", "disable", "none", "wyłączone", "wylaczone", "wyłącz", "wylacz")


MODES = ("strict", "off", "disabled")
ALLOW_FILE_ENV = "FLOWKIT_ALLOW_FILE"
CONFIG_KEY = "pii"


def parse_mode(value: object) -> str | None:
    """Rozpoznana nazwa trybu albo None (nieznana wartość)."""
    text = str(value).strip().lower()
    if text in DISABLED_VALUES:
        return "disabled"
    if text in OFF_VALUES:
        return "off"
    return "strict" if text in ("strict", "on", "1", "true", "yes", "włączony", "wlaczony") else None


def config_file() -> Path:
    """Plik zgód użytkownika (ten sam co w executorze): ~/.flowkit/allow.json albo FLOWKIT_ALLOW_FILE."""
    configured = os.environ.get(ALLOW_FILE_ENV, "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".flowkit" / "allow.json"


def configured_value() -> object | None:
    """Wartość klucza "pii" z pliku zgód albo None, gdy pliku, klucza lub poprawnego JSON brak."""
    try:
        data = json.loads(config_file().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data.get(CONFIG_KEY) if isinstance(data, dict) else None


def mode_source() -> str:
    """Skąd pochodzi tryb: zmienna FLOWKIT_PII, plik zgód albo wartość domyślna."""
    if os.environ.get(MODE_ENV, "").strip():
        return MODE_ENV
    if configured_value() is not None:
        return f"{config_file()}, klucz \"{CONFIG_KEY}\""
    return "domyślny"


def mode() -> str:
    """strict (domyślny), off (strefa czytelna dla agentów) albo disabled (bez ochrony i bez narzędzi PII).

    Kolejność: zmienna FLOWKIT_PII, potem klucz "pii" w pliku zgód (~/.flowkit/allow.json), potem strict.
    Nieznana wartość oznacza strict.
    """
    value = os.environ.get(MODE_ENV, "").strip()
    if not value:
        configured = configured_value()
        if configured is None:
            return "strict"
        value = str(configured)
    return parse_mode(value) or "strict"


def enable_hint() -> str:
    """Jak włączyć ochronę z powrotem, zależnie od źródła trybu."""
    if os.environ.get(MODE_ENV, "").strip():
        return f"usuń zmienną {MODE_ENV} albo ustaw {MODE_ENV}=strict"
    return f"ustaw \"{CONFIG_KEY}\": \"strict\" w {config_file()} albo usuń ten klucz"


def strict() -> bool:
    return mode() == "strict"


def disabled() -> bool:
    return mode() == "disabled"


def zones(cwd: Path | None = None) -> list[Path]:
    base = (cwd or Path.cwd()).resolve()
    raw = os.environ.get(ZONE_ENV, "").strip() or DEFAULT_ZONE
    found = []
    for item in raw.split(os.pathsep):
        item = item.strip()
        if item:
            path = Path(item).expanduser()
            found.append((path if path.is_absolute() else base / path).resolve())
    return found


def vault_dir() -> Path:
    configured = os.environ.get(VAULT_ENV, "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".flowkit" / "pii-vault"


def vault_file(cwd: Path | None = None) -> Path:
    project = str((cwd or Path.cwd()).resolve()).casefold()
    return vault_dir() / f"{hashlib.sha256(project.encode('utf-8')).hexdigest()[:16]}.json"


def _resolve(value: str | Path, cwd: Path | None = None) -> Path | None:
    try:
        text = re.sub(r"^/([a-zA-Z])/", r"\1:/", str(value))
        path = Path(text).expanduser()
        if not path.is_absolute():
            path = (cwd or Path.cwd()) / path
        return path.resolve()
    except (OSError, RuntimeError, ValueError):
        return None


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def in_vault(value: str | Path) -> bool:
    path = _resolve(value)
    return path is not None and _inside(path, vault_dir().resolve())


def in_zone(value: str | Path, cwd: Path | None = None) -> bool:
    path = _resolve(value, cwd)
    return path is not None and any(_inside(path, zone) for zone in zones(cwd))


def protected_reason(value: str, cwd: Path | None = None) -> str | None:
    """Powód blokady dostępu agenta do ścieżki albo None. Sejf chroniony zawsze, strefa w trybie strict."""
    if in_vault(value):
        return "sejf pseudonimów FlowKit jest niedostępny dla agentów"
    if strict() and in_zone(value, cwd):
        return (f"strefa danych wrażliwych ({MODE_ENV}=strict): pracuj na kopii z pii-anonymize, "
                "a prawdziwe dane podstaw na końcu przez pii-restore")
    return None


def path_tokens(token: str) -> list[str]:
    """Ścieżki ukryte w argumencie: `--opcja=ścieżka`, `HEAD:ścieżka`, `glob=!ścieżka`."""
    parts = [token]
    if "=" in token:
        parts.append(token.split("=", 1)[1].lstrip("!"))
    if ":" in token and not re.match(r"^[A-Za-z]:[\\/]", token) and "://" not in token:
        parts.append(token.split(":", 1)[1])
    return [p for p in parts if p and not p.startswith("-")]


def search_exclusions(command: str, cwd: Path | None = None) -> list[str]:
    """Opcje wyłączające strefę z przeszukiwania rg/grep w trybie strict."""
    if not strict():
        return []
    base = (cwd or Path.cwd()).resolve()
    existing = [z for z in zones(cwd) if z.exists() and _inside(z, base)]
    if command == "rg":
        return [f"--glob=!{z.relative_to(base).as_posix()}/**" for z in existing]
    if command == "grep":
        return [f"--exclude-dir={z.name}" for z in existing]
    return []


# --- Rozpoznawanie: identyfikatory z sumą kontrolną ------------------------------------

def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def valid_pesel(text: str) -> bool:
    d = _digits(text)
    if len(d) != 11:
        return False
    weights = (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)
    if (10 - sum(int(a) * w for a, w in zip(d, weights)) % 10) % 10 != int(d[10]):
        return False
    month = int(d[2:4]) % 20
    return 1 <= month <= 12 and 1 <= int(d[4:6]) <= 31


def valid_nip(text: str) -> bool:
    d = _digits(text)
    if len(d) != 10:
        return False
    total = sum(int(a) * w for a, w in zip(d, (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11
    return total != 10 and total == int(d[9])


def valid_regon(text: str) -> bool:
    d = _digits(text)
    weights = {9: (8, 9, 2, 3, 4, 5, 6, 7), 14: (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)}.get(len(d))
    if not weights or len(set(d)) == 1:
        return False
    return sum(int(a) * w for a, w in zip(d, weights)) % 11 % 10 == int(d[-1])


def valid_id_card(text: str) -> bool:
    value = re.sub(r"\s", "", text).upper()
    if not re.fullmatch(r"[A-Z]{3}\d{6}", value):
        return False
    numbers = [ord(c) - 55 if c.isalpha() else int(c) for c in value]
    return sum(n * w for n, w in zip(numbers, (7, 3, 1, 9, 7, 3, 1, 7, 3))) % 10 == 0


def valid_iban(text: str) -> bool:
    value = re.sub(r"[\s-]", "", text).upper()
    if value.isdigit() and len(value) == 26:
        value = "PL" + value  # polski numer rachunku (NRB) bez prefiksu kraju
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", value):
        return False
    rotated = value[4:] + value[:4]
    return int("".join(str(int(c, 36)) for c in rotated)) % 97 == 1


def valid_card(text: str) -> bool:
    d = _digits(text)
    if not 13 <= len(d) <= 19 or len(set(d)) == 1:
        return False
    total = 0
    for index, char in enumerate(reversed(d)):
        n = int(char) * (2 if index % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def valid_ip(text: str) -> bool:
    parts = text.split(".")
    return len(parts) == 4 and all(p.isdigit() and int(p) <= 255 and (p == "0" or not p.startswith("0")) for p in parts)


UPPER = "A-ZĄĆĘŁŃÓŚŹŻ"
LOWER = "a-ząćęłńóśźż"
NAME = rf"[{UPPER}][{LOWER}]+(?:-[{UPPER}][{LOWER}]+)?"


@dataclass(frozen=True)
class Rule:
    entity: str
    pattern: re.Pattern
    validate: object = None
    context: re.Pattern | None = None  # wymagane słowo kluczowe przed dopasowaniem (do 40 znaków)
    group: int = 0
    priority: int = 5


CTX_PHONE = re.compile(r"(?i)\b(tel|telefon\w*|kom|komórk\w*|phone|mobile|gsm)\b\.?[:\s]*$")
CTX_PASSPORT = re.compile(r"(?i)\b(paszport\w*|passport)\b[^\n]{0,25}$")
RULES = (
    Rule("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b"), priority=9),
    Rule("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]{4}){2,7}(?:[ -]?[A-Z0-9]{1,4})?\b"), valid_iban, priority=9),
    Rule("IBAN", re.compile(r"(?<![\d-])\d{2}(?:[ -]?\d{4}){6}(?![\d-])"), valid_iban, priority=8),
    Rule("PESEL", re.compile(r"(?<!\d)\d{11}(?!\d)"), valid_pesel, priority=8),
    Rule("NIP", re.compile(r"(?<![\w-])(?:PL ?)?(\d{3}-?\d{3}-?\d{2}-?\d{2}|\d{3}-\d{2}-\d{2}-\d{3})(?![\w-])"),
         valid_nip, group=1, priority=7),
    Rule("REGON", re.compile(r"(?<!\d)(\d{14}|\d{9})(?!\d)"), valid_regon, group=1, priority=6),
    Rule("KARTA", re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"), valid_card, priority=6),
    Rule("DOWOD", re.compile(r"\b[A-Z]{3} ?\d{6}\b"), valid_id_card, priority=7),
    Rule("PASZPORT", re.compile(r"\b[A-Z]{2} ?\d{7}\b"), context=CTX_PASSPORT, priority=7),
    Rule("TELEFON", re.compile(r"(?<![\w+])(?:\+|00)48[ -]?\d{3}[ -]?\d{3}[ -]?\d{3}(?!\d)"), priority=7),
    Rule("TELEFON", re.compile(r"(?<![\w-])\d{3}[ -]\d{3}[ -]\d{3}(?![\w-])"), priority=4),
    Rule("TELEFON", re.compile(r"(?<![\w-])(?:\d{2}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}|\d{9})(?![\w-])"), context=CTX_PHONE,
         priority=4),
    Rule("IP", re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])"), valid_ip, priority=5),
    Rule("ADRES", re.compile(rf"\b(?:ul\.|ulica|al\.|aleja|os\.|osiedle|pl\.|plac)\s+(?:[{UPPER}0-9][\w.-]*\s+){{0,4}}?"
                             rf"\d+[A-Za-z]?(?:\s?/\s?\d+[A-Za-z]?)?(?:\s*(?:m\.|lok\.)\s*\d+)?", re.UNICODE), priority=6),
    Rule("KOD_POCZTOWY", re.compile(rf"(?<![\d-])\d{{2}}-\d{{3}}(?![\d-])(?:\s+{NAME}(?:\s+{NAME})?)?"), priority=5),
    Rule("OSOBA", re.compile(rf"\b(?:[Pp]an|[Pp]ani|[Pp]aństwo|[Pp]\.|[Dd]r|[Mm]gr|[Ii]nż\.)\s+({NAME}(?:\s+{NAME}){{0,2}})"),
         group=1, priority=3),
)


# --- Wykrywanie --------------------------------------------------------------------

@dataclass
class Span:
    start: int
    end: int
    entity: str
    priority: int


def regex_spans(text: str, entities: set[str], terms: list[tuple[str, str]]) -> list[Span]:
    spans: list[Span] = []
    for rule in RULES:
        if rule.entity not in entities:
            continue
        for match in rule.pattern.finditer(text):
            start, end = match.span(rule.group)
            value = match.group(rule.group)
            if rule.validate and not rule.validate(value):
                continue
            if rule.context and not rule.context.search(text[max(0, match.start() - 40):match.start()]):
                continue
            spans.append(Span(start, end, rule.entity, rule.priority))
    for entity, term in terms:  # słownik użytkownika obowiązuje zawsze, niezależnie od wybranych typów
        for match in re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.IGNORECASE):
            spans.append(Span(match.start(), match.end(), entity, 10))
    return spans


class PresidioEngine:
    """Presidio Analyzer z polskim modelem spaCy: tylko nazwy osób, miejsc i organizacji (NER).

    Identyfikatory i kontakty rozpoznają reguły `RULES` (z sumami kontrolnymi), wspólne dla obu silników.
    """

    def __init__(self, model: str) -> None:
        from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_analyzer.predefined_recognizers import SpacyRecognizer

        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "pl", "model_name": model}],
            "ner_model_configuration": {"model_to_presidio_entity_mapping": SPACY_LABELS,
                                        "low_confidence_score_multiplier": 0.4,
                                        "low_score_entity_names": ["ORGANIZATION"]},
        })
        nlp_engine = provider.create_engine()
        registry = RecognizerRegistry(supported_languages=["pl"])
        registry.add_recognizer(SpacyRecognizer(supported_language="pl", supported_entities=list(PRESIDIO_MAP)))
        self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine, registry=registry, supported_languages=["pl"])

    def spans(self, text: str, entities: set[str], threshold: float) -> list[Span]:
        wanted = [name for name, entity in PRESIDIO_MAP.items() if entity in entities]
        if not wanted or not text.strip():
            return []
        spans, offset = [], 0
        for chunk in chunks(text):
            results = self.analyzer.analyze(text=chunk, language="pl", entities=wanted, score_threshold=threshold)
            spans += [Span(offset + r.start, offset + r.end, PRESIDIO_MAP[r.entity_type], 2) for r in results
                      if r.entity_type in PRESIDIO_MAP]
            offset += len(chunk)
        return spans


def chunks(text: str, size: int = 100_000) -> list[str]:
    """Dzieli długi tekst na fragmenty na granicy wierszy (limit długości tekstu w spaCy)."""
    parts, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            newline = text.rfind("\n", start, end)
            end = newline + 1 if newline > start else end
        parts.append(text[start:end])
        start = end
    return parts


def spacy_model() -> str | None:
    if importlib.util.find_spec("spacy") is None:
        return None
    configured = os.environ.get(MODEL_ENV, "").strip()
    for name in ((configured,) if configured else SPACY_MODELS):
        if importlib.util.find_spec(name) is not None:
            return name
    return None


def presidio_available() -> tuple[bool, str]:
    if importlib.util.find_spec("presidio_analyzer") is None:
        return False, "brak pakietu presidio-analyzer (pip install presidio-analyzer)"
    model = spacy_model()
    if model is None:
        return False, "brak polskiego modelu spaCy (python -m spacy download pl_core_news_lg)"
    return True, model


def merge(spans: list[Span]) -> list[Span]:
    """Usuwa nakładające się dopasowania: wygrywa wyższy priorytet, potem dłuższe dopasowanie."""
    chosen: list[Span] = []
    for span in sorted(spans, key=lambda s: (-s.priority, -(s.end - s.start), s.start)):
        if span.end > span.start and all(span.end <= c.start or span.start >= c.end for c in chosen):
            chosen.append(span)
    return sorted(chosen, key=lambda s: s.start)


# --- Sejf pseudonimów ----------------------------------------------------------------

def normalize(entity: str, value: str) -> str:
    value = " ".join(value.split())
    if entity in ("PESEL", "NIP", "REGON", "KARTA", "TELEFON", "IBAN"):
        return re.sub(r"[\s-]", "", value).upper().removeprefix("PL").removeprefix("+48").removeprefix("0048")
    return value.casefold()


class Vault:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.tokens: dict[str, dict] = {}
        self.index: dict[str, str] = {}
        self.changed = False
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            self.tokens = data.get("tokens", {})
            self.index = data.get("index", {})

    def token(self, entity: str, value: str) -> str:
        key = f"{entity}|{normalize(entity, value)}"
        if key not in self.index:
            number = 1 + sum(1 for t in self.tokens.values() if t["type"] == entity)
            token = f"PII_{entity}_{number:03d}"
            self.index[key] = token
            self.tokens[token] = {"type": entity, "value": value}
            self.changed = True
        return self.index[key]

    def value(self, token: str) -> str | None:
        entry = self.tokens.get(token)
        return entry["value"] if entry else None

    def save(self) -> None:
        if not self.changed:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        data = {"version": 1, "project": str(Path.cwd().resolve()), "tokens": self.tokens, "index": self.index}
        fd, temp = tempfile.mkstemp(dir=self.path.parent, prefix=".vault-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=1)
        os.chmod(temp, 0o600)
        os.replace(temp, self.path)
        self.changed = False

    def counts(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for entry in self.tokens.values():
            result[entry["type"]] = result.get(entry["type"], 0) + 1
        return dict(sorted(result.items()))


# --- Anonimizacja --------------------------------------------------------------------

class Anonymizer:
    def __init__(self, vault: Vault, entities: set[str], engine: PresidioEngine | None, threshold: float,
                 terms: list[tuple[str, str]]) -> None:
        self.vault, self.entities, self.engine, self.threshold, self.terms = vault, entities, engine, threshold, terms
        self.found: dict[str, int] = {}

    def _count(self, entity: str) -> None:
        self.found[entity] = self.found.get(entity, 0) + 1

    def text(self, text: str) -> str:
        spans = regex_spans(text, self.entities, self.terms)
        if self.engine is not None:
            spans += self.engine.spans(text, self.entities, self.threshold)
        # Istniejące pseudonimy (np. ponowna anonimizacja) nie są traktowane jako dane.
        spans = [s for s in spans if not TOKEN.search(text[s.start:s.end])]
        parts, last = [], 0
        for span in merge(spans):
            parts.append(text[last:span.start])
            parts.append(self.vault.token(span.entity, text[span.start:span.end]))
            self._count(span.entity)
            last = span.end
        parts.append(text[last:])
        return "".join(parts)

    def cell(self, entity: str | None, value: str) -> str:
        if entity and entity in self.entities and value.strip() and not TOKEN.fullmatch(value.strip()):
            self._count(entity)
            return self.vault.token(entity, value.strip())
        return self.text(value)

    def table(self, rows: list[list[str]]) -> list[list[str]]:
        if not rows:
            return rows
        types = [column_type(name) for name in rows[0]]
        result = [rows[0]]
        for row in rows[1:]:
            result.append([self.cell(types[i] if i < len(types) else None, value) for i, value in enumerate(row)])
        return result


def _fold(text: str) -> str:
    table = str.maketrans("ąćęłńóśźż", "acelnoszz")
    return re.sub(r"[\s_-]+", "_", text.strip().casefold().translate(table))


FOLDED_COLUMNS = {_fold(name): entity for entity, names in COLUMN_TYPES.items() for name in names}


def column_type(header: str) -> str | None:
    return FOLDED_COLUMNS.get(_fold(header))


def load_terms(cwd: Path | None = None) -> list[tuple[str, str]]:
    """Słownik użytkownika `<strefa>/_slownik.txt`: wiersz `wartość` albo `TYP: wartość`, `#` = komentarz."""
    terms = []
    for zone in zones(cwd):
        path = zone / TERMS_FILE
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            entity, sep, value = line.partition(":")
            if sep and entity.strip().upper() in ENTITIES and value.strip():
                terms.append((entity.strip().upper(), value.strip()))
            else:
                terms.append(("INNE", line))
    return sorted(terms, key=lambda t: -len(t[1]))


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1250", errors="replace")


def sniff_dialect(text: str, suffix: str) -> type[csv.Dialect] | csv.Dialect:
    if suffix == ".tsv":
        return csv.excel_tab
    try:
        return csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        return csv.excel


def write_csv(rows: list[list[str]], dialect) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, dialect=dialect, lineterminator="\n").writerows(rows)
    return buffer.getvalue()


def anonymize_file(source: Path, target_dir: Path, anonymizer: Anonymizer) -> list[Path]:
    """Zapisuje kopię zanonimizowaną. Word i PDF → .md, Excel → .csv na arkusz, CSV/TSV po kolumnach."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import flowkit_exec as fx

    if source.stat().st_size > MAX_BYTES:
        raise ValueError("plik jest zbyt duży")
    suffix = source.suffix.lower()
    stem = source.stem
    target_dir.mkdir(parents=True, exist_ok=True)
    if suffix in (".csv", ".tsv"):
        text = read_text(source)
        dialect = sniff_dialect(text, suffix)
        rows = list(csv.reader(io.StringIO(text), dialect))
        out = target_dir / f"{stem}{suffix}"
        out.write_text(write_csv(anonymizer.table(rows), dialect), encoding="utf-8", newline="")
        return [out]
    if suffix in (".xlsx", ".xlsm"):
        outputs, sheet, rows = [], None, []

        def flush() -> None:
            if sheet is not None:
                safe_sheet = re.sub(r"[^\w-]+", "_", sheet)
                out = target_dir / f"{stem}.{safe_sheet}.csv"
                out.write_text(write_csv(anonymizer.table(rows), csv.excel), encoding="utf-8", newline="")
                outputs.append(out)

        for line in fx.excel_lines(source):
            if line.startswith("# Arkusz: "):
                flush()
                sheet, rows = line.removeprefix("# Arkusz: "), []
            else:
                rows.append(line.split("\t"))
        flush()
        return outputs
    if suffix in (".docx", ".dotx", ".pdf"):
        lines = fx.word_lines(source) if suffix != ".pdf" else fx.pdf_lines(source)
        out = target_dir / f"{stem}.md"
        out.write_text(anonymizer.text("\n".join(lines)) + "\n", encoding="utf-8", newline="")
        return [out]
    if suffix in fx.TEXT_SUFFIXES or suffix in (".sql", ".html", ".htm", ".eml") or fx.is_text_file(source):
        out = target_dir / source.name
        out.write_text(anonymizer.text(read_text(source)), encoding="utf-8", newline="")
        return [out]
    raise ValueError(f"nieobsługiwany format: {suffix or 'brak rozszerzenia'}")


def ensure_ignored(cwd: Path | None = None) -> list[str]:
    """Strefa poza wyszukiwaniem (plik `.ignore` dla ripgrep) i poza gitem (`.git/info/exclude`)."""
    base = (cwd or Path.cwd()).resolve()
    notes = []
    for zone in zones(cwd):
        zone.mkdir(parents=True, exist_ok=True)
        ignore = zone / ".ignore"
        if not ignore.exists():
            ignore.write_text("# FlowKit: wyszukiwarki (ripgrep, Grep) pomijają strefę danych wrażliwych\n*\n",
                              encoding="utf-8")
        exclude = base / ".git" / "info" / "exclude"
        if _inside(zone, base) and (base / ".git").is_dir():
            entry = "/" + zone.relative_to(base).as_posix() + "/"
            current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
            if entry not in current.splitlines():
                exclude.parent.mkdir(parents=True, exist_ok=True)
                with exclude.open("a", encoding="utf-8") as handle:
                    handle.write(("" if current.endswith("\n") or not current else "\n") +
                                 f"# FlowKit: strefa danych wrażliwych\n{entry}\n")
                notes.append(f"dopisano {entry} do .git/info/exclude")
    return notes


def collect_files(items: list[str]) -> list[Path]:
    files = []
    for item in items:
        path = Path(item)
        if path.is_dir():
            files += sorted(p for p in path.rglob("*") if p.is_file() and not p.name.startswith(".")
                            and p.name != TERMS_FILE and RESTORED_DIR not in p.parts)
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"nie znaleziono: {item}")
    return files


def entity_set(entities: str | None, add: str | None) -> set[str]:
    chosen = set(DEFAULT_ENTITIES)
    if entities:
        chosen = {e.strip().upper() for e in entities.split(",") if e.strip()}
    if add:
        chosen |= {e.strip().upper() for e in add.split(",") if e.strip()}
    unknown = chosen - set(ENTITIES)
    if unknown:
        raise ValueError(f"nieznane typy: {', '.join(sorted(unknown))} (dostępne: {', '.join(ENTITIES)})")
    return chosen


def pick_engine(name: str) -> tuple[PresidioEngine | None, str]:
    if name == "regex":
        return None, "regex (wybrany)"
    available, detail = presidio_available()
    if not available:
        if name == "presidio":
            raise ImportError(detail)
        return None, f"regex — Presidio: NOT_RUN, {detail}"
    try:
        return PresidioEngine(detail), f"presidio + spaCy {detail}"
    except Exception as error:  # niezgodna wersja Presidio lub uszkodzony model: w trybie auto bez NER
        if name == "presidio":
            raise ImportError(f"Presidio nie uruchomił się: {type(error).__name__}: {error}") from error
        return None, f"regex — Presidio: NOT_RUN, błąd uruchomienia ({type(error).__name__})"


def cmd_anonymize(args: argparse.Namespace) -> int:
    base = Path.cwd().resolve()
    out_root = Path(args.out or DEFAULT_OUT)
    if in_zone(out_root):
        print("BŁĄD: katalog wyniku nie może leżeć w strefie danych wrażliwych")
        return 2
    entities = entity_set(args.entities, args.add)
    engine, engine_label = pick_engine(args.engine)
    vault = Vault(vault_file())
    anonymizer = Anonymizer(vault, entities, engine, args.threshold, load_terms())
    print(f"Silnik: {engine_label}. Typy: {', '.join(sorted(entities))}.")
    for note in ensure_ignored():
        print(f"Strefa: {note}")
    failed = 0
    for source in collect_files(args.paths):
        resolved = source.resolve()
        zone = next((z for z in zones() if _inside(resolved, z)), None)
        relative = resolved.relative_to(zone) if zone else (resolved.relative_to(base) if _inside(resolved, base)
                                                            else Path(resolved.name))
        before = dict(anonymizer.found)
        try:
            outputs = anonymize_file(source, out_root / relative.parent, anonymizer)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            failed += 1
            print(f"FAIL {relative.as_posix()}: {error}")
            continue
        except ImportError as error:
            failed += 1
            print(f"BRAK BIBLIOTEKI {relative.as_posix()}: {error}")
            continue
        delta = {k: v - before.get(k, 0) for k, v in anonymizer.found.items() if v - before.get(k, 0)}
        summary = ", ".join(f"{k} {v}" for k, v in sorted(delta.items())) or "nie wykryto danych"
        for out in outputs:
            print(f"OK   {relative.as_posix()} → {out.as_posix()} ({summary})")
    vault.save()
    if engine is None:
        print("Uwaga: bez Presidio imiona i nazwiska są wykrywane tylko w kolumnach CSV/XLSX, po formach "
              "Pan/Pani/Dr i ze słownika _slownik.txt. Sprawdź wynik poleceniem pii-scan.")
    print("Pracuj tylko na plikach z katalogu wyniku. Pseudonimy PII_TYP_NNN zostaw bez zmian; "
          "prawdziwe wartości podstawi pii-restore.")
    return 2 if failed else 0


# --- Przywracanie --------------------------------------------------------------------

def restore_text(text: str, vault: Vault, escape=None) -> tuple[str, int, set[str]]:
    count, unknown = 0, set()

    def replace(match: re.Match) -> str:
        nonlocal count
        value = vault.value(match.group(0))
        if value is None:
            unknown.add(match.group(0))
            return match.group(0)
        count += 1
        return escape(value) if escape else value

    return TOKEN.sub(replace, text), count, unknown


def xml_escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def restore_file(source: Path, target: Path, vault: Vault) -> tuple[int, set[str]]:
    suffix = source.suffix.lower()
    target.parent.mkdir(parents=True, exist_ok=True)
    if suffix in (".docx", ".dotx", ".xlsx", ".pptx"):
        total, unknown = 0, set()
        with zipfile.ZipFile(source) as archive, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
            for item in archive.infolist():
                data = archive.read(item.filename)
                if item.filename.endswith(".xml"):
                    text, count, missing = restore_text(data.decode("utf-8"), vault, xml_escape)
                    data, total, unknown = text.encode("utf-8"), total + count, unknown | missing
                out.writestr(item, data)
        return total, unknown
    text = read_text(source)
    if suffix in (".csv", ".tsv"):
        dialect = sniff_dialect(text, suffix)
        rows, total, unknown = [], 0, set()
        for row in csv.reader(io.StringIO(text), dialect):
            cells = []
            for cell in row:
                value, count, missing = restore_text(cell, vault)
                cells.append(value)
                total, unknown = total + count, unknown | missing
            rows.append(cells)
        target.write_text(write_csv(rows, dialect), encoding="utf-8", newline="")
        return total, unknown
    escape = {".sql": lambda v: v.replace("'", "''"), ".html": xml_escape, ".htm": xml_escape,
              ".xml": xml_escape}.get(suffix)
    restored, total, unknown = restore_text(text, vault, escape)
    target.write_text(restored, encoding="utf-8", newline="")
    return total, unknown


def cmd_restore(args: argparse.Namespace) -> int:
    path = vault_file()
    if not path.exists():
        print("BŁĄD: sejf pseudonimów tego projektu jest pusty. Najpierw użyj pii-anonymize.")
        return 2
    vault = Vault(path)
    zone = zones()[0]
    ensure_ignored()
    base = Path.cwd().resolve()
    status = 0
    for source in collect_files(args.paths):
        resolved = source.resolve()
        if in_zone(resolved):
            print(f"FAIL {source.as_posix()}: plik już leży w strefie danych wrażliwych")
            status = 2
            continue
        relative = resolved.relative_to(base) if _inside(resolved, base) else Path(resolved.name)
        target = zone / RESTORED_DIR / relative
        try:
            count, unknown = restore_file(source, target, vault)
        except (OSError, ValueError, UnicodeDecodeError, zipfile.BadZipFile) as error:
            print(f"FAIL {source.as_posix()}: {error}")
            status = 2
            continue
        try:
            shown = target.relative_to(base).as_posix()
        except ValueError:
            shown = target.as_posix()
        print(f"OK   {source.as_posix()} → {shown} (podstawiono {count})")
        if unknown:
            status = max(status, 1)
            print(f"     nieznane pseudonimy (zostały bez zmian): {', '.join(sorted(unknown))}")
    print("Plik z prawdziwymi danymi leży w strefie wrażliwej: agent go nie czyta. Sprawdź go i użyj sam.")
    return status


# --- Ryzyko resztkowe i stan ---------------------------------------------------------

def cmd_scan(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import flowkit_exec as fx

    entities = entity_set(args.entities, args.add)
    engine, engine_label = pick_engine(args.engine)
    print(f"Silnik: {engine_label}.")
    findings = 0
    for source in collect_files(args.paths):
        try:
            lines = fx.document_lines(source)
        except (OSError, ValueError, ImportError, KeyError, zipfile.BadZipFile) as error:
            print(f"FAIL {source.as_posix()}: {error}")
            findings += 1
            continue
        hits = []
        for number, line in enumerate(lines, 1):
            spans = regex_spans(line, entities, load_terms())
            if engine is not None:
                spans += engine.spans(line, entities, args.threshold)
            types = sorted({s.entity for s in merge(spans) if not TOKEN.search(line[s.start:s.end])})
            if types:
                hits.append(f"{number}: {', '.join(types)}")
        findings += len(hits)
        print(f"{'PASS' if not hits else 'FAIL'} {source.as_posix()}" + ("" if not hits else f" ({len(hits)} wierszy)"))
        for hit in hits[:100]:
            print(f"     wiersz {hit}")
    print("Wartości nie są wyświetlane. Sprawdź wskazane wiersze i w razie potrzeby uruchom pii-anonymize.")
    return 1 if findings else 0


def status_lines() -> list[str]:
    base = Path.cwd().resolve()
    lines = [f"Tryb: {mode()} (źródło: {mode_source()}; zmienia tylko użytkownik)"]
    if disabled():
        lines.append("Ochrona danych osobowych jest wyłączona: pracuj na plikach bez anonimizacji, "
                     "nie używaj pii-anonymize, pii-restore ani pii-scan.")
        return lines
    for zone in zones():
        try:
            shown = zone.relative_to(base).as_posix()
        except ValueError:
            shown = str(zone)
        state = "istnieje" if zone.exists() else "nie istnieje (powstanie przy pii-anonymize)"
        ignore = "z .ignore" if (zone / ".ignore").exists() else "bez .ignore"
        lines.append(f"Strefa: {shown}/ — {state}, {ignore}")
    path = vault_file()
    if path.exists():
        counts = Vault(path).counts()
        lines.append(f"Sejf: {path} — pseudonimy: " + (", ".join(f"{k} {v}" for k, v in counts.items()) or "brak"))
    else:
        lines.append(f"Sejf: {path} — pusty")
    available, detail = presidio_available()
    lines.append(f"Presidio: {'AVAILABLE, model ' + detail if available else 'MISSING — ' + detail}")
    return lines


def cmd_status(_: argparse.Namespace) -> int:
    print("\n".join(status_lines()))
    if mode() == "off":
        print("UWAGA: tryb off — agent może czytać strefę danych wrażliwych. Wróć do strict po zakończeniu pracy.")
    return 0


def parser() -> argparse.ArgumentParser:
    main_parser = argparse.ArgumentParser(prog="pii", description=__doc__,
                                          formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = main_parser.add_subparsers(dest="command", required=True)
    for name in ("anonymize", "scan"):
        item = sub.add_parser(name)
        item.add_argument("paths", nargs="+")
        item.add_argument("--engine", choices=("auto", "presidio", "regex"), default="auto")
        item.add_argument("--entities", help="pełna lista typów, np. OSOBA,PESEL,EMAIL")
        item.add_argument("--add", help="typy dodane do domyślnych, np. LOKALIZACJA,ORGANIZACJA")
        item.add_argument("--threshold", type=float, default=0.5)
        if name == "anonymize":
            item.add_argument("--out", help=f"katalog wyniku (domyślnie {DEFAULT_OUT}/)")
    restore = sub.add_parser("restore")
    restore.add_argument("paths", nargs="+")
    sub.add_parser("status")
    return main_parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        args = parser().parse_args(argv)
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    handlers = {"anonymize": cmd_anonymize, "restore": cmd_restore, "scan": cmd_scan, "status": cmd_status}
    if disabled() and args.command != "status":
        print(f"WYŁĄCZONE: ochrona danych osobowych jest wyłączona (tryb disabled, źródło: {mode_source()}). "
              f"Aby użyć pii-{args.command}: {enable_hint()}.")
        return 2
    try:
        return handlers[args.command](args)
    except ImportError as error:
        print(f"BRAK BIBLIOTEKI: {error}")
        return 3
    except (OSError, ValueError) as error:
        print(f"BŁĄD: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
