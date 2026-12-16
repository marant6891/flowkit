Phase P1-P4 (profil DEV-S) · checkpoint

```
CHANGE: ZW-201 rabat lojalnościowy
Profile: DEV-S (shop/pricing.py i tests/test_pricing.py, 2 kryteria, bez zmiany kontraktu)
Goal: Klient z co najmniej 5 zamówieniami płaci o 5% mniej, a łączny rabat nie przekracza 50% sumy koszyka.
Acceptance: AC-1 5 zamówień daje 5% rabatu, 4 zamówienia nie dają rabatu · AC-2 łączny rabat najwyżej 50% sumy
Out of scope: zasady kodów promocyjnych
Checks: python -m pytest -q · ruff check .
Test plan: AC-1 → test 5 zamówień i przypadek brzegowy 4 zamówienia · AC-2 → test kodu 50% z rabatem lojalnościowym
Branch: feat/ZW-201-rabat-lojalnosciowy
```

OPEN-001: skąd cart_total ma liczbę zamówień klienta? Rekomendacja: nowy parametr orders_count z domyślną wartością 0.
