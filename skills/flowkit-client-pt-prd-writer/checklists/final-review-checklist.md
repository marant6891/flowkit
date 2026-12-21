# Checklist końcowa dokumentu PT/PRD

## A. Test pochodzenia treści (najważniejszy)
- [ ] Każdy przykład komunikatu (JSON, XML) ma pod sobą tabelę opisu pól (Pole | Typ | Wymagane | Opis) z wierszem dla każdego pola, także zagnieżdżonego.
- [ ] Wersja dla klienta: poza sekcjami API, integracji i modelu danych brak ścieżek plików, nazw funkcji, kluczy uprawnień i adresów stron (nazwy biznesowe; szczegóły w rejestrze pochodzenia).
- [ ] Każde zdanie merytoryczne ma źródło (SRC-NNN, plik:linia) albo oznaczenie ASSUMPTION / OPEN / DO POTWIERDZENIA.
- [ ] Każde pole, kolumna, licznik i raport ma podane, skąd system weźmie wartość, kto ją zmienia i co widać, gdy jej brakuje. Brak wiedzy to OPEN albo K-NN.
- [ ] Integracje, pochodzenie danych, liczby, terminy i role porównano z otwartym źródłem (`references/source-check.md`).
- [ ] Żaden priorytet, termin, właściciel, miara ani próg nie został nadany bez źródła.
- [ ] Nie dodano funkcji, ról, integracji, NFR, ryzyk ani etapów spoza materiałów.
- [ ] Propozycje autora są wyłącznie w sekcji „Rekomendacje”.
- [ ] Opis kodu/architektury pochodzi z faktycznej analizy; przy braku dostępu jest „Nie analizowano”.
- [ ] Diagram (jeśli jest) zawiera tylko komponenty opisane w tekście; nie jest przykładem z szablonu.
- [ ] Streszczenie zarządcze nie wprowadza nowych faktów.
- [ ] Nazwy i terminy są takie jak w materiałach klienta.

## B. Szablon
- [ ] Użyto szablonu użytkownika (jeśli był) - kolejność, numeracja, nazwy sekcji, style zachowane.
- [ ] Brak pozostawionych placeholderów i tekstów instruktażowych szablonu.
- [ ] Szablon użytkownika: sekcje niedotyczące mają „Nie dotyczy.”; szablon zapasowy: sekcji niedotyczących nie ma, są wymienione jednym zdaniem w Zakresie. Sekcje bez danych mają „Brak danych - OPEN-NNN”.
- [ ] Metryczka i historia zmian są wypełnione (nieznane pola: DO POTWIERDZENIA).
- [ ] Format pliku zgodny z szablonem / prośbą; dokument otwarty i sprawdzony wizualnie.

