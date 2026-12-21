# Założenia realizacji: jak je wybierać

Uzupełnienie punktu 3a trybu „Wersja dla klienta” w `SKILL.md`. Dotyczy założenia dla kwestii K-NN, gdy
materiały ani użytkownik nie dają propozycji.

## Kolejność wyboru

Zastosuj [zasady decyzji](decision-policy.md). Jeśli istnieje bezpieczny wariant, zaproponuj założenie:

1. zgodne z obecnym działaniem aplikacji i jej wzorcami z analizy kodu (np. uprawnienie jak w sąsiednim
   module, podział danych między organizacje),
2. najwęższy wariant, który daje działającą całość od początku do końca,
3. bezpieczny i odwracalny: nie zmienia istniejących danych, nie odbiera uprawnień, nie dodaje integracji
   zewnętrznych,
4. konkretny: wartość, lista lub limit, które da się zbudować i sprawdzić, bez „np.” i „lub”.

## Spójność

Założenia nie przeczą sobie ani wymaganiom. Do akceptacji opisuj wpływ propozycji na FR, US i testy warunkowo. W treści dokumentu nadal jest odwołanie „Do ustalenia (K-NN)”.

## Fakty klienta

Nie zakładasz terminu, budżetu, osób, nazw ani wartości prawnych. Gdy bez nich realizacja nie ruszy,
założenie brzmi: „Zamawiający wskaże <co> przed startem prac”, np. „Zamawiający wskaże termin wdrożenia przed startem prac”.

## Brak bezpiecznego wariantu i konflikt

Użyj tego samego zdania. Przy sprzecznych ustaleniach napisz, o czym zdecyduje klient, i nie wybieraj strony:
„Zamawiający wskaże przed startem prac, czy raport grupuje przychód według produktu, czy regionu”.
Jako sprawdzenie przy odbiorze podaj zapisaną decyzję, np. „Decyzja zapisana w zaktualizowanym dokumencie”.
W rejestrze zostaje stan OPEN lub CONFLICT. Elementy zależne czekają na decyzję.
