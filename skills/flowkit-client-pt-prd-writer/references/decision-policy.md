# Decyzje w PT i PRD

Przed pisaniem i po każdej zmianie zapisz w wewnętrznym rejestrze stan, podstawę i wersję.
Identyfikator ASSUMPTION lub Z nie przesądza o akceptacji. Reguły obowiązują też w AUTO.

| Stan | Warunek | Skutek |
|---|---|---|
| CONFIRMED | źródło potwierdza fakt w danym zakresie | opisz fakt z odwołaniem do źródła |
| PROPOSED | propozycja AI lub wariant bez decyzji | oznacz w Z „Propozycja do akceptacji”, opisz skutki warunkowo |
| APPROVED | wyraźna akceptacja punktu lub wersji z klauzulą obejmującą ten punkt | zapisz źródło decyzji i wersję, zastosuj w wymaganiach i testach |
| OPEN | brak danych lub bezpiecznego wariantu | pozostaw pytanie bez Z, wyłącz z akceptacji |
| CONFLICT | sprzeczne ustalenia tego samego zakresu | zapisz oba źródła, wyłącz z akceptacji i wstrzymaj zależną zmianę do decyzji |
| SUPERSEDED | nowsza decyzja zastępuje wcześniejszą | zachowaj historię i wskaż następcę, sprawdź zależności |

AUTO, milczenie i wygenerowanie dokumentu nigdy nie nadają statusu APPROVED.
Akceptacja wersji nie obejmuje późniejszych zmian. Kod potwierdza stan obecny, sam nie rozstrzyga celu.
W dokumencie klienta używaj naturalnego języka bez kodów stanów. Dla każdej kwestii bez Z
wymień K w wyłączeniu, użyj --no-assumptions i sprawdź ręcznie pozostałe powiązania K z Z.
W trybie końcowym nierozstrzygnięty konflikt lub istotna luka blokuje wydanie także w AUTO.
