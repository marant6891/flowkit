# Założenia realizacji: jak je wybierać

Uzupełnienie punktu 3a trybu „Wersja dla klienta” w `SKILL.md`. Dotyczy założenia dla kwestii K-NN, gdy
materiały ani użytkownik nie dają propozycji.

## Kolejność wyboru

Wybierz założenie:

1. zgodne z obecnym działaniem aplikacji i jej wzorcami z analizy kodu (np. uprawnienie jak w sąsiednim
   module, podział danych między organizacje),
2. najwęższy wariant, który daje działającą całość od początku do końca,
3. bezpieczny i odwracalny: nie zmienia istniejących danych, nie odbiera uprawnień, nie dodaje integracji
   zewnętrznych,
4. konkretny: wartość, lista lub limit, które da się zbudować i sprawdzić, bez „np.” i „lub”.

## Spójność

Założenia nie przeczą sobie ani wymaganiom. Wymagania, scenariusze US i testy opisują zachowanie według
założeń. W treści dokumentu nadal jest odwołanie „Do ustalenia (K-NN)”.

## Fakty klienta

Nie zakładasz terminu, budżetu, osób, nazw ani wartości prawnych. Gdy bez nich realizacja nie ruszy,
założenie brzmi: „Zamawiający wskaże przed startem prac”.
