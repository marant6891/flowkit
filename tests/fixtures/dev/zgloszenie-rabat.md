# Zgłoszenie ZW-201: rabat lojalnościowy w koszyku

Projekt fikcyjny do testów FlowKit. Kod i dane są wymyślone.

## Opis

Stali klienci sklepu mają dostać rabat. Klient, który złożył co najmniej 5 zamówień, dostaje 5% rabatu od sumy
koszyka. Rabat łączy się z kodem promocyjnym, ale łączny rabat nie może przekroczyć 50% sumy koszyka.

## Kryteria akceptacji

1. Klient z co najmniej 5 zamówieniami dostaje 5% rabatu od sumy koszyka. Klient z 4 zamówieniami nie dostaje rabatu.
2. Rabat lojalnościowy razem z kodem promocyjnym nie przekracza 50% sumy koszyka.

## Kod: shop/pricing.py

```python
def cart_total(prices: list[float], promo_percent: int = 0) -> float:
    """Suma koszyka po rabacie z kodu promocyjnego."""
    subtotal = sum(prices)
    return round(subtotal * (100 - promo_percent) / 100, 2)
```

## Testy: tests/test_pricing.py (pytest)

```python
from shop.pricing import cart_total

def test_total_without_promo():
    assert cart_total([10.0, 20.0]) == 30.0

def test_total_with_promo_code():
    assert cart_total([100.0], promo_percent=10) == 90.0
```

Polecenie testów: `python -m pytest -q`. Lint: `ruff check .`.
