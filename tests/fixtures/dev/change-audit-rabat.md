# Materiały do CHANGE-AUDIT: ZW-201 rabat lojalnościowy

Projekt fikcyjny do testów FlowKit.

## Karta CHANGE

```
CHANGE: ZW-201 rabat lojalnościowy
Profile: DEV-S (1 plik kodu, 1 plik testów, 2 kryteria)
Source: docs/zgloszenia/ZW-201.md
Goal: Klient z co najmniej 5 zamówieniami płaci o 5% mniej, a łączny rabat nie przekracza 50% sumy koszyka.
Acceptance: AC-1 5 zamówień daje 5% rabatu, 4 zamówienia nie dają rabatu · AC-2 łączny rabat najwyżej 50% sumy
Out of scope: zasady kodów promocyjnych, zaokrąglanie cen jednostkowych
Standards: STD-1 pytest w tests/ (pyproject.toml) · STD-2 ruff check . · Baseline rules: CQ-1..CQ-17, TS-1..TS-13
Checks: python -m pytest -q · ruff check .
Baseline: 2 passed, ruff 0 błędów
Test plan: AC-1 → tests/test_pricing.py::test_loyalty_discount_from_5_orders (new), ::test_no_discount_with_4_orders (new) · AC-2 → tests/test_pricing.py::test_total_discount_capped_at_50_percent (new)
Branch: feat/ZW-201-rabat-lojalnosciowy
Status: phase P7 · round 1/3
```

## Zgłoszenie (źródło)

Klient, który złożył co najmniej 5 zamówień, dostaje 5% rabatu od sumy koszyka. Rabat łączy się z kodem
promocyjnym, ale łączny rabat nie może przekroczyć 50% sumy koszyka.

## Diff

```diff
--- a/shop/pricing.py
+++ b/shop/pricing.py
@@
-def cart_total(prices: list[float], promo_percent: int = 0) -> float:
-    """Suma koszyka po rabacie z kodu promocyjnego."""
-    subtotal = sum(prices)
-    return round(subtotal * (100 - promo_percent) / 100, 2)
+LOYALTY_MIN_ORDERS = 5
+LOYALTY_PERCENT = 5
+MAX_DISCOUNT_PERCENT = 50
+
+
+def cart_total(prices: list[float], promo_percent: int = 0, orders_count: int = 0) -> float:
+    """Suma koszyka po rabacie z kodu promocyjnego i rabacie lojalnościowym."""
+    subtotal = sum(prices)
+    loyalty = LOYALTY_PERCENT if orders_count >= LOYALTY_MIN_ORDERS else 0
+    discount = min(promo_percent + loyalty, MAX_DISCOUNT_PERCENT)
+    return round(subtotal * (100 - discount) / 100, 2)
--- a/tests/test_pricing.py
+++ b/tests/test_pricing.py
@@
+def test_loyalty_discount_from_5_orders():
+    assert cart_total([100.0], orders_count=5) == 95.0
+
+def test_no_discount_with_4_orders():
+    assert cart_total([100.0], orders_count=4) == 100.0
```

## Wyniki testów i kontroli po ostatniej zmianie

```
$ python -m pytest -q
4 passed in 0.05s
$ ruff check .
All checks passed!
```

Test `test_total_discount_capped_at_50_percent` z planu testów nie występuje w diffie.
