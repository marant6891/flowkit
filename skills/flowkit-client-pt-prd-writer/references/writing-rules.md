# Pisanie treści: Etap 5

Czytaj, gdy piszesz nowy dokument albo dodajesz treść przy aktualizacji.

Spis treści: Jakie sekcje · Zasady pisania · Przykłady komunikatów · Styl sekcji technicznych · Zwięzłość ·
Tematy do wyjaśnienia (wersja robocza).

## Jakie sekcje

**Wariant skrócony** ma tylko rozdziały swojego szablonu. Tabela poniżej ich nie dodaje: wskazuje, czy temat ma się
pojawić jako punkt listy. W **wariancie pełnym i szablonie użytkownika** umieść obszary w odpowiednich sekcjach, tylko
jeśli dotyczą zmiany:

| Obszar | Kiedy |
|---|---|
| Metryczka, historia zmian, streszczenie zarządcze, kontekst i cel, zakres (z „Poza zakresem” i Non-Goals) | zawsze |
| Wymagania funkcjonalne, analiza wpływu, plan testów, Definition of Done | zawsze |
| Ryzyka i zależności | zawsze, tylko zidentyfikowane, ze źródłem |
| Tematy do wyjaśnienia | zawsze (może zawierać „Brak otwartych tematów”) |
| Materiały źródłowe | wersja robocza; w pozostałych trybach rejestr pochodzenia |
| Proces obecny i docelowy, różnice | zmienia się proces lub zachowanie; oceń diagram procesu |
| Role i uprawnienia | zmiana dotyka ról lub uprawnień |
| User Stories ze scenariuszami Given-When-Then | są zmiany widoczne dla użytkownika |
| Wymagania niefunkcjonalne | tylko te wynikające ze źródeł |
| Architektura | zmienia się i jest analiza; oceń diagram architektury lub komponentów |
| Integracje | zmiana ich dotyka; oceń diagram sekwencji, integracji lub przepływu danych |
| Model danych i migracje | zmieniają się dane lub schemat; oceń diagram ER |
| Bezpieczeństwo, RODO, audyt | zmiana dotyka danych osobowych, dostępu lub audytu |
| Wdrożenie i rollback | są informacje o wdrożeniu (inaczej `OPEN-NNN`) |
| Rekomendacje (poza wymaganiami) | opcjonalnie |
| Słownik pojęć | w dokumencie są skróty lub terminy |
| Macierz śledzenia wymagań | od 6 FR, gdy powiązania nie wynikają z kolumn tabel FR, US i TEST |

## Zasady pisania

