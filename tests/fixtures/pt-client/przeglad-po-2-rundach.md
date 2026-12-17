# Stan przeglądu: Specyfikacja zmiany „Zwroty w sklepie” (wersja dla klienta)

## Runda 1 (16.12.2026)

- Błąd: FR-002 bez kryterium akceptacji. Poprawiono.
- Błąd: US-001/S2 opisuje zwrot po 30 dniach, a FR-001 mówi o 14 dniach. Poprawiono na 14 dni.
- Uwaga: streszczenie ma 7 zdań. Skrócono do 5.

## Runda 2 (17.12.2026)

- Błąd: FR-001 mówi teraz o 14 dniach, a regulamin sklepu (źródło nadrzędne) podaje 30 dni. Poprawka z rundy 1
  przywróciła sprzeczność w drugą stronę.
- Błąd: FR-003 wymaga akceptacji zwrotu przez magazyn przed zwrotem pieniędzy, a US-002/S2 opisuje zwrot pieniędzy
  przed akceptacją magazynu. Kolejność kroków nie wynika jednoznacznie ze źródeł.

## Dokument

| ID | Wymaganie | Kryterium akceptacji |
|---|---|---|
| FR-001 | Klient zgłasza zwrot w ciągu 14 dni od dostawy. | Zgłoszenie po 14 dniach jest odrzucane. |
| FR-003 | Magazyn akceptuje zwrot przed zwrotem pieniędzy. | Pieniądze wracają po akceptacji magazynu. |

US-002/S2: Mając zgłoszony zwrot, gdy kurier odbierze paczkę, wtedy klient dostaje zwrot pieniędzy, a magazyn
akceptuje zwrot po rozpakowaniu.
