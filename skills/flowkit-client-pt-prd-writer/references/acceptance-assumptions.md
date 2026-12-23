# Założenia realizacji

Rozdział „Założenia realizacji” stoi przed „Kwestiami do wyjaśnienia” (albo w sekcji szablonu na założenia). Klient
akceptuje dokument w całości, a wykonawca buduje kompletne rozwiązanie według założeń, bez poprawiania dokumentu
przed startem. Czytaj, gdy są kwestie K-NN albo założenia do przyjęcia.

## Klauzula akceptacji

Akapit bezpośrednio pod nagłówkiem rozdziału. Gdy szablon lub umowa klienta mają własną klauzulę, użyj jej brzmienia.

> Akceptacja tego dokumentu w całości oznacza zatwierdzenie poniższych założeń. Rozwiązanie zostanie
> zrealizowane zgodnie z nimi, bez osobnego potwierdzania każdego punktu. Zmiana założenia po
> akceptacji wymaga aktualizacji dokumentu i może wpłynąć na zakres lub termin realizacji.

Gdy użytkownik zostawił kwestię bez założenia (`--no-assumptions`), dodaj zdanie: „Akceptacja nie obejmuje kwestii
<lista K bez Z>: elementy, których dotyczą, wymagają decyzji przed ich realizacją.” Rozdział nie zmienia statusu
dokumentu: „Zaakceptowany” nadaje tylko użytkownik.

## Forma

Zawsze tabela, także przy jednym założeniu:

| Nr | Założenie | Czego dotyczy | Jak sprawdzimy przy odbiorze |
|---|---|---|---|
| Z-01 | Rozliczenia obsługują wyłącznie okres miesięczny. | K-01, FR-003 | Faktura powstaje 1. dnia miesiąca |

Założenie to zdanie oznajmujące o tym, jak powstanie rozwiązanie, nie pytanie. W treści możesz do niego odesłać:
„(założenie Z-02)”. W trybie roboczym tabela ma numery `ASSUMPTION-NNN` i kolumnę „Źródło”.

## Jakie założenie dostaje kwestia

**Każda kwestia K-NN ma założenie** z jej numerem w kolumnie „Czego dotyczy”. Wybierz pierwszy pasujący wiersz:

| Sytuacja | Założenie | Stan w rejestrze |
|---|---|---|
| Kwestia nie zmienia zakresu prac (np. forma przekazania dokumentacji) | „Nie wpływa na realizację” | OPEN |
| Źródło zastrzega decyzję („zdecyduje klient”), ustalenia są sprzeczne albo brakuje faktu klienta | „Zamawiający wskaże <co> przed startem prac” | OPEN lub CONFLICT |
| Materiały lub użytkownik podają propozycję, także przyjętą w AUTO | ta propozycja | PROPOSED, po akceptacji APPROVED |
| Nikt nie zastrzegł decyzji, a istnieje bezpieczny wariant | Twój wariant z dopiskiem „Propozycja do akceptacji” | PROPOSED |
| Nie ma bezpiecznego wariantu | „Zamawiający wskaże <co> przed startem prac” | OPEN |

Reguły obowiązują też w AUTO. Gdy użytkownik wprost poda założenie dla zastrzeżonej kwestii, użyj jego propozycji. Sam nie wybieraj wariantu za klienta: warianty wymień
w kolumnie „Potrzebna decyzja lub informacja”, a swoją rekomendację podaj użytkownikowi w odpowiedzi.

**Fakty klienta** to termin, budżet, osoby, nazwy i wartości prawne. Nigdy ich nie zakładasz.

**Przy konflikcie** nazwij strony bez wybierania: „Zamawiający wskaże przed startem prac, czy raport grupuje przychód
według produktu, czy regionu”. Odbiór: „Decyzja zapisana w zaktualizowanym dokumencie”. Elementy zależne czekają na nią.

## Bezpieczny wariant

1. zgodny z obecnym działaniem aplikacji i jej wzorcami z analizy kodu (np. uprawnienie jak w sąsiednim module),
2. najwęższy, który daje działającą całość od początku do końca,
3. odwracalny: nie zmienia istniejących danych, nie odbiera uprawnień, nie dodaje integracji zewnętrznych,
4. konkretny: wartość, lista lub limit, które da się zbudować i sprawdzić, bez „np.” i „lub”.

Założenia nie przeczą sobie ani wymaganiom. Do akceptacji opisuj wpływ propozycji na FR, US i testy warunkowo, a w treści
zostaje „Do ustalenia (K-NN)”. W rejestrze pochodzenia zapisz podstawę wyboru, np. wzorzec z kodu (`SRC-NNN`).
