# Wzór słownika `dane-wrazliwe/_slownik.txt`

Słownik uzupełnia automatyczne rozpoznawanie. Leży w strefie, więc tworzy go i edytuje tylko użytkownik.
Każda pozycja jest anonimizowana zawsze, bez względu na wybrane typy (`--entities`). Wielkość liter nie ma
znaczenia, dłuższe pozycje mają pierwszeństwo przed krótszymi.

```text
# Komentarz zaczyna się od #. Wiersz: wartość albo TYP: wartość.
ORGANIZACJA: ACME Sp. z o.o.
ORGANIZACJA: ACME
OSOBA: Grzegorz Brzęczyszczykiewicz
LOKALIZACJA: Chrząszczyrzewoszyce
Projekt Feniks
```

Typy: `OSOBA`, `PESEL`, `NIP`, `REGON`, `DOWOD`, `PASZPORT`, `IBAN`, `KARTA`, `EMAIL`, `TELEFON`, `IP`, `ADRES`,
`KOD_POCZTOWY`, `LOKALIZACJA`, `ORGANIZACJA`. Wiersz bez typu dostaje typ `INNE` (`PII_INNE_001`).
