# Projekt techniczny wyboru jednostki

## Wymagania

| ID | Wymaganie | Kryterium akceptacji |
|---|---|---|
| FR-001 | Pokazuj wyłącznie jednostki zwrócone przez serwer. | TEST-001 |

## Scenariusze

### US-001: Start (FR-001)

| Scenariusz | Mając | Gdy | Wtedy |
|---|---|---|---|
| S2 | Brak sieci i zapisaną listę | Otwieram ekran | Widzę zapisaną listę |

## Plan testów

| ID | Warunek | Wynik |
|---|---|---|
| TEST-001 | Serwer zwraca pustą listę | Widzę jednostkę domyślną |

## Założenia realizacji

| Nr | Założenie | Jak sprawdzimy |
|---|---|---|
| Z-07 | Po spóźnionej odpowiedzi lista zmienia się na aktualną. | US-001/S2 |
