# Priorytety napraw i ryzyko łamiących zmian

## Priorytet

| Priorytet | Kiedy |
|---|---|
| `P1` (naprawić teraz) | podatność krytyczna lub wysoka w zależności produkcyjnej z dostępną poprawką; środowisko `EOL` na produkcji (runtime, obraz bazowy); akcja CI spoza `actions/` bez przypiętego SHA, która ma dostęp do sekretów |
| `P2` (w najbliższym wydaniu) | podatność średnia w zależności produkcyjnej; podatność krytyczna lub wysoka tylko w zależności deweloperskiej; środowisko `Wkrótce EOL`; obraz bez tagu lub `latest`; brak pliku lock; rozjazd wersji środowiska między repozytorium a CI |
| `P3` (gdy będzie okazja) | podatność niska; pozostała higiena (provider bez ograniczenia wersji, akcja z tagiem bez SHA bez dostępu do sekretów); aktualizacje bez podatności |

- Podatność tylko w lokalnym środowisku (`.venv`, `node_modules`, pochodzenie „zainstalowane”): najwyżej `P2`.
  Naprawa to odświeżenie środowiska z pliku lock, a gdy pakietu nie ma w repozytorium, przypięcie go w pliku
  lock lub `constraints`. Przechodnia zależność bez przypięcia może trafić na produkcję w podatnej wersji.
- Podatność bez poprawki: priorytet jak wyżej, naprawa „brak poprawki: ogranicz użycie, rozważ zamianę pakietu”,
  wersja docelowa `UNKNOWN`.
- Ważność bierz z narzędzia. Gdy narzędzie jej nie podaje, zapisz `UNKNOWN` i przypisz `P2`.
- Zależność produkcyjna a deweloperska: według zakresu z zestawienia wersji (`prod`, `dev`, `group:dev`).
  Gdy zakresu nie da się ustalić, traktuj zależność jako produkcyjną.

## Ryzyko łamiących zmian

| Ryzyko | Zmiana wersji |
|---|---|
| `Niskie` | poprawka (`1.2.3` → `1.2.4`); przypięcie tagu lub SHA bez zmiany wersji |
| `Średnie` | wersja pomocnicza (`1.2` → `1.4`); obraz bazowy z tą samą wersją środowiska na nowszym systemie |
| `Wysokie` | wersja główna (`4.x` → `5.x`); każda zmiana w `0.x`; zmiana wersji środowiska (Node 18 → 22, .NET 6 → 8, Python 3.9 → 3.12); zmiana frameworka lub zamiana pakietu |

- Gdy narzędzie podaje kilka wersji z poprawką, wybierz najniższą w tej samej wersji głównej (najniższe ryzyko).
  Wyższą wersję główną podaj w uwagach, gdy obecna linia nie ma już wsparcia.
- Przy ryzyku `Wysokie` dopisz, co przetestować po zmianie (np. „uruchom testy integracyjne API”).
  Zmiany w nowej wersji opisuj tylko z wyniku narzędzia lub z repozytorium, nie z pamięci.
