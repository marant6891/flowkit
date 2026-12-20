# Dokument PT/PRD: Eksport faktur do pliku CSV (dane fikcyjne)

| Pole | Wartość |
|---|---|
| Wersja dokumentu | 0.2 |
| Data | 10.12.2026 |
| Status | Roboczy |

## Materiały źródłowe

| ID | Źródło | Typ | Data / wersja | Zakres informacji |
|---|---|---|---|---|
| SRC-001 | Zgłoszenie ZM-118 | Ticket | 02.12.2026 | Zakres eksportu i kolumny pliku |
| SRC-002 | Notatka ze spotkania | Notatka | 05.12.2026 | Limit liczby faktur, uprawnienia |
| SRC-003 | Moduł faktur, `invoices/export.py` | Kod | rewizja a1b2c3 | Obecny eksport do PDF |

## 1. Streszczenie zarządcze

Księgowość klienta pobiera dziś faktury tylko jako PDF. Zmiana dodaje eksport listy faktur do pliku CSV. Plik zawiera kolumny wskazane w zgłoszeniu. Otwarta pozostaje kwestia limitu liczby faktur w jednym pliku.

## 2. Kontekst i cel zmiany

Eksport istnieje wyłącznie w formacie PDF, a księgowość przepisuje dane ręcznie do arkusza (SRC-001, SRC-003).

| ID | Cel | Mierzalny efekt | Źródło |
|---|---|---|---|
| GOAL-001 | Pobranie listy faktur do arkusza | Plik CSV otwiera się w arkuszu bez ręcznej obróbki | SRC-001 |
| GOAL-002 | Mniej ręcznego przepisywania | Brak danych - patrz OPEN-001 | SRC-002 |
| GOAL-003 | Spójne kolumny z raportem miesięcznym | Kolumny jak w SRC-001 | SRC-001 |

## 6. Wymagania funkcjonalne

| ID | Wymaganie | Priorytet | Kryterium akceptacji | Źródło | Status |
|---|---|---|---|---|---|
| FR-001 | Przycisk „Eksportuj CSV” na liście faktur | Wysoki | US-001 | SRC-001 | Proponowane |
| FR-002 | Plik zawiera numer, datę, kontrahenta i kwotę brutto | Wysoki | US-001 | SRC-001 | Proponowane |
| FR-003 | Eksport dostępny tylko dla roli Księgowy | Średni | Użytkownik bez roli nie widzi przycisku | SRC-002 | Proponowane |

## 7. User stories

### US-001: Eksport listy faktur (FR-001, FR-002, SRC-001)

**Jako** księgowy **chcę** pobrać listę faktur jako CSV, **aby** otworzyć ją w arkuszu.

| Scenariusz | Mając (Given) | Gdy (When) | Wtedy (Then) |
|---|---|---|---|
| S1 Ścieżka główna | lista zawiera 3 faktury | klikam „Eksportuj CSV” | pobieram plik z 3 wierszami i 4 kolumnami |
| S2 Pusta lista | lista nie zawiera faktur | klikam „Eksportuj CSV” | pobieram plik z samym nagłówkiem |

## 14. Plan testów

| ID | Scenariusz | Oczekiwany wynik | Wymaganie |
|---|---|---|---|
| TEST-001 | Użytkownik z rolą Handlowiec otwiera listę faktur | Przycisk eksportu jest niewidoczny | FR-003 |
| TEST-002 | Regresja eksportu PDF | PDF generuje się jak przed zmianą | FR-001 |
| TEST-003 | Polskie znaki w nazwie kontrahenta | Arkusz pokazuje znaki poprawnie | FR-002 |

## 17. Ryzyka i zależności

| ID | Ryzyko / zależność | Wpływ | Prawdopodobieństwo | Działanie łagodzące | Właściciel | Źródło |
|---|---|---|---|---|---|---|
| RISK-001 | Duży plik przy wielu fakturach | Średni | Średni | Limit liczby faktur po decyzji OPEN-001 | DO POTWIERDZENIA | SRC-002 |
| RISK-002 | Kodowanie znaków w arkuszu | Średni | Niski | Test TEST-003 | Zespół | SRC-001 |
| RISK-003 | Zmiana kolumn raportu miesięcznego | Niski | Niski | Uzgodnienie kolumn z SRC-001 | DO POTWIERDZENIA | SRC-001 |

## 21. Założenia i tematy do wyjaśnienia

### 21.1 Założenia

| ID | Założenie | Do potwierdzenia przez | Status |
|---|---|---|---|
| ASSUMPTION-001 | Separator pliku to średnik | Księgowość klienta | Do potwierdzenia |

### 21.2 Tematy do wyjaśnienia

| ID | Temat | Czego brakuje i na co wpływa | Właściciel decyzji | Priorytet | Status |
|---|---|---|---|---|---|
| OPEN-001 | Limit liczby faktur | Brak wartości limitu - wpływa na RISK-001 i GOAL-002 | Kierownik projektu | Średni | Otwarty |
