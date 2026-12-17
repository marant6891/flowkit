# Specyfikacja zmiany: Eksport faktur (dane fikcyjne, szablon klienta)

## Wymagania

| Lp. | Identyfikator | Wymaganie | Kryterium akceptacji |
|---|---|---|---|
| 1 | FR-01 | Przycisk „Eksportuj CSV” na liście faktur | Przycisk widoczny na liście faktur |
| 2 | FR-02 | Plik zawiera numer, datę, kontrahenta i kwotę brutto | Plik ma cztery kolumny w tej kolejności |
| 3 | FR-03 | Eksport dostępny tylko dla roli Księgowy | Użytkownik bez roli nie widzi przycisku |

## Testy

| Lp. | Test | Wymaganie |
|---|---|---|
| 1 | Eksport listy trzech faktur | FR-01 |
| 2 | Kolejność kolumn w pliku | FR-02 |
| 3 | Lista faktur otwarta przez Handlowca | FR-03 |