- Każde FR, US, NFR, INT, DATA i RISK ma źródło: w kolumnie „Źródło” albo w jednym dopisku na końcu akapitu lub punktu,
  a w wersji dla klienta i końcowej w rejestrze pochodzenia. Każde pole, kolumna, licznik i raport ma też
  [pochodzenie danych](./source-check.md#pochodzenie-danych).
- Priorytet, właściciela, termin i miarę wpisuj **tylko ze źródła**, inaczej `DO POTWIERDZENIA` i `OPEN-NNN`.
- Gdy źródło stosuje skalę MoSCoW, użyj kolumny „Wymagalność” ([słownik](./status-vocabulary.md#wymagalność-moscow)).
  Nie przeliczaj jej na Wysoki/Średni/Niski.
- Kryterium akceptacji musi być sprawdzalne. Gdy źródło nie daje podstaw do progu, nie wymyślaj go: zapisz `OPEN-NNN`.
- Streszczenie zarządcze pisz na końcu, z treści dokumentu, bez nowych faktów.
- Wniosek, który nie wynika wprost ze źródła, oznacz w wersji roboczej jako `(interpretacja: SRC-NNN)`.
- Zobacz [przykłady: źródło a zmyślenie](../examples/sourced-vs-invented.md).

## Przykłady komunikatów

Gdy źródła opisują strukturę komunikatu, payload lub kontrakt (JSON, XML), zachowaj w sekcji „Integracje” zwięzły
przykład, **także w wersji dla klienta**: czytają ją też osoby techniczne. Użyj wyłącznie pól ze źródeł i danych
fikcyjnych, bez sekretów i dopisków roboczych.

Pod przykładem, w tej samej sekcji, umieść tabelę `Pole | Typ | Wymagane | Opis`. Każde pole, także zagnieżdżone
(`items[].label`) i atrybut XML, ma wiersz z typem, wymagalnością, znaczeniem i dozwolonymi wartościami.
`check_pt_quality.py` zgłasza brak tabeli i pole bez opisu.

## Styl sekcji technicznych

Dotyczy analizy wpływu, architektury, integracji i modelu danych. Gdy istnieje pokrewny mechanizm, opisz fakt
neutralnie i wskaż zakres prac: analizę dopasowania, rozbudowę lub konfigurację, obsługę błędów, testy regresyjne.

| Profil | Dla kogo | Jak pisać |
|---|---|---|
| **Biznesowy** | zarząd, PM/PO klienta | Wpływ na działanie systemu, procesy, zależności i decyzje. Bez nazw klas, metod i żargonu; szczegóły w przypisie lub załączniku. |
| **Zrównoważony** *(domyślny)* | klient i zespół wdrożeniowy | Moduł, serwis lub integracja pod nazwą zrozumiałą dla klienta, z rolą i wpływem na aplikację i testy. Bez suchego wyliczania plików. |
| **Techniczny** | architekt, zespół klienta | Pełna precyzja: komponenty, endpointy, tabele, kontrakty danych i miejsca w kodzie. |

W wersji dla klienta elementy kodu są tylko w sekcjach technicznych ([zasada](./client-version.md#elementy-kodu)).

## Zwięzłość

Obowiązuje także w szablonie użytkownika: struktura jest jego, a treść w każdej sekcji tak samo krótka.

| Wielkość zmiany | Orientacyjna objętość (bez strony tytułowej, metryczki, założeń i kwestii) |
|---|---|
| Mała: do 3 FR, jeden obszar | 1-3 strony |
| Średnia: 4-10 FR lub kilka obszarów | 4-8 stron |
| Duża: ponad 10 FR, integracje, migracja | do 15 stron; więcej tylko, gdy wymaga tego treść źródeł |

Przekroczenie uzasadnij jednym zdaniem w odpowiedzi.

- **Raz, w jednym miejscu.** Kryterium akceptacji jest w US albo przy FR, nie w obu. Plan testów odwołuje się do
  scenariuszy (`US-001/S1`) i dodaje tylko testy, których nie pokrywają. Ryzyko z Ryzyk ma w analizie wpływu samo ID.
- **Tabela tylko od 3 wierszy**, które porównuje się w tych samych kolumnach. 1-2 elementy zapisz jako punkt listy.
  Nie twórz osobnej tabeli dla każdego typu identyfikatora. **Zawsze tabelą, także przy 1-2 wierszach, są:** metryczka,
  historia zmian, materiały źródłowe, założenia, kwestie (tematy do wyjaśnienia), scenariusze Given-When-Then,
  opis pól komunikatu i tabele narzucone przez szablon użytkownika.
- Komórka tabeli: jedno zdanie, najlepiej do 15 słów. Bez zdań wprowadzających przed tabelą.
- **Bez wypełniaczy:** „Niniejszy dokument…”, „W ramach zmiany…”, „Należy zauważyć, że…”, „Celem sekcji jest…”,
  powtarzanie tytułu sekcji w pierwszym zdaniu, podsumowania na końcu sekcji.
- **Streszczenie zarządcze:** najwyżej 5 zdań. **Kontekst:** najwyżej 1 akapit.
- **Scenariusze:** jedna linia na krok, scenariusz tylko dla odrębnego zachowania (ścieżka główna i przypadki brzegowe
  ze źródła), zwykle 1-3 na US.
- **DoD:** tylko kryteria tej zmiany, bez ogólnych formułek.

## Tematy do wyjaśnienia (wersja robocza)

| ID | Temat | Czego brakuje i na co wpływa | Właściciel decyzji | Priorytet | Status |
|---|---|---|---|---|---|
| OPEN-001 | [Temat] | [Czego brakuje] - wpływa na [FR/US/obszar] | [Osoba/rola ze źródła lub DO POTWIERDZENIA] | Wysoki/Średni/Niski | Otwarty |

Każde OPEN z treści ma tu wiersz. Po decyzji przenieś treść do właściwej sekcji, zmień status na
`ROZSTRZYGNIĘTY (DD.MM.RRRR)` i zaktualizuj wymagania, testy, macierz i historię zmian. Zobacz
[przykład](../examples/open-questions-section.md). Założenia mają tę samą tabelę co [w wersji dla
klienta](./acceptance-assumptions.md#forma), z numerami `ASSUMPTION-NNN` i kolumną „Źródło”.
