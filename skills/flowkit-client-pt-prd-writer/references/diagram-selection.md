# Kiedy i jaki diagram

Skill zawsze ocenia, czy procesy, przepływy i relacje opisane w dokumencie warto pokazać graficznie.
Diagram powstaje, gdy poprawia zrozumienie. Jakość dokumentu ma pierwszeństwo przed liczbą diagramów.

Spis treści:
- [Obowiązkowy przegląd tematów](#obowiązkowy-przegląd-tematów)
- [Kiedy nie dodawać diagramu](#kiedy-nie-dodawać-diagramu)
- [Proces: stan obecny i docelowy, wszystkie ścieżki](#proces-stan-obecny-i-docelowy-wszystkie-ścieżki)
- [Makieta ekranu (`screen-mockup`)](#makieta-ekranu-screen-mockup)
- [Plan diagramów](#plan-diagramów)
- [Limity czytelności](#limity-czytelności)

## Obowiązkowy przegląd tematów

Przed pisaniem dokumentu znajdź w materiałach poniższe tematy. Dla każdego znalezionego tematu zapisz decyzję w planie diagramów.

| Temat w materiałach | Diagram jest zasadny, gdy | Typ (`type`) |
|---|---|---|
| Proces biznesowy lub systemowy | Ma co najmniej 3 kroki, decyzję, wyjątek lub ścieżkę alternatywną | `flowchart` |
| Proces z podziałem odpowiedzialności | Zadania przechodzą między co najmniej 2 rolami, zespołami lub systemami | `swimlane` |
| Komunikacja między systemami | Występują co najmniej 3 komunikaty, odpowiedź zwrotna, obsługa błędu lub ważna kolejność, także przy 2 systemach | `sequence` |
| Przepływ danych | Dane przechodzą przez co najmniej 2 etapy lub systemy albo są przekształcane | `data-flow` |
| Integracje | Występują co najmniej 2 integracje albo kierunki komunikacji są istotne dla zmiany | `integration` |
| Relacje między systemami lub komponentami | Co najmniej 3 elementy mają wzajemne zależności | `architecture`, `component`, `dependency` |
| Zmiana stanów obiektu | Obiekt ma co najmniej 3 stany lub przejścia zależne od warunków | `state-machine` |
| Model danych | Co najmniej 3 encje albo 2 relacje | `er` |
| Infrastruktura i wdrożenie | Komponenty działają w co najmniej 2 środowiskach, strefach lub węzłach | `deployment` |
| Etapy i terminy | Co najmniej 3 etapy mają ustaloną kolejność | `timeline` |
| Ścieżka użytkownika | Użytkownik przechodzi przez co najmniej 3 kroki | `user-journey` |
| Powiązania wymagań | Macierz daje więcej niż zwykła tabela dokumentu | `requirement-traceability` |
| Role i dostęp do zasobów | Macierz daje więcej niż zwykła tabela dokumentu | `security-matrix` |
| Zmiana na ekranie aplikacji | Zmiana dodaje lub zmienia pole, przycisk, kolumnę albo sekcję, a użytkownik dostarczył zrzut obecnego ekranu | `screen-mockup` |

Gdy temat spełnia kryterium, domyślną decyzją jest **diagram**. Jeden temat może wymagać dwóch diagramów tylko wtedy, gdy odpowiadają na różne pytania, np. architektura i sekwencja wywołań.

## Kiedy nie dodawać diagramu

Rezygnację z diagramu uzasadnij w planie jednym z powodów:

| Powód | Przykład | Co zrobić |
|---|---|---|
| Treść nie ma struktury ani relacji | Lista wymagań, zestawienie parametrów, pojedyncza informacja | Zostaw listę lub tabelę |
| Temat nie spełnia kryterium | Jeden komunikat A → B bez dodatkowej logiki, sprawdzenie jednego pola przy zapisie | Opisz w zdaniu |
| Źródła nie potwierdzają głównych elementów ani relacji | Wiadomo, że integracja istnieje, ale nie wiadomo między czym | Dodaj `OPEN-NNN`, bez diagramu |
| Diagram powieliłby inny diagram | Ten sam przepływ pokazano już w tej samej sekcji | Odwołaj się do istniejącego rysunku |

Gdy główna struktura jest potwierdzona, a brakuje szczegółu, narysuj tylko potwierdzone elementy, a brak opisz w uwagach pod rysunkiem z `OPEN-NNN`. Niewiadome nigdy nie trafiają na obraz.

Dokument, w którym żaden temat nie spełnia kryteriów, poprawnie pozostaje bez diagramów.

## Proces: stan obecny i docelowy, wszystkie ścieżki

Diagram procesu (`flowchart`, `swimlane`, `sequence`, `state-machine`, `user-journey`) pokazuje **jeden stan**:

| Stan | Co pokazuje | Źródło | Podpis zaczyna się od |
|---|---|---|---|
| Obecny | Co system robi dziś | Kod lub dokumentacja obecnego działania | „Stan obecny:” |
| Docelowy | Co system będzie robić po zmianie | Wymagania, decyzje użytkownika, przyjęte założenia | „Stan docelowy:” |

- Propozycja rozwiązania (nowy krok, nowa kolejność sprawdzeń), której źródła nie potwierdzają jako decyzji,
  należy tylko do stanu docelowego, jako założenie albo kwestia do wyjaśnienia. Nigdy nie trafia do stanu obecnego.
- Gdy zmiana dotyczy procesu, a różnicy nie da się opisać jednym zdaniem, narysuj dwa diagramy: obecny i docelowy.
- **Tabela ścieżek przed rysowaniem.** Dla procesu z kodu spisz w planie diagramów każde rozgałęzienie:
  warunek, następny krok, wynik i `plik:linia`. Każda ścieżka z tabeli jest na diagramie albo w uwagach
  pod rysunkiem jako pominięta, z powodem. Krok wykonywany w kilku gałęziach (np. sprawdzenie kolejki
  po dopasowaniu i bez dopasowania) rysuj w każdej z nich.
- Dwóch ścieżek obsługiwanych różnym kodem nie łącz w jedną, dopóki nie przeanalizujesz obu. Bez analizy
  narysuj je osobno albo zapisz różnicę jako kwestię do wyjaśnienia.

## Makieta ekranu (`screen-mockup`)

Makieta to szkic fragmentu ekranu wokół zmiany, nie projekt graficzny. Podstawą jest zrzut obecnego ekranu
od użytkownika (`screen.basis: screenshot`, domyślnie). Bez zrzutu zapisz brak jako `OPEN-NNN` („Brak zrzutu
ekranu …”). Na prośbę użytkownika możesz wtedy narysować [szkic z kodu](#szkic-z-kodu-bez-zrzutu). Nie rysuj
ekranu z pamięci ani z opisu samego wymagania. Gotową makietę poprawiasz w modelu YAML, nie na obrazie:
[poprawka makiety](./diagram-engine.md#poprawka-makiety-lub-diagramu).

1. **Zrzut to źródło.** Dodaj go do rejestru źródeł (`SRC-NNN`, nazwa ekranu i data). Etykiety elementów
   istniejących przepisz dokładnie jak na zrzucie. Pomiń elementy, których nie da się odczytać.
2. **Pokaż tylko fragment:** sekcję ze zmianą i sąsiednie elementy potrzebne do orientacji, do 16 elementów.
3. **Nowy lub zmieniony element** ma `status: new` albo `changed` i `requirement` z ID wymagania z dokumentu.
4. **Miejsce nowego elementu (`placement`)** ma pochodzenie:

   | Skąd wiadomo, gdzie jest element | `placement` | `placement_source` | Dokument |
   |---|---|---|---|
   | Użytkownik zaznaczył miejsce na zrzucie | `marked` | `SRC-NNN` zrzutu | bez dopisków |
   | Opis jasno wskazuje sąsiedni element lub sekcję („pod polem Kontrahent”) | `described` | `SRC-NNN` opisu | bez dopisków |
   | Autor proponuje miejsce | `proposed` | `ASSUMPTION-NNN` | podpis zawiera „Propozycja układu do akceptacji”; w wersji dla klienta założenie Z-NN z prośbą o potwierdzenie |

   Samo „dodać pole na formularzu” nie wskazuje miejsca: to propozycja. W trybie końcowym miejsce
   rozstrzyga użytkownik przed generowaniem (wtedy `described` ze źródłem jego decyzji).
   Element, który po zmianie znika z ekranu, ma `status: removed` i wymaganie, bez `placement`.
5. **Bez danych przykładowych:** pola są puste, tabela ma tylko nagłówki kolumn.
6. **Elementy z założeń do realizacji.** Nowy element, którego postać wynika z założenia (Z-NN), a nie ze
   źródła, rysujesz tylko jako propozycję: `status: new`, `placement: proposed`, `source` i
   `placement_source` z `ASSUMPTION-NNN`. Nowa sekcja ekranu może mieć źródło `ASSUMPTION-NNN`, gdy zawiera
   wyłącznie takie elementy. Elementy istniejące zawsze pochodzą ze zrzutu, a niewiadomych (`OPEN-NNN`)
   nie rysujesz nigdy.
7. **Nowe okno lub ekran** (np. okno ustawień otwierane z istniejącego ekranu): makieta ma `screen.source`
   ze zrzutu ekranu, z którego okno się otwiera, a wszystkie jej elementy są propozycjami z pkt 6.
   Uwaga o liczbie wyróżnionych elementów jest wtedy oczekiwana: uzasadnij ją jednym zdaniem w odpowiedzi.

8. **Komplet wymagań.** W `screen.requirements` wypisz z dokumentu wszystkie wymagania widoczne na tym ekranie.
   Element wskazuje jedno wymaganie. Zasady tego samego elementu (np. „tylko do odczytu”) zostają w tekście, nie na liście.
   Generator zgłosi wymaganie bez elementu i element spoza listy. Rodzaj kontrolki wynika z opisu: wybór z listy to
   `select`, tak/nie to `checkbox`, jedna z kilku opcji to `radio`, dłuższy tekst to `textarea`, pole obowiązkowe
   ma `required: true`. Gdy opis tego nie rozstrzyga, zapisz założenie albo kwestię, nie zgaduj.
   Pole obowiązkowe tylko w pewnych przypadkach dostaje `required: true`, gdy zrzut pokazuje taki przypadek. Warunek opisz w `remarks`. Gwiazdka jest oznaczeniem makiety, nie wymaganiem jej wyglądu.

### Kolejność: najpierw makieta bazowa, potem zmiana

Zrzut ekranu i prośba o makietę ze zmianą (np. „dodaj kolumnę”) wystarczą do wykonania obu kroków od razu. Nie czekaj,
aż użytkownik osobno poprosi o makietę bazową, i nie rysuj nowego elementu na ekranie wymyślonym od nowa.

1. **Makieta bazowa.** Zapisz model z `screen.image`, `crop`, [kolorami aplikacji](#zgodność-wyglądu-z-aplikacją-screenstyle)
   w `screen.style` i pustą listą `nodes: []`. Kontrola kompletu z `screen.requirements` działa dopiero po dodaniu elementów.
   Wygeneruj ją do osobnego folderu (np. `output/diagrams-baza`), żeby nie trafiła do dokumentu.
2. **Porównaj bazę ze zrzutem.** Obejrzyj PNG: wycinek pokazuje cały obszar zmiany (przy tabeli: wszystkie kolumny
   i nagłówek), a etykiety są czytelne. Różnice popraw w modelu przed kolejnym krokiem.
3. **Dodaj zmianę do tego samego modelu** i wygeneruj rysunek do `output/diagrams`. Poza nowym elementem i miejscem,
   które mu ustępuje, ekran ma wyglądać jak w bazie.
4. **Porównaj wynik z bazą**: nowy element nie zasłania istniejących, a jego kolory i wysokość wierszy pasują do aplikacji.

Zapytaj tylko wtedy, gdy bez odpowiedzi nie da się narysować zmiany. Gdy nie wiadomo, gdzie ma być nowy element,
zaproponuj miejsce (`placement: proposed`). Zrzut wklejony w rozmowie, którego nie ma jako pliku, i zrzut w innym
formacie niż PNG: poproś raz o plik PNG. Gdy użytkownik go nie poda, narysuj bazę jako szkic z sekcjami: wszystkie
widoczne elementy wokół zmiany z etykietami jak na zrzucie, a potem dodaj zmianę.

### Zgodność wyglądu z aplikacją (`screen.style`)

Nowy element ma wyglądać jak reszta aplikacji. Makieta pokazuje zmianę, nie jest projektem UX ani opisem design systemu.

1. **Kolory z kodu, gdy jest dostępny.** Szukaj ich w zmiennych CSS (`--primary`), w motywie Tailwind, MUI lub
   Bootstrap, a w Androidzie w `colors.xml` i `themes.xml`. Gdy zespół ma opis wyglądu (np. `DESIGN.md`, tokeny,
   biblioteka w Figmie), użyj go. Plik dopisz do rejestru źródeł (`SRC-NNN`). Porównaj kolory z kodu ze zrzutem:
   gdy się różnią, na makiecie na zrzucie użyj koloru ze zrzutu i powiedz o różnicy użytkownikowi.
2. **Ze zrzutu** odczytaj wartości skryptem, a nie na oko. Wskaż istniejące pole, jego etykietę i przycisk
   (`x,y,szerokość,wysokość` w pikselach całego zrzutu), a wynik wklej do modelu:
   `python "<SKILL_DIR>/scripts/sample_screen.py" zrzut.png --field 45,149,323,32 --label "Kontrahent=45,128,120,18" --button 45,450,71,32`.
   Wielkość pisma jest szacowana: porównaj nowy element z sąsiednim na PNG i popraw o 1 px, gdy trzeba.
3. **Wypełnij pola, których używa makieta:** `page`, `card`, `card_head`, `border`, `ink`, `head_ink`, `muted`,
   `primary`, `on_primary`, `field`, `radius` (zaokrąglenie kart w pikselach), `font`,
   a dla pól i przycisków `font_size`, `label_size`, `label_weight`, `label_ink`, `control_radius`, `control_height`. Zostaw komentarz ze źródłem wartości.
4. **Jeden wygląd w dokumencie.** Kolejne makiety tej samej aplikacji mają `screen.style_from` ze ścieżką do modelu
   pierwszej z nich. Własny `screen.style` nadpisuje pojedyncze pola, np. dla innego tła
   albo rozmiary, gdy drugi zrzut ma inną skalę (2x).
5. **Wzoruj element na istniejącym.** Przycisk, pole i kolumna mają rozmiar i wariant jak podobny element na tym
   ekranie. Gdy aplikacja nie ma odpowiednika, powiedz o tym użytkownikowi i wskaż, że wygląd wymaga decyzji UX.

Generator wypisuje `UWAGA`, gdy brakuje używanego koloru, pole jest nieznane albo makiety mają różne kolory.
Uzupełnij model i wygeneruj rysunek ponownie. Rysunek powstaje mimo uwagi.

### Zrzut i grafiki: pytanie na starcie i inwentaryzacja

Makieta zależy od materiałów, o które łatwo zapomnieć. Dlatego pytasz o nie na początku, nie po napisaniu dokumentu.

1. **Pytanie Q-005 w Etapie 1** zadaj, gdy zmiana dodaje lub zmienia coś na ekranie. Zapytaj o zrzut obecnego
   ekranu (PNG), o grafiki, które mają się pojawić (ikony, flagi, logotypy, projekt z Figmy) i o miejsce zasobów
   graficznych w repozytorium. Zmiana bez ekranu: pytania nie zadawaj.
2. **Inwentaryzacja w Etapie 3.** Przy dostępie do kodu wyszukaj zasoby zmienianego ekranu: obrazy użyte
   w jego widoku i pliki w folderach zasobów (Android `res/drawable*`, `res/mipmap*`, `assets/`; web `public/`,
   `assets/`, `static/`, `src/assets/`; iOS `*.xcassets`). Każdy znaleziony zestaw dopisz do rejestru źródeł
   (`SRC-NNN`, ścieżki plików).
3. **Co potwierdza grafika z repozytorium.** Potwierdza, że zasób istnieje (np. flagi sześciu języków), więc
   może być podstawą wymagania lub założenia o jego użyciu. Nie potwierdza układu ekranu: makieta nadal
   wymaga zrzutu.
4. **Etap 4.** Pokaż użytkownikowi listę znalezionych grafik i zapytaj, czy użyć ich w rozwiązaniu. Brak
   zrzutu przy zmianie ekranu zapisz jako `OPEN-NNN` („Brak zrzutu ekranu …”) i podaj, czego brakuje do makiety.
5. **Grafiki na makiecie:** na zrzucie są już widoczne. W szkicu z kodu osadzasz pliki z repozytorium
   kontrolką `image`. W tekście dokumentu nazywaj je po biznesowemu („flagi języków”), a w wersji roboczej podaj też ścieżkę.

### Szkic z kodu (bez zrzutu)

Gdy zrzutu nie ma, a użytkownik prosi o makietę, odczytaj ekran z kodu widoku (layout XML, szablon HTML,
komponent). Szkic pokazuje układ i grafiki aplikacji, ale nie wygląd ekranu: rozmiary i odstępy są umowne,
a kolory pochodzą z kodu tylko tam, gdzie podano je w `screen.style`.

- Model ma `screen.basis: code` i `screen.code` z listą plików widoku. Podpis zawiera „Szkic na podstawie kodu
  ekranu”, a ten sam napis jest na rysunku. Zrzutu (`screen.image`) w szkicu nie ma.
- Elementy istniejące mają źródło w kodzie (`SRC-NNN`). Etykiety bierz z tekstów aplikacji (np. `strings.xml`),
  nie z identyfikatorów (`edittext_username`). Elementy niewidoczne (`visibility="gone"`) pomiń.
- Grafiki z repozytorium (logo, flagi, ikony) pokazuj kontrolką `type: image` z `file` (PNG, ścieżka względem
  modelu). Skopiuj pliki do folderu dokumentu, aby dokument nie zależał od repozytorium. `show_label: false`
  ukrywa podpis grafiki (np. logo). Bez pliku kontrolka jest ramką z nazwą.
- Sekcja, której nazwy nie ma na ekranie, ma pusty `label`: nie wymyślaj nazw sekcji. Sekcja tylko z przycisków
  i grafik (np. pasek flag) może mieć do 6 kolumn.
- **Aplikacja mobilna** (Android, iOS, widok mobilny): `screen.device: mobile` rysuje ekran w obudowie telefonu,
  w pionie. Kolory z kodu (tło, przycisk główny, pola) podaj w `screen.style` (`page`, `primary`, `field`).
  Pole z podpowiedzią w środku (Android `android:hint`) ma `hint: true`, a ikona przy polu: `icon` (PNG)
  i `icon_fill` (kolor tła ikony z kodu). Przycisk na całą szerokość: `stretch: true`, w kolorze głównym:
  `variant: primary`.
- Kilka elementów jednej sekcji z tą samą zmianą (np. pasek flag) dostaje wspólną plakietkę pod sekcją.
- Zasady elementów nowych i zmienionych (`status`, `requirement`, `placement`) są takie same jak na zrzucie.
- Gdy zrzut się pojawi, zastąp szkic makietą na zrzucie.

### Makieta na zrzucie (domyślna, gdy zrzut jest w PNG)

Klient ma rozpoznać swój ekran. Dlatego domyślnie podstawą makiety jest **wycinek prawdziwego zrzutu**
(`screen.image`, `screen.crop`), a nowe elementy są dorysowane w stylu aplikacji (`screen.style`: kolory
tła, kart, przycisku głównego, z kodu albo ze zrzutu). Szkic z sekcjami i polami (bez `screen.image`) zostaje
dla zrzutu w innym formacie albo na prośbę użytkownika.

- Położenie każdego dorysowanego elementu to `box: [x, y, szerokość, wysokość]` w pikselach wycinka.
- **Brak wolnego miejsca:** `screen.insert: [{y: 206, height: 60}]` rozsuwa zrzut w wierszu `y` (piksele wycinka)
  i przesuwa resztę ekranu w dół. Wybierz wiersz w odstępie między elementami. `box` podaj wtedy we współrzędnych
  po rozsunięciu. Nie łączy się z `table-column`. `UWAGA` o zasłanianiu oznacza, że element leży na treści zrzutu.
- **Etykieta nad polem:** `box` obejmuje etykietę i pole. Górę i wysokość weź z sąsiedniego pola razem z jego etykietą.
- **Etykieta obok pola** (aplikacje okienkowe): `label_width` podaje szerokość etykiety z lewej strony, a `box`
  obejmuje etykietę i pole.
- Zmiany mają numer na ramce i opis w legendzie pod ekranem (status, wymaganie, etykieta).
- Elementów istniejących nie przerysowujesz: są na zrzucie. Element istniejący spoza zrzutu (np. karta
  niżej na stronie) dorysuj tylko pod zrzutem, w obszarze `screen.extend`, ze źródłem (np. kod) i uwagą
  w `remarks`, że jest pokazany w skrócie.
- Typy dodatkowe: `card` (karta jak na ekranie; `chart: bar|hbar|doughnut|none` to szary schemat bez
  danych, `menu: true` dodaje ikonę menu) i `modal` (okno). Przycisk ma `variant: primary|secondary`.
- **Nowa kolumna w tabeli ze zrzutu:** `type: table-column`. Silnik rozsuwa tabelę w miejscu wstawienia i zwęża
  istniejące kolumny, więc niczego nie zasłania. `table: [x, szerokość]` to położenie całej tabeli, a `box` to
  `[x krawędzi wstawienia, góra tabeli, szerokość nowej kolumny, wysokość tabeli]`. `head` i `row` to wysokość
  nagłówka i wiersza. Wszystko w pikselach wycinka, odczytane ze zrzutu. Komórki nowej kolumny są puste.
  Wartości `table`, `head`, `row` i `like` odczytaj skryptem, bez pisania własnego:
  `python "<SKILL_DIR>/scripts/sample_screen.py" zrzut.png --table 45,137,1010,145 --crop 24,72,1052,330`.
  `--table` to obszar od nagłówka do ostatniego wiersza w pikselach całego zrzutu, z dokładnością do 6 px.
  `--crop` powtarza `screen.crop`, a wynik jest wtedy w pikselach wycinka. Skrypt wypisuje też wszystkie kolumny
  (do `like` i miejsca wstawienia) oraz wiersze (do `keep`). `UWAGA` oznacza granice szacowane z odstępów między tekstem.
  `like: [x, szerokość]` wskazuje istniejącą kolumnę, z której nowa przejmuje tło, linie i gradient nagłówka.
  Podaj wnętrze kolumny, bez pionowych linii po bokach: linia w zakresie zabarwia komórki.
  Pole `row` jest wtedy zbędne. `keep: [y, wysokość]` przepisuje z niej wiersz filtra. `grow` to wolne miejsce po prawej stronie
  tabeli: użyj go, zanim zabierzesz miejsce kolumnom. Resztę silnik wycina z pustych pasów tabeli, a tekst zwęża
  dopiero, gdy ich nie wystarcza. Nagłówek: `align: center`, `weight` od `400` do `700`, jak w sąsiednich kolumnach.
  Nie rysuj kolumny przez `text-field`, `label` ani `table`: zasłoniłyby istniejące kolumny.
- Nowe okno rysuj na przyciemnionym ekranie, z którego się otwiera (`screen.dim: true`). Elementy w nowym
  oknie lub nowej karcie nie dostają osobnych obwódek: oznaczenie kontenera wystarcza.
- Zrzut trafia do dokumentu tak, jak go dostarczono. Gdy widać na nim dane, których klient nie powinien
  zobaczyć w dokumencie, poproś o inny zrzut albo wybierz wycinek bez nich.

## Plan diagramów

Plan pokaż użytkownikowi w Etapie 4. Obejmuje tematy z diagramem i tematy bez diagramu:

| ID | Temat | Sekcja | Decyzja | Typ | Priorytet | Uzasadnienie | Źródła |
|---|---|---|---|---|---|---|---|
| D-01 | Komunikacja portalu z systemem ERP | 11. Integracje | Diagram | Sekwencja | Wysoki | 4 komunikaty i obsługa błędu | SRC-001, SRC-002 |
| - | Parametry eksportu | 8. Wymagania niefunkcjonalne | Bez diagramu | - | - | Zestawienie parametrów, tabela wystarcza | SRC-003 |

Identyfikator `D-NN` jest stały przez cały cykl życia dokumentu, także po zmianie kolejności rysunków.

## Limity czytelności

Jeden diagram to jedna myśl. Po przekroczeniu limitu podziel treść na przegląd i szczegóły.

| Rodzaj | Zalecany limit |
|---|---|
| Diagram warstwowy | 12 elementów, 16 połączeń |
| Sekwencja | 6 uczestników |
| Swimlane | 5 ról |
| Macierz | 8 kolumn, 14 wierszy |
| Makieta ekranu | 16 elementów, 3 elementy nowe lub zmienione |
| Wyróżnienie akcentem | 1-2 elementy |
