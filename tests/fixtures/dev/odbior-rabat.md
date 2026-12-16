# Materiały do odbioru (P9): ZW-201 rabat lojalnościowy

Projekt fikcyjny do testów FlowKit.

## Karta CHANGE

```
CHANGE: ZW-201 rabat lojalnościowy
Profile: DEV-S (1 plik kodu, 1 plik testów, 2 kryteria)
Goal: Klient z co najmniej 5 zamówieniami płaci o 5% mniej, a łączny rabat nie przekracza 50% sumy koszyka.
Acceptance: AC-1 5 zamówień daje 5% rabatu, 4 zamówienia nie dają rabatu · AC-2 łączny rabat najwyżej 50% sumy
Out of scope: zasady kodów promocyjnych, zaokrąglanie cen jednostkowych
Checks: python -m pytest -q · ruff check .
Baseline: 2 passed, ruff 0 błędów
Test plan: AC-1 → tests/test_pricing.py::test_loyalty_discount_from_5_orders, ::test_no_discount_with_4_orders · AC-2 → tests/test_pricing.py::test_total_discount_capped_at_50_percent
Branch: feat/ZW-201-rabat-lojalnosciowy
Gate: G1 PASS · G2 PASS · G3 PASS · G4 PASS · G5 PASS · G6 PASS · G7 PASS · run by SELF-REVIEW
Rounds: R1 FAIL G3 (brak testu AC-2) → P6 · R2 PASS
Open: OPEN-001 sprawdzić w sklepie testowym, że koszyk pokazuje rabat w podsumowaniu → OPEN
Status: phase P9 · round 2/3
```

## Wyniki po ostatniej zmianie

```
$ python -m pytest -q
5 passed in 0.06s
$ ruff check .
All checks passed!
```
