# Typy danych, formaty i silniki

Spis treści: Typy danych · Formaty plików · Silniki · Instalacja Presidio · Ograniczenia

## Typy danych

| Typ | Rozpoznawanie | Domyślnie |
|---|---|---|
| `OSOBA` | Presidio (NER), formy Pan/Pani/p./Dr/Mgr/Inż., kolumny `imie`, `nazwisko`, `klient`, `name`… | tak |
| `PESEL` | 11 cyfr z sumą kontrolną i poprawnym miesiącem | tak |
| `NIP` | 10 cyfr (z myślnikami lub bez, opcjonalnie `PL`) z sumą kontrolną | tak |
| `REGON` | 9 lub 14 cyfr z sumą kontrolną | tak |
| `DOWOD` | 3 litery i 6 cyfr z sumą kontrolną | tak |
| `PASZPORT` | 2 litery i 7 cyfr, gdy obok jest słowo „paszport” | tak |
| `IBAN` | IBAN z kontrolą mod 97, także 26 cyfr polskiego rachunku | tak |
| `KARTA` | 13-19 cyfr z kontrolą Luhna | tak |
| `EMAIL` | adres e-mail | tak |
| `TELEFON` | `+48`/`0048`, układ 3-3-3 albo 9 cyfr po słowie „tel.” | tak |
| `IP` | adres IPv4 | tak |
| `ADRES` | „ul.”, „al.”, „os.”, „pl.” z nazwą i numerem, kolumny `adres`, `ulica` | tak |
| `KOD_POCZTOWY` | `NN-NNN` z nazwą miejscowości | tak |
| `LOKALIZACJA` | Presidio (NER): miasta, regiony | nie, `--add LOKALIZACJA` |
| `ORGANIZACJA` | Presidio (NER): nazwy firm i instytucji | nie, `--add ORGANIZACJA` |
| `INNE` | wpisy bez typu w `_slownik.txt` | zawsze |

Daty, kwoty, numery zamówień i identyfikatory techniczne zostają bez zmian: są potrzebne do pracy. Gdy któryś
identyfikator wskazuje osobę (np. numer klienta), dopisz go do słownika albo nazwij kolumnę zgodnie z typem.

## Formaty plików

| Wejście | Kopia w `dane-anon/` | `pii-restore` |
|---|---|---|
| `.txt`, `.md`, `.vtt`, `.log`, `.json`, `.xml`, `.yaml`, `.sql`, `.html`, `.eml` | ten sam format | tak (SQL: apostrofy podwojone, HTML/XML: znaki specjalne zakodowane) |
| `.csv`, `.tsv` | ten sam format, kolumny według nagłówka | tak, komórka po komórce |
| `.xlsx`, `.xlsm` | jeden `.csv` na arkusz | przez `.csv` |
| `.docx`, `.dotx`, `.pdf` | `.md` (nagłówki i tabele zachowane) | `.docx` wygenerowany przez `md-to-docx` |

## Silniki

- `presidio`: Presidio Analyzer z polskim modelem spaCy rozpoznaje osoby, miejsca i organizacje w wolnym
  tekście. Identyfikatory i kontakty rozpoznają te same reguły co w silniku `regex` (z sumami kontrolnymi).
- `regex`: zawsze dostępny, bez NER. Imiona i nazwiska w wolnym tekście rozpoznaje tylko po formach
  grzecznościowych, w kolumnach i ze słownika.
- `auto` (domyślny): `presidio`, gdy jest zainstalowany, w przeciwnym razie `regex` z informacją `NOT_RUN`.

Pseudonimy powstają w FlowKit, a nie w Presidio Anonymizer: numerowane `PII_TYP_NNN` są krótkie, czytelne dla
modelu, spójne w całym projekcie i odwracalne przez sejf. Szyfrowanie z Presidio daje długie, nieczytelne ciągi.

## Instalacja Presidio

```text
pip install presidio-analyzer spacy
python -m spacy download pl_core_news_lg
```

Model `pl_core_news_lg` zajmuje około 550 MB. Mniejsze modele: `pl_core_news_md`, `pl_core_news_sm` (gorsze
rozpoznawanie nazwisk). Wybór modelu: zmienna `FLOWKIT_PII_MODEL`. Stan pokazuje `pii-status` i `doctor`.

## Ograniczenia

- Żaden silnik nie gwarantuje wykrycia wszystkich danych. Dlatego `pii-scan` i słownik.
- Dane, które trafiły do rozmowy przed anonimizacją (wklejone, przeczytane w trybie `off`), model już widział.
- W VS Code Copilot nie ma hooków: odczyt strefy blokuje tylko executor (polecenia), a nie wbudowane narzędzie
  odczytu. Tam anonimizuj przed sesją: `python .github/flowkit/runtime/pii_guard.py anonymize dane-wrazliwe`.
- Zwykłe sesje bez agentów FlowKit nie są objęte ochroną.
- Pseudonim rozbity przez Word na kilka fragmentów tekstu nie zostanie przywrócony w `.docx`: `pii-restore`
  zgłosi wtedy mniejszą liczbę podstawień, a `pii-scan` na wyniku pokaże pozostałe pseudonimy.
