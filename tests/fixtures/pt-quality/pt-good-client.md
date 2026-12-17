# Eksport faktur do pliku CSV (dane fikcyjne)

**Wersja:** 1.0 · **Data:** 12.12.2026 · **Status:** Do akceptacji

## 1. Cel i zakres

Księgowość pobiera dziś faktury tylko jako PDF i przepisuje dane do arkusza. Zmiana dodaje eksport listy faktur do pliku CSV.

- **W zakresie:** przycisk eksportu na liście faktur; plik CSV z czterema kolumnami.
- **Poza zakresem:** import faktur z pliku.

## 2. Wymagania

| Nr | Wymaganie | Kryterium akceptacji |
|---|---|---|
| FR-001 | Przycisk „Eksportuj CSV” na liście faktur | Mając listę 3 faktur, gdy klikam „Eksportuj CSV”, wtedy pobieram plik z 3 wierszami. |
| FR-002 | Plik zawiera numer, datę, kontrahenta i kwotę brutto | Mając listę faktur, gdy otwieram plik, wtedy widzę cztery kolumny w tej kolejności. |
| FR-003 | Eksport dostępny tylko dla roli Księgowy | Mając rolę Handlowiec, gdy otwieram listę faktur, wtedy nie widzę przycisku eksportu. |

## 3. Testy i odbiór

- Scenariusze z kryteriów akceptacji FR-001, FR-002 i FR-003 zaliczone na środowisku testowym.
- Regresja: eksport PDF działa jak przed zmianą (FR-001).

## 4. Kwestie do wyjaśnienia

| Nr | Kwestia | Czego dotyczy | Potrzebna decyzja lub informacja | Kto decyduje |
|---|---|---|---|---|
| K-01 | Limit liczby faktur | FR-001 | Ile faktur może zawierać jeden plik | Do wskazania |

### Przyjęte założenia do potwierdzenia

- Z-01 Separator pliku to średnik. Czy to potwierdzają Państwo?
