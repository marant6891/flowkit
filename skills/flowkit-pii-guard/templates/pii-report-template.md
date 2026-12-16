# Raport ochrony danych osobowych

Tryb: `strict` | `off` · Silnik: `presidio + spaCy <model>` | `regex (NER: NOT_RUN)`

## Anonimizacja

| Plik źródłowy (strefa) | Kopia | Wykryte dane |
|---|---|---|
| `dane-wrazliwe/<plik>` | `dane-anon/<plik>` | OSOBA 4, PESEL 2, EMAIL 2 |

## Ryzyko resztkowe (`pii-scan`)

| Plik | Wynik | Ocena |
|---|---|---|
| `dane-anon/<plik>` | `PASS` \| `FAIL` (wiersze: …) | fałszywy alarm / dopisano do słownika / do decyzji użytkownika |

## Wynik zadania

- Plik z pseudonimami: `<ścieżka>` (agent go przygotował i sprawdził).
- Plik z prawdziwymi danymi: `dane-wrazliwe/_przywrocone/<ścieżka>` (podstawiono N, nieznane pseudonimy: brak).
  Agent tego pliku nie czytał: sprawdź go przed użyciem.

## Ograniczenia

- <np. bez Presidio imiona w wolnym tekście wykryto tylko po formach Pan/Pani i ze słownika>
- <np. dane, które trafiły do rozmowy przed anonimizacją>
