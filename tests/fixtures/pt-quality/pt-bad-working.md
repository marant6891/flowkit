# Dokument PT/PRD: [Nazwa zmiany]

<!-- Usuń komentarze przed oddaniem dokumentu. -->

## Materiały źródłowe

| ID | Źródło | Typ | Data / wersja | Zakres informacji |
|---|---|---|---|---|
| SRC-001 | Zgłoszenie ZM-200 | Ticket | 01.12.2026 | Zakres zmiany |

## 1. Streszczenie zarządcze

Niniejszy dokument opisuje zmianę. Zmiana jest prosta. Dotyczy eksportu. Dotyczy importu. Dotyczy raportu. Dotyczy uprawnień. Wystarczy dodać przycisk.

## 6. Wymagania funkcjonalne

| ID | Wymaganie | Priorytet | Kryterium akceptacji | Źródło | Status |
|---|---|---|---|---|---|
| FR-001 | Eksport listy do CSV | High | US-001 | SRC-001 | Proponowane |
| FR-001 | Import listy z CSV | Średni | Plik się wczytuje | SRC-001 | Proponowane |
| FR-003 | Raport miesięczny | Niski |  | SRC-001 | Proponowane / Zaakceptowane |
| FR-4 | Uprawnienia do eksportu | Niski | Brak przycisku bez roli | SRC-009 | Proponowane |

## 7. User stories

### US-001: Eksport listy (FR-001)

**Jako** użytkownik **chcę** eksport.

### US-002: Import listy (SRC-001)

| Scenariusz | Mając (Given) | Gdy (When) | Wtedy (Then) |
|---|---|---|---|
| S1 | plik CSV | wczytuję plik |  |

## 14. Plan testów

| ID | Scenariusz | Oczekiwany wynik | Wymaganie |
|---|---|---|---|
| TEST-001 | Wydajność importu | Import trwa krócej niż minuta | - |

Zależność od decyzji OPEN-002.

## 21. Tematy do wyjaśnienia

| ID | Temat | Czego brakuje i na co wpływa | Właściciel decyzji | Priorytet | Status |
|---|---|---|---|---|---|
| OPEN-001 | Format daty | Brak formatu - wpływa na FR-001 | Do wskazania | Średni | Otwarty |
