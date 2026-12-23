# Checklist jakości diagramów

## A. Uzasadnienie
- [ ] Wszystkie procesy, przepływy, integracje i relacje z materiałów przejrzano według `references/diagram-selection.md`.
- [ ] Każdy temat spełniający kryterium ma diagram albo zapisany powód rezygnacji.
- [ ] Typ diagramu odpowiada na pytanie stawiane w sekcji.
- [ ] Listy i zestawienia parametrów pozostały listami lub tabelami.

## B. Zgodność ze źródłami
- [ ] Każdy element i połączenie na obrazie ma źródło `SRC-NNN`.
- [ ] Obraz nie zawiera słów „do potwierdzenia”, „do ustalenia” ani elementów niepewnych.
- [ ] Nie dodano systemów, mechanizmów, ról ani kierunków spoza źródeł.
- [ ] Diagram procesu pokazuje jeden stan, a podpis zaczyna się od „Stan obecny:” albo „Stan docelowy:”. Propozycja rozwiązania nie występuje na diagramie stanu obecnego.
- [ ] Każda ścieżka z tabeli ścieżek (warunek, krok, wynik, `plik:linia`) jest na diagramie albo w uwagach jako pominięta z powodem; różnie obsługiwanych ścieżek nie połączono bez analizy.
- [ ] Niewiadome są opisane w „Uwagach do rysunku” pod grafiką i mają pozycję w „Tematach do wyjaśnienia”.
- [ ] Każdy węzeł występuje w tekście dokumentu pod tą samą nazwą, a etykiety połączeń, grup, ról i atrybutów wynikają z dokumentu.
- [ ] Makiety mają kolory aplikacji z kodu lub zrzutu (`screen.style`), jednakowe w całym dokumencie (`screen.style_from`), a generator nie wypisuje `UWAGA`.
- [ ] Makieta na zrzucie: najpierw powstała makieta bazowa zgodna ze zrzutem, a nowy element niczego na niej nie zasłania (`screen.insert` robi miejsce). Pismo, zaokrąglenie i wysokość nowych pól są jak w polach obok.
- [ ] Makieta pokazuje każde wymaganie dotyczące tego ekranu (`screen.requirements`), a rodzaj kontrolki i pole obowiązkowe zgadzają się z opisem wymagania. Element usuwany ma `status: removed`.
- [ ] Po poprawce makiety linie `ZMIANA` generatora obejmują tylko to, o co prosił użytkownik.
- [ ] Makieta ekranu: elementy istniejące i sekcje pochodzą ze zrzutu (etykiety jak na ekranie), nowe i zmienione wskazują wymaganie z dokumentu, miejsce nowego elementu ma pochodzenie (`marked`, `described`, `proposed`), a propozycja ma w podpisie „Propozycja układu do akceptacji”.

## C. Kontrola automatyczna
- [ ] `validate_diagram.py` z `--document` i `--svg-dir` zakończył się wynikiem OK.
- [ ] Kontrola po wyrenderowaniu została wykonana. Jeśli ją pominięto, użytkownik o tym wie.

## D. Dokument
- [ ] Diagram stoi po pierwszym omówieniu zagadnienia, a nie na końcu dokumentu.
- [ ] Każdy diagram ma numer, podpis, zdanie wprowadzające i tekst alternatywny.
- [ ] Numeracja rysunków jest ciągła.
- [ ] Style, nagłówki i stopki szablonu klienta nie zmieniły się.
- [ ] Dokument DOCX otwarto i obejrzano strony z diagramami: grafika mieści się w marginesach, a tekst jest czytelny.

## E. Tryb „Dokument końcowy bez dopisków”
- [ ] Generowanie i walidacja przeszły z `--mode final`.
- [ ] Uwagi pod rysunkami nie zawierają oznaczeń roboczych.
- [ ] Modele z pochodzeniem elementów przekazano poza dokumentem.
