# Rejestr pochodzenia: Eksport faktur do pliku CSV (dane fikcyjne)

## Materiały źródłowe

| ID | Źródło | Typ | Data / wersja |
|---|---|---|---|
| SRC-001 | Zgłoszenie ZM-118 | Ticket | 02.12.2026 |
| SRC-002 | Notatka ze spotkania | Notatka | 05.12.2026 |

## Pochodzenie treści

| Element | Co opisuje | Źródło |
|---|---|---|
| FR-001–FR-002 | Przycisk eksportu i zawartość pliku | SRC-001 |
| FR-003 | Uprawnienie do eksportu | SRC-002 |
| Z-01 | Separator pliku | ASSUMPTION-001 |
| K-01 | Limit liczby faktur | OPEN-001 |

## Pochodzenie danych

| Element na ekranie lub w raporcie | Wymaganie | Skąd wartość | Kto ją zmienia | Gdy brak wartości | Źródło |
|---|---|---|---|---|---|
| Kolumny pliku CSV | FR-002 | Rejestr faktur, te same pola co w eksporcie PDF | Księgowość | Pusta komórka | SRC-001 |
