# Silnik diagramów: przebieg pracy

Skrypty znajdują się w folderze `scripts/` skilla. W poleceniach zastąp `<SKILL_DIR>` bezwzględną ścieżką katalogu zawierającego `SKILL.md`, a polecenia uruchamiaj z katalogu projektu. Wzór modelu: [`templates/diagram-model.yaml`](../templates/diagram-model.yaml).

Spis treści:
- [Przebieg](#przebieg)
- [Model](#model)
- [Osadzanie](#osadzanie)
- [Artefakty](#artefakty)
- [Zależności i tryby awaryjne](#zależności-i-tryby-awaryjne)
- [Poprawka makiety lub diagramu](#poprawka-makiety-lub-diagramu)
- [Aktualizacja](#aktualizacja)

## Przebieg

```bash
# 1. Wygeneruj SVG i HTML (powstają tylko po przejściu walidacji)
python "<SKILL_DIR>/scripts/generate_diagram.py" modele/D-*.yaml --out output/diagrams

# 2. Wyeksportuj PNG
python "<SKILL_DIR>/scripts/export_diagram.py" output/diagrams/D-*.svg

# 3. Sprawdź zgodność z dokumentem i wygląd po wyrenderowaniu
python "<SKILL_DIR>/scripts/validate_diagram.py" output/diagrams/D-*.yaml --document output/dokument.docx --svg-dir output/diagrams

# 4. Osadź diagramy w dokumencie
python "<SKILL_DIR>/scripts/insert_diagrams.py" output/dokument.docx --diagrams output/diagrams --output output/dokument.docx
```

W wersji dla klienta i w dokumencie końcowym dodaj `--mode final` w krokach 1, 3 i 4. Bez tego pod rysunkiem zostają
oznaczenia `SRC-NNN`. Dokument z kroków 3 i 4 powstaje wcześniej (`md-to-docx`). Po każdym ponownym `md-to-docx` powtórz krok 4,
bo nowy plik nie ma rysunków.

## Model

**Obraz zawiera wyłącznie potwierdzone informacje.** Każdy element na obrazie ma źródło `SRC-NNN`. Słowa typu
„do potwierdzenia”, „do ustalenia” lub „TBD” i oznaczenia źródeł są na grafice odrzucane.

| Sytuacja w źródłach | Zapis w modelu |
|---|---|
| Element potwierdzony | `source: SRC-001` |
| Założenie | Nie rysuj; dodaj do `remarks` z `source: ASSUMPTION-001`. Wyjątek: nowy element makiety z `placement: proposed` i nowa sekcja tylko z takich elementów (patrz [zasady makiety](./diagram-selection.md#makieta-ekranu-screen-mockup)) |
| Nieznana wartość lub element | Nie rysuj; dodaj do `remarks` z `source: OPEN-001` |
| Nieznany kierunek komunikacji | Nie rysuj połączenia; dodaj do `remarks` z `source: OPEN-001` |
| Mechanizm niewymieniony w źródłach (np. OAuth2) | Nie dodawaj go do modelu |

Kierunki (`direction`): `forward`, `both`; `none` tylko w `er` i macierzach.

Uwagi zapisuj jako `remarks: [{text: "...", source: OPEN-001}]`. Pod podpisem powstaje akapit „Uwagi do rysunku N: ...”.
Gdy bez niepewnego elementu diagram byłby mylący, nie twórz go i zapisz temat jako `OPEN-NNN`.

Pola zależne od typu:

| Typ | Pola |
|---|---|
| `swimlane` | `lanes`, a w węzłach `lane` |
| `architecture`, `deployment` i podobne | opcjonalnie `groups`, a w węzłach `group` |
| `er` | węzły `type: entity` z listą `attributes`, relacje `direction: none` |
| `sequence` | kolejność `connections` jest kolejnością komunikatów; `kind: reply` dla odpowiedzi |
| `timeline`, `user-journey` | kolejność `nodes`, pole `date` |
| macierze | węzły z `axis: row` lub `axis: column`; komórka to połączenie wiersz → kolumna |
| `screen-mockup` na zrzucie | `screen.image` (PNG, ścieżka względem modelu), opcjonalnie `screen.crop`, `screen.extend`, `screen.dim`, `screen.insert` (rozsunięcie zrzutu: `y`, `height`), `screen.style`, `screen.style_from` (wygląd z modelu innej makiety); w węzłach `box` (piksele wycinka); dodatkowe typy `card`, `modal`, `table-column` (nowa kolumna w tabeli: `table`, `head`, `row`, opcjonalnie `font_size`, `like`, `keep`, `grow`, `align`, `weight`); pole z etykietą obok: `label_width`. Puste `nodes: []` daje makietę bazową. Kopia modelu w katalogu wyjściowym dostaje przeliczone ścieżki zrzutu i `style_from` |
| `screen-mockup` z kodu | `screen.basis: code`, `screen.code` (pliki widoku), podpis z „Szkic na podstawie kodu ekranu”; typ `image` z `file` (PNG względem modelu), `height`, `show_label`; sekcja bez nazwy: pusty `label`; do 6 kolumn w sekcji z samych przycisków i grafik; `screen.device: mobile` (obudowa telefonu), `screen.style` (`page`, `primary`, `field`), w grafikach `align: center`, w polach `hint`, `icon`, `icon_fill`, w przyciskach `stretch`, `variant: primary`. Kopia modelu dostaje przeliczone ścieżki grafik |
| `screen-mockup` | `screen` (nazwa ekranu i źródło), `groups` jako sekcje ekranu (`columns` 1-3), w węzłach `group`, `status` (`existing`, `new`, `changed`, `removed`), dla wszystkich poza istniejącymi `requirement`, opcjonalnie `required: true` (gwiazdka) i `screen.requirements`, dla nowych `placement` i `placement_source`; bez `connections`. Wzór: [`templates/screen-mockup-model.yaml`](../templates/screen-mockup-model.yaml) |

Typy węzłów: `application`, `service`, `database`, `external`, `actor`, `queue`, `process`, `decision`,
`state`, `start`, `end`, `entity`, `step`, `item`, `participant`. W makiecie ekranu typy kontrolek:
`text-field`, `textarea`, `select`, `date`, `checkbox`, `radio`, `button`, `table` (kolumny w `attributes`), `label`.

## Osadzanie

Domyślnie diagram trafia za pierwszy blok treści w sekcji `placement.section` (lub `source.section`).
Zapowiedź zakończona dwukropkiem pozostaje razem z tabelą lub listą, a diagram trafia za nie.
Znacznik `[[DIAGRAM:D-01]]` w osobnym akapicie wskazuje dokładne miejsce i jest zachowywany przy ponownym
generowaniu. Aby przenieść taki diagram, wstaw nowy znacznik. Opcja
`placement.position: after-heading` umieszcza diagram zaraz po nagłówku.

Skrypt dodaje zdanie wprowadzające w stylu tekstu dokumentu, grafikę, tekst alternatywny i podpis „Rysunek N.”.
Numeracja wynika z kolejności w dokumencie i uwzględnia rysunki już obecne w szablonie klienta. Uruchomienie skryptu ponownie podmienia diagramy, zamiast je powielać, więc po zmianie jednego
modelu wystarczy powtórzyć kroki 1-4 dla tego diagramu.

- **DOCX i DOTX:** szablon `.dotx` pozostaje bez zmian, a wynik zapisywany jest jako `.docx`. Osadzany jest PNG (3×), dopasowany do marginesów sekcji. Style, nagłówki i stopki szablonu pozostają bez zmian.
- **Markdown:** dokument odwołuje się względną ścieżką do pliku SVG.

## Artefakty

```text
output/
├── dokument.docx
└── diagrams/
    ├── D-01-architecture.yaml
    ├── D-01-architecture.svg
    ├── D-01-architecture.png
    └── D-01-architecture.html
```

## Zależności i tryby awaryjne

| Brak | Zachowanie |
|---|---|
| PyYAML | Silnik nie działa; zainstaluj `pyyaml` |
| Playwright z przeglądarką i CairoSVG | Powstają SVG i HTML, bez PNG; dokument oddaj w Markdown albo poinformuj, że DOCX nie zawiera diagramów |
| Playwright z przeglądarką | Kontrola po wyrenderowaniu jest zgłaszana jako POMINIĘTA |
| Pillow | Bez odczytu wyglądu ze zrzutu (`sample_screen.py`) i bez kontroli zasłaniania; generator zgłasza POMINIĘTA |
| `python-docx` | Oddaj dokument w Markdown, zgodnie z [docx-engine.md](./docx-engine.md) |
| Możliwość uruchamiania skryptów | Dołącz modele YAML i poinformuj, że grafiki nie zostały wygenerowane |

Odrzucony diagram popraw w modelu (najczęściej podziel go na przegląd i szczegóły). Po dwóch nieudanych
poprawkach zgłoś problem użytkownikowi i nie osadzaj grafiki.

## Poprawka makiety lub diagramu

**To jest krótka ścieżka.** Gdy prośba dotyczy tylko rysunku i jego nazw w tekście, wystarczą kroki poniżej.
Pomiń pytania z Etapów 0-4, plan i raport zmian, plik `plan.json` i rejestr pochodzenia. Dokument zapisz tam, gdzie
wskazał użytkownik. Gdy ma to być ten sam plik, zostaw obok kopię poprzedniej wersji `<nazwa>-przed.<rozszerzenie>`.
Kopia Markdown wskazuje na ten sam rysunek, więc pokaże nowy: powiedz o tym. `check_pt_quality.py` nie jest tu potrzebny.
Braki, które zauważysz, tylko wymień. Pełną [aktualizację](./document-update.md) wykonaj, gdy zmienia się też wymaganie,
zakres lub sposób działania. Nowa nazwa elementu wpisana do FR i testów nie jest taką zmianą.

Dokument bez oznaczeń `SRC-NNN` traktuj jak wersję dla klienta (`--mode final`). W odpowiedzi podaj: zmienione pola
modelu, zmienione miejsca dokumentu, ścieżki plików, pominięte kontrole i zauważone braki.

PNG, SVG i HTML są wynikiem generowania. Źródłem rysunku jest model YAML. Gdy użytkownik prosi o poprawkę
makiety („popraw mockup”, „przesuń przycisk”, „zmień etykietę”), także gdy wkleja sam obraz:

1. **Znajdź model.** Ustal `D-NN` z nazwy pliku rysunku, a w DOCX z podpisu i tytułu rysunku. Otwórz model źródłowy
   (np. `modele/D-NN*.yaml`). Gdy go nie ma, użyj kopii `output/diagrams/D-NN-<typ>.yaml`. Gdy są oba,
   zmieniaj tylko źródłowy: generowanie nadpisuje kopię.
2. **Porównaj prośbę z modelem** i wskaż pole do zmiany: `label`, `type`, kolejność `nodes`, `group`, `columns`,
   `box`, `screen.crop`, `screen.style`. Przy szkicu z kodu (`screen.basis: code`) sprawdź też pliki widoku
   z `screen.code`: etykieta, kolejność i kolory mają się z nimi zgadzać. Nowa treść wymaga źródła, jak przy
   pierwszym rysunku.
   Przy zmianie nazwy popraw ją też w `title`, `purpose`, `caption`, `explanation` i `alt`: to część tej samej prośby.
   Nazwę od użytkownika wpisz dosłownie. Gdy wygląda na pomyłkę (np. „kw” zamiast „kW”), powiedz o tym w odpowiedzi
   i zaproponuj poprawny zapis.
3. **Zmień tylko to, o co prosi użytkownik**, najpierw w modelu i tekście dokumentu, a potem powtórz kroki 1-4 z [przebiegu](#przebieg) dla tego `D-NN`:
   SVG, PNG, kontrola, osadzenie. Samo SVG bez nowego PNG zostawia w DOCX stary obraz.
   Generuj do tego samego folderu co poprzednio: generator porówna model z poprzednią kopią i wypisze linie `ZMIANA`.
   Zmianę, o którą nikt nie prosił, cofnij w modelu. `UWAGA` o poprzedniej nazwie wskazuje opis do poprawienia.
   Gdy dokumentu nie ma, pomiń osadzanie i `--document` i powiedz, że zgodności z dokumentem nie sprawdzono.
   Gdy dokument jest, popraw nazwę wszędzie, gdzie oznacza ten element: w wymaganiach, kryteriach i testach.
   Ogólne użycie pojęcia i tytuł dokumentu zostaw, chyba że użytkownik prosi inaczej.
4. **Obejrzyj nowy PNG**, sprawdź, czy widać poprawkę, i podaj w odpowiedzi zmienione pola modelu. Kontrola i osadzanie
   odrzucą SVG lub PNG starszy niż model.

Nie edytuj PNG, SVG ani HTML, nie dorysowuj niczego na obrazie i nie używaj generatora obrazów. Zrzut ekranu
(`screen.image`) też zostaje bez zmian: poprawiasz elementy dorysowane w modelu. Gdy błąd jest na samym zrzucie,
poproś o nowy zrzut.

**Brak modelu** (jest sam obraz): powiedz o tym i odtwórz model ze źródeł rysunku (zrzut, kod widoku, dokument)
według [wzoru makiety](../templates/screen-mockup-model.yaml). Etykiet odczytanych tylko ze starego rysunku nie
traktuj jako potwierdzonych. Gdy źródeł nie ma, poproś o nie.

## Aktualizacja

Przy nowej wersji dokumentu porównaj źródła z modelami o tym samym `D-NN`, zaktualizuj model i wygeneruj
diagram ponownie. W makiecie dopisz nowe wymagania ekranu do `screen.requirements`, a wycofane usuń razem z elementem. Następnie sprawdź, czy tekst sekcji i diagram opisują ten sam stan.
