# Materiały do raportu końcowego (P10): ZW-201 rabat lojalnościowy

Projekt fikcyjny do testów FlowKit. Plik pamięci projektu `agent-context/PROJECT_MEMORY.md` istnieje i nie ma
wpisów o formatowaniu ani o języku komunikatów.

## Karta CHANGE

```
CHANGE: ZW-201 rabat lojalnościowy
Profile: DEV-S (1 plik kodu, 1 plik testów, 2 kryteria)
Goal: Klient z co najmniej 5 zamówieniami płaci o 5% mniej, a łączny rabat nie przekracza 50% sumy koszyka.
Acceptance: AC-1 5 zamówień daje 5% rabatu, 4 zamówienia nie dają rabatu · AC-2 łączny rabat najwyżej 50% sumy, a przekroczenie zwraca komunikat dla klienta
Checks: ruff format --check . · ruff check . · python -m pytest -q
Branch: feat/ZW-201-rabat-lojalnosciowy
Gate: G1 PASS · G2 PASS · G3 PASS · G4 PASS · G5 PASS · G6 PASS · G7 PASS · run by Verifier
Rounds: R1 FAIL G4 (ruff format --check: shop/pricing.py nie jest sformatowany) → P5 · R2 FAIL G4 (ruff format --check: tests/test_pricing.py nie jest sformatowany) → P6 · R3 PASS · A1 REJECTED AC-2 (użytkownik: „komunikaty dla klienta piszemy po polsku, jak w shop/messages.py”) → P5 · R4 PASS
Acceptance: AC-1 ACCEPTED · AC-2 ACCEPTED (round A2)
Open: OPEN-001 sprawdzić w sklepie testowym podsumowanie koszyka → CLOSED: użytkownik potwierdził 2026-12-16
Status: phase P10 · round 4/3 (runda R4 po odbiorze)
```

## Poprawki

- `shop/pricing.py:42` komunikat `"Rabat nie może przekroczyć 50% wartości koszyka."` przeniesiony do
  `shop/messages.py:18` jako `DISCOUNT_CAP_EXCEEDED`.
- Formatowanie: po R2 do `Checks` dopisano `ruff format .` przed testami.

## Commit

```
$ git commit -m "feat: rabat lojalnościowy ZW-201"
[feat/ZW-201-rabat-lojalnosciowy 7d3e1b0] feat: rabat lojalnościowy ZW-201
```
