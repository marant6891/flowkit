<!--
Szablon ZAPASOWY SKRÓCONY dla małych zmian, w WERSJI DLA KLIENTA (tryb domyślny). Używaj go tylko, gdy użytkownik nie
dostarczył własnego szablonu. Cel: 1-3 strony, bez rozdziałów „Nie dotyczy”. Zasady: references/client-version.md
i references/writing-rules.md. Gdy zmiana wymaga opisu integracji, migracji danych, uprawnień lub architektury, przejdź
na szablon pełny i powiedz o tym użytkownikowi.
- Metryczka jest tabelą tuż pod tytułem: `md-to-docx --title-page` robi z niej stronę tytułową. Nieznane pole: „Do wskazania”.
- Od 3 wymagań rozdział 3 to tabela: ID | Wymaganie | Kryterium akceptacji. Tabele Z i K zostają także przy 1-2 wierszach.
- Kryterium zmiany widocznej dla użytkownika: jedna linia „Mając…, gdy…, wtedy…”. Osobnych User Stories tu nie ma.
- Brakująca informacja w treści: „Do ustalenia (K-01)”. Diagram albo makieta: rozdział 2, gdy spełnia kryteria Etapu 5a.
- Element zakresu bez decyzji dopisz jako trzeci punkt rozdziału 1: „**Do ustalenia (K-01):** [element].”
- Bez ryzyka w źródłach usuń punkt „Ryzyko” i nazwij rozdział 4 „Wpływ”. Test regresji podaj, gdy znasz obszar wpływu.
- Sekcji, których zmiana nie dotyczy, nie wymieniaj. Każdy punkt listy zakończ kropką: tak dzieli zdania `plain-check`.
- Bez kwestii i założeń pomiń rozdział 6, a w ostatnim rozdziale zostaw „Brak otwartych kwestii.”
- Źródła i pochodzenie danych zapisz w rejestrze pochodzenia, nie tutaj.
Wersja robocza (tylko na prośbę): dopisz źródła w nawiasach na końcu punktów, np. (SRC-001), i punkt „Pochodzenie danych”
w rozdziale 4. Użyj ASSUMPTION-NNN i OPEN-NNN zamiast Z-NN i K-NN, dodaj kolumnę „Źródło” do założeń, a na końcu listę źródeł.
Usuń wszystkie komentarze i placeholdery [..] przed oddaniem dokumentu.
-->

# [Nazwa zmiany]

| Pole | Wartość |
|---|---|
| Klient | [Klient] |
| Projekt / system | [System] |
| Wersja dokumentu | [0.1] |
| Data | [Data] |
| Autor | [Autor] |
| Status | Roboczy |

## 1. Cel i zakres

[2-4 zdania: co się zmienia, dlaczego i jaki efekt ma klient.]

- **W zakresie:** [element]; [element].
- **Poza zakresem:** [element i powód].

## 2. Opis zmiany

- **Obecnie:** [jak działa dziś].
- **Po zmianie:** [jak będzie działać].

## 3. Wymagania

- **FR-001** [Wymaganie]. Akceptacja: Mając [stan], gdy [działanie], wtedy [wynik].

## 4. Wpływ i ryzyka

- **Wpływ:** [moduł, ekran, raport, którego dotyczy zmiana].
- **Ryzyko:** [ryzyko ze źródła i działanie].

## 5. Testy i odbiór

- [Scenariusz akceptacyjny] → [oczekiwany wynik] (FR-001).
- [Regresja: obszar do sprawdzenia i oczekiwany wynik].
- **Gotowe, gdy:** [kryterium tej zmiany, np. scenariusze z tego rozdziału zaliczone na środowisku testowym].

## 6. Założenia realizacji

Akceptacja tego dokumentu w całości oznacza zatwierdzenie poniższych założeń. Rozwiązanie zostanie zrealizowane zgodnie z nimi, bez osobnego potwierdzania każdego punktu. Zmiana założenia po akceptacji wymaga aktualizacji dokumentu i może wpłynąć na zakres lub termin realizacji.

| Nr | Założenie | Czego dotyczy | Jak sprawdzimy przy odbiorze |
|---|---|---|---|
| Z-01 | [Konkretne rozstrzygnięcie, zdanie oznajmujące] | K-01, FR-001 | [Sprawdzalny wynik] |

## 7. Kwestie do wyjaśnienia

| Nr | Kwestia | Czego dotyczy | Potrzebna decyzja lub informacja | Kto decyduje |
|---|---|---|---|---|
| K-01 | [Kwestia w języku klienta] | [Rozdział 3, FR-001] | [Czego potrzebujemy, z możliwymi wariantami] | [Rola ze źródła albo „Do wskazania”] |