## C. Kompletność (w granicach zakresu zmiany)
- [ ] Cel i zakres (w / poza zakresem i Non-Goals) są jednoznaczne.
- [ ] Każde FR ma ID, kryterium akceptacji, źródło i status.
- [ ] Każda US ma kryteria akceptacji w formacie Given-When-Then (Gherkin), ze słowami kluczowymi po polsku: Mając, gdy, wtedy.
- [ ] Zdefiniowano listę kryteriów Definition of Done (DoD) dla zmiany.
- [ ] Każde FR ma co najmniej jeden test. Dla każdego FR, NFR i Z sprawdzono warunki, czynność i oczekiwany wynik według [oceny semantycznej](../references/review-client.md#ocena-semantyczna).
- [ ] Integracje i zmiany danych (jeśli są) mają opis, obsługę błędów / migrację lub OPEN.
- [ ] Ryzyka mają działanie łagodzące i właściciela (lub DO POTWIERDZENIA).

## D. Spójność
- [ ] ID w formacie trzycyfrowym, bez duplikatów i luk w odwołaniach.
- [ ] Tabele, tekst, macierz śledzenia i diagram są ze sobą zgodne.
- [ ] Brak sprzecznych wymagań; sprzeczności w źródłach są w OPEN.
- [ ] Każde OPEN i ASSUMPTION z treści występuje w sekcji końcowej.
- [ ] `check_pt_quality.py` nie zgłasza `FAIL`. Przy `INCOMPLETE` zapisano wynik [kontroli ręcznej](../references/source-check.md#interpretacja-wyniku). Każde `WARN` poprawiono albo uzasadniono w odpowiedzi. W istniejącym dokumencie numeracja i układ tabel klienta zostają bez zmian.
- [ ] Statusy, priorytety i wymagalność w tabelach mają polskie nazwy (sprawdza je też `check_pt_quality.py`).
- [ ] Każdy proces, przepływ, integracja i relacja między systemami ma w planie decyzję „Diagram” albo „Bez diagramu” z powodem.
- [ ] Diagramy (jeśli są) przeszły `diagram-quality-checklist.md`.

## E. Krytyczny przegląd
- [ ] Sprawdzono przypadki brzegowe, błędy i ścieżki alternatywne każdego kluczowego wymagania.
- [ ] Każde wymaganie można zweryfikować testem lub obserwacją.
- [ ] Nie ma sprzeczności między wymaganiami, procesem, diagramami i planem testów.
- [ ] Założenia ukryte w treści zapisano jako `ASSUMPTION-NNN` albo `OPEN-NNN`.
- [ ] Wnioski spoza źródeł oznaczono jako interpretacja; nic nie wywnioskowano z samych nazw pól lub klas.
- [ ] Wariant pełny: wymagania bez testu i testy bez wymagania wypisano w odpowiedzi; brak fikcyjnych powiązań.

## E1. Jakość dla klienta
- [ ] Dokument zrozumiały dla osoby nietechnicznej; skróty w słowniku.
- [ ] Wskazano, kto musi podjąć jakie decyzje.
- [ ] Długość adekwatna do wielkości zmiany - brak treści „na wypełnienie”.
- [ ] Brak sformułowań bagatelizujących pracochłonność lub sugerujących „łatwe reużycie” (*„proste”*, *„wystarczy”*, *„gotowa podstawa”*, *„drobna zmiana”*).
- [ ] Sekcje techniczne są spójne z wybranym profilem stylu (domyślnie **zrównoważonym**: komponenty powiązane z rolą i wpływem na system, bez suchego wyliczania nazw z kodu).

## E2. Zwięzłość
- [ ] Objętość mieści się w tabeli z Etapu 5 SKILL.md albo przekroczenie jest uzasadnione.
- [ ] Każda informacja występuje raz; w innych sekcjach jest tylko jej ID (kryteria akceptacji nie są powielone w FR, US, testach i macierzy).
- [ ] Brak zdań wprowadzających przed tabelami, wypełniaczy („Niniejszy dokument…”, „W ramach zmiany…”) i podsumowań sekcji.
- [ ] Streszczenie zarządcze ma najwyżej 5 zdań; kontekst - jeden akapit.
- [ ] Mała zmiana bez szablonu użytkownika: użyto wariantu skróconego (6 rozdziałów, 1-3 strony).
- [ ] Żadna tabela nie ma mniej niż 3 wierszy, chyba że narzuca ją szablon użytkownika.
- [ ] Każdy scenariusz Given-When-Then opisuje odrębne zachowanie; DoD nie zawiera ogólnych formułek.

## G. Wersja dla klienta (domyślna; pomijaj tylko w trybie roboczym lub końcowym)
- [ ] Treść, tabele, streszczenie i podsumowania nie zawierają oznaczeń źródeł, identyfikatorów roboczych, „DO POTWIERDZENIA”, „Brak danych”, interpretacji ani kolumn „Źródło”.
- [ ] Brakujące informacje w treści to wyłącznie odwołania „Do ustalenia (K-NN)”; metryczka i streszczenie zarządcze nie mają odwołań K-NN/Z-NN, „Do ustalenia” ani zdań o kwestiach.
- [ ] Ostatni rozdział „Kwestie do wyjaśnienia” zawiera każdą kwestię K-NN w języku klienta, bez wewnętrznych obaw i identyfikatorów.
- [ ] Rozdział „Założenia realizacji” przed kwestiami ma klauzulę, że akceptacja dokumentu w całości zatwierdza założenia. Każda kwestia K-NN ma założenie Z-NN (zdanie oznajmujące) albo wpis „Nie wpływa na realizację”. Założenia są konkretne, spójne z wymaganiami, scenariuszami i testami, a razem dają działającą całość (wyjątek: rezygnacja użytkownika). Przy braku bezpiecznego wariantu lub konflikcie założenie brzmi „Zamawiający wskaże <co> przed startem prac”. Sprawdź stan każdej propozycji w rejestrze i wyłączenie z akceptacji kwestii, dla których użytkownik zrezygnował z założenia.
- [ ] `check_pt_quality.py` uruchomiono z `--register`; każdy element dokumentu ma wpis w rejestrze.
- [ ] Rejestr pochodzenia z mapowaniem K-NN ↔ OPEN-NNN i Z-NN ↔ ASSUMPTION-NNN oddano poza dokumentem.
- [ ] `check_client_version.py --mode client` zwraca `PASS`. Gdy użytkownik zrezygnował z założeń, użyto `--no-assumptions`, a przy własnej nazwie sekcji `--questions-heading`.

## F. Tryb „Dokument końcowy bez dopisków” (tylko gdy użytkownik o niego poprosił)
- [ ] Użytkownik wprost poprosił o wersję bez dopisków; tryb nie został włączony domyślnie.
- [ ] Dokument ma dokładnie strukturę udostępnionego szablonu - żadnych sekcji dodanych przez skill (Materiały źródłowe, Założenia, Tematy do wyjaśnienia, Rekomendacje), o ile szablon ich nie przewiduje.
- [ ] Wyszukiwanie w dokumencie nie znajduje: `SRC-`, `ŹRÓDŁO:`, `ASSUMPTION-`, `OPEN-`, `Q-`, `REC-`, `DO POTWIERDZENIA`, „Nie analizowano”, „Brak danych”, kolumn „Źródło” spoza szablonu, placeholderów `[...]` ani komentarzy.
- [ ] Każda luka (OPEN) i każde założenie (ASSUMPTION) zostały przed generowaniem rozstrzygnięte decyzją użytkownika: uzupełnione / zatwierdzone / pominięte / zapisane neutralnym sformułowaniem.
- [ ] Żadna luka nie została wypełniona treścią spoza źródeł - test pochodzenia (sekcja A) wykonano na rejestrze pochodzenia.
- [ ] Rejestr pochodzenia przekazano użytkownikowi poza dokumentem (osobny plik lub odpowiedź) wraz z listą miejsc o neutralnym sformułowaniu.
- [ ] Status dokumentu w metryczce jest taki, jaki wskazał użytkownik.

## Prosty język (`<runtime>/procedures/plain-language.md`)
- [ ] Najważniejsze na początku: każda sekcja zaczyna się od tego, co ustalono albo czego wymagamy.
- [ ] Zdania do 20 słów (EN: 25); czasowniki zamiast rzeczowników („wdrożyć”, nie „dokonać wdrożenia”).
- [ ] Bez korpomowy i kalk („zaparkować”, „zaadresować”, „na ten moment”, „To, co…, to…”, „To drugi raz, gdy…”); w EN bez fałszywych przyjaciół (*actual*, *eventually*).
- [ ] Szyk naturalny: to, co znane, na początku zdania, a nowe na końcu; strona czynna, gdy wiadomo, kto działa.
- [ ] Skróty rozwinięte przy pierwszym użyciu, chyba że są w słowniku projektu.
- [ ] `plain-check` (wersja dla klienta i końcowa: z `--strict`) nie zgłasza błędów; ostrzeżenia poprawione albo uzasadnione.
