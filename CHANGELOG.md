# Changelog — FlowKit

Wszystkie znaczące zmiany w repozytorium. Format zgodny z [Keep a Changelog](https://keepachangelog.com/pl/).

---

## [Unreleased]

### Dodano

- **Makiety bliższe aplikacji (`flowkit-client-pt-prd-writer` 3.25)**: `sample_screen.py` odczytuje wygląd ze zrzutu
  (wymaga Pillow, dopisanego do `runtime/requirements/docs.txt`), `screen.insert` robi miejsce na nowy element,
  a oznaczenia zmian są w legendzie pod ekranem. Nowe: `textarea`, `radio`, `required`, `status: removed`.
- **Makiety zgodne z dokumentem i aktualne**: `screen.requirements` pilnuje kompletu wymagań, generator wypisuje różnice
  między wersjami modelu, a nieaktualny SVG lub PNG nie trafi do dokumentu.
- **Wymiary tabeli ze zrzutu (`flowkit-client-pt-prd-writer` 3.27)**: `sample_screen.py --table` podaje granice kolumn
  i wierszy gotowe do wklejenia w model makiety z nową kolumną.
- **Ewaluacja całej ścieżki PT/PRD**: cztery scenariusze (`tests/evals/documents.yaml`) oceniają gotowe pliki, a nie
  treść odpowiedzi. `scripts/grade_documents.py` działa bez API, a `run_evals.py documents` uruchamia skill sam.

### Zmieniono

- **Krótsze instrukcje PT/PRD (`flowkit-client-pt-prd-writer` 3.26)**: `SKILL.md` zaczyna się od wyboru ścieżki, a szczegóły
  są w `references/`. Usunięto powtórzenia i pięć sprzecznych zasad. Szablon skrócony jest gotową wersją dla klienta.

### Naprawiono

- **Fałszywy błąd długości zdania (`plain-check`)**: w pliku Word każdy akapit, punkt listy i akapit w komórce tabeli
  to osobne zdanie, także bez kropki na końcu. Wynik `read-document` się nie zmienił.
- Makieta bazowa (`nodes: []`) z listą `screen.requirements` nie jest już odrzucana.
- **Tabele w Wordzie (`md-to-docx`)**: szerokość kolumn wynika z treści, wiersz nie dzieli się między stronami,
  a nagłówek powtarza się na następnej stronie. Wcześniej „ID” zajmowało tyle miejsca co opis.
  Tabela z wieloma długimi słowami dostaje mniejszą czcionkę, zamiast łamać je w środku („Wpły-w”).
- Poprawka makiety ma krótką ścieżkę bez pełnej aktualizacji dokumentu, a procedura komentarzy mówi, co odpisać,
  gdy o zakresie lub cenie musi zdecydować użytkownik.
- Makieta na zrzucie ucinała za długie etykiety bez informacji i rysowała pole wyboru jako zwykłe pole tekstowe.
- **Odczyt plików wrażliwych**: hook blokuje agentom FlowKit `Read` i `Grep` na `.env*` (poza `.env.example`), kluczach
  i plikach z sekretami. Wcześniej blokował tylko ich zmianę.
- **Audyt bezpieczeństwa (`flowkit-devops-security-audit` 1.3)**: sprawdza pakiety NuGet z wersją podaną w manifeście
  i wskazuje właściwą rolę. Executor podaje role, które uruchomią skrypt skilla, zamiast błędu o ścieżce.
- **Redaktor wiadomości (`flowkit-client-message-editor` 1.4)**: kontrola końcowa dopuszcza `[DO UZUPEŁNIENIA: …]`
  z opcją `--allow-placeholders`.

## [1.11.4] — 2026-12-22

### Naprawiono

- **Brakujące skille w GitHub Copilot**: `flowkit-client-pt-prd-writer` (3.24) i `flowkit-devops-security-audit` (1.2) miały
  opisy dłuższe niż 1024 znaki, więc Copilot je odrzucał i nie było ich na liście. Opisy są krótsze, a `validate_skills.py`
  zgłasza przekroczenie limitu jako błąd.
- **`doctor` nie zgłasza aktualnego orkiestratora jako starszego**: znacznik wersji był szukany tylko w pierwszych 2000 znaków
  pliku, a w agencie VS Code leży dalej.

## [1.11.3] — 2026-12-21

### Naprawiono

- **Stopka i strona tytułowa szablonu nie są nadpisywane (`md-to-docx`)**: `--title-page` z `--reference-doc` usuwał stronę
  tytułową szablonu i zastępował jego stopkę. Teraz obie zostają, a stopka FlowKit powstaje tylko w dokumencie bez własnego
  nagłówka i stopki. W szablonie z kilkoma sekcjami dokument przejmował stopkę i orientację ostatniej sekcji, np. poziomego
  załącznika. Teraz przejmuje je z pierwszego rozdziału. Stronę tytułową bez podziału strony rozpoznaje też po tabeli lub grafice.

## [1.11.2] — 2026-12-21

- Ujednolicono opis trybów PT/PRD, instrukcje aktualizacji, recenzji i zasady PR do `develop`.
- PT/PRD 3.22 dodaje REVIEW CLIENT, sprawdzanie znaczenia testów i odczyt starszych mapowań źródeł.
- PT/PRD 3.21 rozróżnia propozycje, konflikty i zatwierdzone decyzje również w AUTO.
- Każda kwestia w PT/PRD znów ma założenie. Bez bezpiecznego wariantu brzmi ono „Zamawiający wskaże… przed startem prac”.
- REVIEW CLIENT uznaje opis z kolumny „Jak sprawdzimy przy odbiorze” za dowód dla założenia Z-NN.
- W PT/PRD tryb AUTO zatrzymuje dokument końcowy przy istotnej luce lub konflikcie. Usunięto sprzeczne instrukcje.
- `plain-check` nie zgłasza list krótkich kodów („PL, EN, DE”) ani słowa „wykonawca” przed „zmian”.
- Tryb tylko do odczytu nie blokuje `osv_check.py`, bo skrypt niczego nie zapisuje.

## [1.11.1] — 2026-12-20

### Dodano

- **Obsługa recenzji DOCX (`read-comments`, `answer-comments`)**: odczyt komentarzy i śledzonych zmian z miejscem
  w dokumencie oraz zapis poprawek jako śledzonych zmian i odpowiedzi w wątkach. Wynik nie powstaje, gdy któryś otwarty
  komentarz nie ma odpowiedzi. Procedura `review-comments.md` dla skilli PT/PRD i dokumentacji rozwiązania.
  `read-document` informuje teraz o komentarzach i zmianach, które wcześniej pomijał.
- **Kontrola źródeł dokumentu (`flowkit-client-pt-prd-writer` 3.20)**: `check_pt_quality.py` wymaga źródła dla wymagań,
  user stories, integracji, danych i ryzyk. Wersję dla klienta porównuje z rejestrem pochodzenia (`--register`).
  Każda pokazywana wartość ma podane, skąd system ją weźmie.
- **Makiety zgodne z wyglądem aplikacji (`flowkit-client-pt-prd-writer` 3.19)**: kolory z kodu przed zrzutem, wspólny
  wygląd makiet w dokumencie (`screen.style_from`) i ostrzeżenie generatora, gdy brakuje kolorów aplikacji.

### Naprawiono

- **`plain-check` nie zgłasza znaczników luk**: `DO POTWIERDZENIA` i `DO UZUPEŁNIENIA`, których wymagają skille, nie są
  już ostrzeżeniem o wielkich literach (NS-4) ani o skrócie bez rozwinięcia (PL-S4).
- **Nieznana rola executora**: po `--role technical-writer` komunikat podaje listę ról i wskazuje `analyst`. Wcześniej
  odsyłał do `help` tej samej nieistniejącej roli. `docx-engine.md` wymienia role i mówi, której użyć bez agenta FlowKit.
- **Poprawka makiety zmienia model, nie obraz (`flowkit-client-pt-prd-writer` 3.18)**: skill poprawia model YAML
  i generuje makietę od nowa, zamiast przerabiać PNG lub SVG.
- **Strona tytułowa szablonu nie znika (`md-to-docx`, `flowkit-client-solution-docs-writer` 1.5)**: `--reference-doc`
  zachowuje wszystko przed pierwszym rozdziałem szablonu. Wcześniej usuwał całą treść bez ostrzeżenia. Same style:
  `--styles-only`. `--set` wypełnia też pola w kontrolkach i polach tekstowych gotowych stron tytułowych Worda.
  Dokumentacja rozwiązania bez szablonu dostaje stronę tytułową z `--title-page`.
- **Makieta ze zrzutu: najpierw baza, potem zmiana (`flowkit-client-pt-prd-writer` 3.18)**: skill sam przygotowuje
  makietę bazową zgodną ze zrzutem i na niej dodaje nowy element. Nowy typ `table-column` wstawia kolumnę w tabelę.

## [1.11.0] — 2026-12-17

### Dodano

- **PT/PRD: zrzut i grafiki do makiety na starcie (`flowkit-client-pt-prd-writer` 3.13)**: przy zmianie ekranu
  skill pyta w Etapie 1 o zrzut i grafiki do makiety, a w analizie kodu wypisuje zasoby graficzne zmienianego ekranu
  i pokazuje je użytkownikowi przed pisaniem dokumentu. Od 3.14 metryczka i streszczenie zarządcze w wersji dla klienta
  są bez odwołań do kwestii i założeń (`check_client_version.py` to sprawdza). Od 3.15 makieta bez zrzutu
  jako szkic z kodu widoku (`screen.basis: code`), z grafikami aplikacji osadzanymi kontrolką `image`. Od 3.16 szkic
  aplikacji mobilnej w obudowie telefonu (`screen.device: mobile`), z kolorami i ikonami z kodu. Od 3.17
  dokument bez szablonu Word dostaje stronę tytułową i spis treści (`md-to-docx --title-page`).

- **PT/PRD dla klienta (`flowkit-client-pt-prd-writer` 3.12)**: założenie realizacji dla każdej kwestii K-NN
  (propozycja autora, gdy brak propozycji w materiałach) z kolumną sprawdzenia przy odbiorze, więc akceptacja dokumentu
  w całości pozwala zrealizować całość. Wersja dla klienta bez elementów kodu (ścieżki plików, nazwy z kodu, klucze
  uprawnień, adresy stron) poza sekcjami API i integracji. Przykład komunikatu JSON/XML wymaga tabeli opisu pól.
  Makiety ekranu na wycinku prawdziwego zrzutu (szczegóły w CHANGELOG skilla).

- **`read-document` i `plain-check` rozpoznają bloki kodu w DOCX**: akapity w stylu kodu albo pisane czcionką
  o stałej szerokości (Consolas, Courier New…) trafiają do bloku ```` ``` ````, więc kontrola prostego języka nie liczy
  przykładu JSON jako zdania.

- **Audyt bezpieczeństwa sprawdza konfigurację agentów AI (`flowkit-devops-security-audit` 1.1)**: nowy skrypt
  `agent_config_check.py` czyta `.claude/settings*.json`, `.mcp.json`, `CLAUDE.md`, `AGENTS.md` oraz agentów
  i polecenia z `.claude/` w audytowanym repozytorium. Zgłasza tryb `bypassPermissions`, zgody na dowolne
  polecenia, automatyczne włączanie serwerów MCP, hooki wysyłające dane przez sieć, serwery `npx`/`uvx` bez
  przypiętej wersji, sekrety wpisane wprost (plik i linia, bez wartości), ukryte znaki Unicode i instrukcje
  pomijania zgód. Tylko odczyt, bez sieci; executor pozwala na niego także verifierowi.

- **Doctor sprawdza `agent-context/` projektu**: czy git pomija ten katalog oraz czy w plikach zadań, pamięci
  projektu i skryptach pomocniczych nie zostały sekrety (klucze prywatne, tokeny, hasła w przypisaniach, adresy
  z hasłem). Wynik podaje plik, linię i typ wzorca, nigdy wartość. Wartości zastępcze (`[UKRYTO]`, pseudonimy
  `PII_*`, `<...>`, `${VAR}`) nie są zgłaszane. Wzorce są wspólne z maskowaniem wyników w `flowkit_exec.py`.

- **Pamięć projektu uczy się na błędach `DEV:`**: na końcu cyklu orkiestrator proponuje także wzorzec `PAT`
  z polem `from:`, gdy linia bramki nie przeszła w dwóch lub więcej rundach z tego samego powodu albo użytkownik
  odrzucił kryterium w P9 i podał powód. Reguła mówi, co robić następnym razem, a przykład wskazuje miejsce
  poprawki. Zapis jak dotąd tylko za zgodą użytkownika. Nowy scenariusz oceny
  `dev-memory-candidates-from-rejections` (`tests/evals/cases.yaml`).

- **Kotwica kontekstu po kompaktacji rozmowy (Claude Code)**: nowy hook wtyczki `runtime/context_anchor.py`.
  Przy zapisie pliku `agent-context/AGENT_CONTEXT_*.md` zapamiętuje, którego pliku używa sesja
  (`agent-context/.sessions/`, wpisy starsze niż 14 dni są usuwane). Po kompaktacji rozmowy (`SessionStart`,
  matcher `compact`) dodaje krótką notkę: ścieżka pliku, tryb, `Status:` karty `CHANGE`, otwarte `OPEN-NNN`
  i linia `Memory:`. Orkiestrator wraca do tego samego pliku i etapu zamiast zaczynać od nowa. Sesje bez FlowKit
  i zadania ze `status: done` nie dostają nic; hook nigdy nie blokuje pracy. Kompresja `AGENT_CONTEXT` nie
  skraca już także otwartych `OPEN-NNN`, zatwierdzonych `DEC-NNN`/`ADR-N` ani linii `Memory:`.

- **Przegląd PT/PRD bez pętli poprawek (`flowkit-client-pt-prd-writer` 3.11)**: przed poprawkami skill spisuje raz
  model procesu (tabela ścieżek, stan obecny i docelowy). Kończy przegląd jedną listą ustaleń i sprawdza tylko
  poprawione miejsca. Po 2 rundach zatrzymuje się i pyta użytkownika. Diagram procesu pokazuje jeden stan
  („Stan obecny:” albo „Stan docelowy:”), a propozycja rozwiązania nie trafia na diagram stanu obecnego.
  Orkiestrator: `DOC-AUDIT:` po poprawce sprawdza tylko wcześniejsze błędy i zmienione sekcje, bez trzeciej rundy.

- **Założenia realizacji w PT/PRD (`flowkit-client-pt-prd-writer` 3.10)**: gdy dokument ma elementy do potwierdzenia,
  powstaje rozdział „Założenia realizacji” z klauzulą akceptacji. Akceptacja dokumentu w całości zatwierdza założenia,
  więc realizacja może ruszyć bez osobnego potwierdzania każdego punktu. Kwestie bez propozycji zostają w „Kwestiach
  do wyjaśnienia” i nie są objęte akceptacją. `check_client_version.py` sprawdza klauzulę i formę założeń.

- **Styl naturalny bez znamion tekstu AI (`plain-check`, standard `plain-language.md`)**: nowe reguły NS-5 do NS-13
  dla tekstów po polsku i po angielsku, oparte na hasłach Wikipedii o wykrywaniu treści AI i „Signs of AI writing”.
  Błędy: pozostałości rozmowy z czatem („Oczywiście!”, „Mam nadzieję, że to pomoże”, „I hope this helps”)
  i niewidoczne znaki. Ostrzeżenia: „nie tylko…, ale także…”, doklejone imiesłowy z oceną („…, podkreślając”),
  podsumowania na końcu sekcji, skupisko słów typowych dla AI (od 3 różnych w tekście) i jednakowa długość zdań
  w prozie. NS-3 zna więcej formułek („odgrywa kluczową rolę”, „w dzisiejszym dynamicznym świecie”, „plays
  a crucial role”). Reguły działają we wszystkich skillach, które uruchamiają `plain-check`. Standard mówi też
  wprost, że reguły nie gwarantują wyniku detektora i że nie stosujemy sztuczek (literówki, znaki podobne do liter).

- **Kontrola jakości dokumentu PT/PRD (`flowkit-client-pt-prd-writer` 3.8)**: skrypt
  `scripts/check_pt_quality.py` sprawdza gotowy dokument `.md` lub `.docx` w wersji roboczej i dla klienta.
  Błędy: ID w złym formacie lub zdefiniowane dwa razy, odwołania do ID bez definicji, puste komórki w wierszach
  z ID, FR bez kryterium akceptacji (w wersji roboczej także bez źródła), user story bez scenariusza
  Given-When-Then, placeholdery i komentarze szablonu, angielskie nazwy statusów. Uwagi: FR bez scenariusza
  lub testu (`UNCOVERED`), test bez wymagania (`ORPHAN`), luki w numeracji, powtórzone scenariusze, za długie
  streszczenie, wypełniacze, sformułowania bagatelizujące i objętość ponad limit. Skill uruchamia go przed
  oddaniem dokumentu, a executor pozwala na to orkiestratorowi, analitykowi i verifierowi (tylko odczyt).
  W dokumentach w szablonie klienta rozpoznaje kolumnę ID po nagłówku (także po kolumnie „Lp.”), a numeracji
  klienta (np. `FR-01`) nie traktuje jak błędu: przy aktualizacji istniejącego dokumentu numeracja i układ tabel
  zostają bez zmian.

- **Makiety ekranu w dokumentach PT/PRD (`flowkit-client-pt-prd-writer` 3.9)**: nowy typ rysunku `screen-mockup`.
  Ze zrzutu obecnego ekranu skill rysuje szkic fragmentu ekranu z wyróżnionym nowym lub zmienionym elementem
  i plakietką z ID wymagania („Nowe · FR-003”). Miejsce nowego elementu ma pochodzenie: zaznaczone przez
  użytkownika, wynikające z opisu albo zaproponowane (założenie i dopisek „Propozycja układu do akceptacji”).
  Bez zrzutu makiety nie ma. Walidacja w `validate_diagram.py`, uwaga o brakującej makiecie
  w `check_pt_quality.py`, przykład w `docs/USAGE.md`.

### Naprawiono

- **Porządki przed wydaniem 1.11** (uwagi z przeglądu developa):
  - USAGE: szkic makiety z kodu i makieta mobilna (wcześniej USAGE mówił, że bez zrzutu makiety nie ma),
    `md-to-docx --title-page`, reguły NS-5…NS-13 (sam WARN nie blokuje oddania), wyłączenie z akceptacji kwestii
    bez założenia, `osv_check.py --dry-run`, gotowa linia `agent-context/` do `.gitignore`.
  - `check_client_version.py --no-assumptions` sprawdza zdanie wyłączające kwestie bez założenia z akceptacji.
  - Podpowiedź executora nie proponuje `md-to-docx` dla skryptu użytkownika ze słowem „docx” w nazwie, tylko dla
    konwersji (narzędzie DOCX albo wejście `.md` i wynik `.docx`).
  - `validate_manifest.py` sprawdza wersję w README. Kontrakt orkiestratora (`agents/core/orchestrator.md`) wymienia
    wszystkie procedury runtime, a test pilnuje, że każda procedura ma regułę i każde odwołanie ma plik.
  - Testy regresji: tabela uprawnień ról z testem odmowy każdego polecenia dla ról spoza tabeli (603 przypadki),
    polskie słowa kluczowe scenariuszy w szablonach i przykładach PT i warsztatu, kontrola PT nie zmienia
    numeracji klienta, kotwica kontekstu milczy bez `agent-context/` i dla zadania `status: done`.
  - Nowe scenariusze eval: szkic makiety z kodu, kwestia wyłączona z akceptacji, stop po 2 rundach przeglądu,
    konfiguracja agentów AI w audycie, mail ze znamionami tekstu AI (z wzorcową odpowiedzią ocenianą bez API).

- **Angielskie słowa kluczowe w scenariuszach** (`flowkit-client-pt-prd-writer` 3.9,
  `flowkit-requirements-workshop` 1.4): instrukcje i wzór warsztatu podawały „Given … When … Then …”, więc takie
  zdania trafiały do dokumentu dla klienta, a przegląd ich nie poprawiał. Skille piszą teraz „Mając …, gdy …,
  wtedy …”, a `check_pt_quality.py` zgłasza angielskie słowa kluczowe jako błąd.
- **Skrypty pomocnicze z pełną ścieżką**: executor odrzucał `python C:\projekt\agent-context\scripts\x.py`, bo
  rozpoznawał tylko ścieżkę względną, a przy nazwie z „docx” podpowiadał mylnie `md-to-docx`. Teraz pełna ścieżka
  jest przyjmowana, gdy wskazuje `agent-context/scripts/` w katalogu roboczym (uruchamiana jako względna).
  Skrypt spoza katalogu roboczego jest nadal odrzucany, z podpowiedzią, jak go uruchomić.

---

## [1.10.0] — 2026-12-16

### Dodano

- **Skill `flowkit-devops-security-audit` 1.0 (szybki audyt bezpieczeństwa repozytorium)**: zestawienie wersji
  skryptem tylko do odczytu `scripts/inventory_versions.py` (npm, yarn, pnpm, pip, Poetry, uv, NuGet, Maven, Gradle,
  Go, Bundler, Composer, obrazy bazowe, GitHub Actions, Terraform, Helm), zainstalowane narzędzia i wsparcie (EOL)
  z tabeli ze stanem na dzień, podatności z lokalnych narzędzi (`npm audit`, `pip-audit`, `dotnet list package
  --vulnerable`, `osv-scanner`, `trivy fs`) i naprawy `P1`/`P2`/`P3` z wersją docelową i ryzykiem łamiących zmian.
  Biblioteki bezpośrednie i przechodnie (pliki lock, `.venv`, `node_modules`) sprawdza `scripts/osv_check.py`
  w bazie OSV.dev bez instalowania narzędzi; `scripts/render_report.py` zapisuje czytelną wersję HTML raportu.
  Bez CVE z pamięci i bez instalowania: brak narzędzia to `NOT_RUN`. Routing orkiestratora, prompt VS Code,
  rozdział w `docs/USAGE.md` i przypadki aktywacji.
- **Polecenia audytu w executorze**: role `orchestrator`, `analyzer` i `verifier` dostały polecenia wersji narzędzi
  (`node --version`, `dotnet --list-sdks`, `java -version`…, tylko w dokładnej postaci) i audytu zależności tylko do
  odczytu (`npm audit`, `npm outdated`, `pnpm audit`, `yarn audit`, `pip-audit`, `pip list`, `dotnet list package`,
  `osv-scanner`, `trivy fs`, `trivy config`, `govulncheck`, `composer audit`, `cargo audit`, `bundle-audit check`),
  a `diagnostics` polecenia wersji. Executor odrzuca naprawy (`fix`), zapis raportu do pliku (`-o`, `--output`),
  `pip-audit` dla pliku wymagań bez `--disable-pip` i `dotnet list package` bez opcji audytu. Dotyczy to też
  `osv-scanner` w roli `validator`.
- **Biblioteki środowiska w `doctor`**: nowa sekcja „Środowisko projektu” porównuje `requirements*.txt` (z plikami
  `-r`) albo `pyproject.toml` z pakietami w środowisku projektu, a `package.json` z `node_modules`. Pokazuje brakujące
  pakiety i wersje niezgodne z wymaganiami, z podpowiedzią `env-setup --project`. Biblioteki FlowKit są sprawdzane
  według `runtime/requirements/docs.txt`. Doctor czyta tylko metadane pakietów, bez pip, npm i sieci.
- **Uruchamianie skryptów pomocniczych**: executor pozwala orkiestratorowi, analitykowi i implementerowi uruchomić
  `python agent-context/scripts/<plik>.py` i `node agent-context/scripts/<plik>.js`. Odrzuca podkatalogi, inne
  rozszerzenia, pozostałe role, tryb `FLOWKIT_READONLY` i skrypty, które w treści wskazują strefę danych wrażliwych
  albo sejf pseudonimów. `help` pokazuje te polecenia.
- **Czas lokalny w `help` executora**: agenci biorą z niego datę i godzinę do nazw plików `AGENT_CONTEXT`, skryptów
  i wpisów `RESUME`, zamiast zgadywać.
- **Pamięć projektu (`agent-context/PROJECT_MEMORY.md`)**: procedura
  [`runtime/procedures/project-memory.md`](runtime/procedures/project-memory.md). Decyzje (`PDEC-NNN`), otwarte kwestie
  (`POPEN-NNN`) i sprawdzone wzorce (`PAT-NNN`) z tagami i linkiem do pliku zadania. Orkiestrator na starcie zadania
  czyta tylko pasujące wpisy (linia `Memory:`), sprawdza je z obecnym kodem (`STALE:`, `CONFLICT:`), a na końcu
  proponuje kandydatów z `DEV:`, `GRILL:` i ADR. Zapis, zmiana i archiwizacja tylko za zgodą użytkownika, także w
  `AUTO:`. Wpisów się nie usuwa. Bez sekretów, danych osobowych i bazy wektorowej; stałe zasady zostają w
  `flowkit-project.md`.
- **Wznawianie przerwanych zadań (`RESUME:` / `WZNÓW:`)**: procedura
  [`runtime/procedures/resume.md`](runtime/procedures/resume.md). Orkiestrator znajduje plik `AGENT_CONTEXT` po numerze
  zgłoszenia, tytule albo nazwie pliku (bez argumentu najnowsze niezakończone), pokazuje stan i przed dalszą pracą
  sprawdza aktualność: gałąź, commity i zmiany w plikach zadania. W cyklu `DEV:` nieaktualny stan wyjściowy testów,
  bramka i odbiór kryteriów wracają do powtórki. Praca toczy się w tym samym pliku, liczniki rund i numeracja
  `OPEN-NNN` biegną dalej. Frontmatter `AGENT_CONTEXT` ma nowe pola `ticket:` i `mode:`. Nowy przypadek ewaluacji
  `dev-resume-stale-gate` ze wzorcową odpowiedzią.
- **Skrypty pomocnicze w `agent-context/scripts/`**: każdy skrypt napisany przez agenta na potrzeby pracy (analiza,
  dane, odtworzenie błędu, diagnostyka) jest zapisywany w jednym miejscu jako `{YYYYMMDD}_{HHMMSS}_{slug}.{ext}`
  z nagłówkiem (cel, zadanie, data, polecenie uruchomienia, wejścia i wyjścia). Skryptów się nie nadpisuje ani nie usuwa,
  ścieżka trafia do wpisu `Scripts:` w `AGENT_CONTEXT` i przetrwa kompresję. Reguła obowiązuje orkiestratora,
  implementera, analityka i DevOps.
- **Opcjonalne przygotowanie środowiska (`env-setup`)**: polecenie orkiestratora tworzy `.venv` w katalogu roboczym
  i instaluje zależności projektu (`--project`) albo biblioteki FlowKit (`--flowkit docs|pii|all`, pliki w
  `runtime/requirements/`). Bez `--confirm` pokazuje tylko plan z identyfikatorem; instalacja rusza po zgodzie
  użytkownika przez `--confirm <id>`. `doctor` wskazuje `env-setup` przy brakach.
- **Cykl zmiany deweloperskiej (`DEV:` / `ZMIANA:`)**: procedura
  [`runtime/procedures/dev-change.md`](runtime/procedures/dev-change.md) dla programisty realizującego zgłoszenie lub
  dokumentację. Etapy P1-P10: temat, rozwiązanie, standardy (znalezione albo zaproponowane i zatwierdzone), plan,
  zmiana, obowiązkowe testy każdego `AC-N`, bramka jakości, pętla jakości, odbiór przez użytkownika i commit. Karta `CHANGE` trzyma cel,
  kryteria, standardy, stan wyjściowy testów, plan testów, wynik bramki i rundy.
- Tryb Verifiera `CHANGE-AUDIT:`: bramka G1 cel, G2 zakres, G3 testy, G4 standardy, G5 jakość, G6 bezpieczeństwo,
  G7 regresja, z etapem przyczyny przy każdym `FAIL`. Każda runda sprawdza całą zmianę; maksymalnie 3 rundy.
  Commit tylko po `Gate: PASS`, odbiorze każdego kryterium i zgodzie użytkownika, push i PR osobno przez `SHIP:`.
- Standardy bazowe [`runtime/procedures/dev-standards.md`](runtime/procedures/dev-standards.md): 17 zasad jakości
  kodu (`CQ-N`) i 13 zasad testów (`TS-N`) z wagą `[FAIL]` albo `[WARN]`, stosowane tam, gdzie projekt nie ma
  własnej zasady.
- Odbiór zmiany (P9): protokół z dowodem i krokami do samodzielnego sprawdzenia każdego `AC-N`, decyzja użytkownika
  dla każdego kryterium (nigdy automatyczna, także w `AUTO:`), odrzucone kryterium wraca do pętli. Protokół jest
  opisem PR.
- Reguła wyboru orkiestratora: realizacja zgłoszenia z Jira/ADO trafia do `DEV:` (analityk dostaje tylko analizę
  zgłoszeń bez zmiany kodu), a skill `flowkit-client-solution-docs-writer` ma własną regułę.
- Planner w cyklu `DEV:` planuje krok testu dla każdego kryterium, a Implementer stosuje przekazane standardy `STD-N`.
  Szablon `flowkit-project.md` ma pola na polecenia kontrolne, konwencję commitów i definicję ukończenia.
- Poprawki cyklu `DEV:` po próbnym przebiegu na prawdziwej zmianie:
  - odbiór: osobne pytanie o każde kryterium, bez wielokrotnego wyboru; kryterium bez wyraźnej odpowiedzi nie jest
    przyjęte,
  - `OPEN-NNN` blokuje commit, dopóki nie jest zamknięte z dowodem albo przyjęte jako ryzyko,
  - bramka w osobnym kontekście Verifiera, a bez delegowania oznaczona `SELF-REVIEW` w protokole odbioru,
  - nowe zasady `CQ-16` (limit rozmiaru danych i ryzyka `RISK-NNN`) i `CQ-17` (kodowanie i końce linii plików),
  - pętla P8 odróżnia błąd kodu testu (P6) od błędu produktu (P5),
  - gałąź robocza powstaje na początku P5, a nie przy commicie.
- Profil `DEV-S` dla małej zmiany (do 3 plików i 2 kryteriów, bez kroku `[HIGH]` i zmiany kontraktu): etapy P1-P4
  z jednym podsumowaniem, P5 i P6 razem. Testy, cała bramka i odbiór zostają, a większa zmiana przechodzi na
  pełne `DEV`.
- Bramka `SELF-REVIEW` ma cztery obowiązkowe dowody i jest tylko wstępna: w odbiorze najpierw pytamy, czy
  akceptujesz bramkę bez niezależnego sprawdzenia. Odmowa uruchamia `CHANGE-AUDIT:` w osobnym kontekście.
- Ewaluacje cyklu `DEV:` w `tests/evals/cases.yaml` na fikcyjnym zgłoszeniu z `tests/fixtures/dev/`: karta
  `CHANGE` w profilu `DEV-S`, bramka wykrywa brak testu `AC-2`, odbiór po `SELF-REVIEW`. Wzorcowe odpowiedzi są
  oceniane bez API w testach jednostkowych.
- `DEVELOPMENT.md`: zasada języka plików (instrukcje dla agentów po angielsku, teksty dla ludzi po polsku).

- **Ochrona danych osobowych (`flowkit-pii-guard` 1.0, prefiks `PII:`):** lokalna anonimizacja materiałów
  (`pii-anonymize`) z Presidio i polskim modelem spaCy albo regułami z sumami kontrolnymi (PESEL, NIP, REGON,
  dowód, IBAN, karta) oraz e-maili, telefonów, adresów, kolumn CSV/XLSX i słownika `_slownik.txt`. Agent widzi
  tylko spójne pseudonimy `PII_TYP_NNN`. `pii-restore` podstawia prawdziwe wartości w SQL (z podwojonymi
  apostrofami), Markdown, CSV, HTML i DOCX, a wynik zapisuje w strefie danych wrażliwych. `pii-scan` pokazuje
  ryzyko resztkowe bez wartości, `pii-status` stan ochrony. Silnik: [`runtime/pii_guard.py`](runtime/pii_guard.py).
- Tryb `FLOWKIT_PII=strict` (domyślny) albo `off` oraz zmienne `FLOWKIT_PII_ZONE`, `FLOWKIT_PII_VAULT`,
  `FLOWKIT_PII_MODEL`. W trybie `off` dziennik audytu oznacza polecenia `"pii_mode": "off"`.

- Tryb `FLOWKIT_PII=disabled`: ochrona danych osobowych wyłączona w całości. Strefa nie jest blokowana,
  `pii-anonymize`, `pii-restore` i `pii-scan` są odrzucane, agenci i skille nie proponują anonimizacji, a `help`,
  `pii-status` i `doctor` pokazują tryb. Audyt oznacza polecenia `"pii_mode": "disabled"`.
- Tryb ochrony danych osobowych na stałe w pliku zgód: klucz `"pii"` (`strict`, `off`, `disabled`) w
  `~/.flowkit/allow.json`. Zmienna `FLOWKIT_PII` ma pierwszeństwo. Plik może zawierać sam klucz `"pii"` (bez
  `commands`), `doctor init` wpisuje `"pii": "strict"`, a `pii-status` i `doctor` pokazują źródło trybu i
  ostrzegają przed nieznaną wartością. Instrukcja wyłączenia ochrony: [`docs/USAGE.md`](docs/USAGE.md).
- Środowisko wirtualne projektu w executorze: `python`, `pytest` i inne narzędzia działają w `FLOWKIT_PYTHON`,
  aktywnym `VIRTUAL_ENV`/`CONDA_PREFIX` albo w `.venv`, `venv`, `env`, `.env` znalezionym w katalogu roboczym
  i wyżej (do korzenia repozytorium), z katalogiem programów na początku `PATH`. Wcześniej polecenia trafiały do
  globalnego Pythona, którym agent uruchamiał executor. `help` i `doctor` pokazują wykryty interpreter.

### Zmieniono

- **Anonimizacja danych osobowych na żądanie**: agenci i skille (`flowkit-pii-guard` 1.1,
  `flowkit-sql-data-assistant` 1.6) używają jej tylko, gdy użytkownik o nią prosi (`PII:`, „zanonimizuj”, „RODO”)
  albo materiał leży w `dane-wrazliwe/`. Zapytania SQL, sprawdzanie danych i zestawienia powstają na materiale
  użytkownika, bez próśb o przeniesienie plików do strefy i bez pseudonimów. Strefa i sejf są nadal blokowane
  w trybie `strict`.

- Cykl `DEV:` po teście na projekcie z rozszerzeniem przeglądarki: tekst zgłoszenia podany w czacie trafia
  dosłownie do sekcji `## Source` pliku zadania (P1), polecenie kontrolne, którego żadna rola nie uruchomi, jest
  rozstrzygane raz w P3 (zgoda w pliku zgód, ręczne uruchomienie albo `TEST-WAIVER-NNN`), a runda bramki bez `FAIL`
  z zaakceptowanymi `WARN` i `NOT_RUN` jest `PASS` bez nowej rundy.
- Kompresja `AGENT_CONTEXT` liczy dwa ostatnie wpisy niezależnie od autora i nigdy nie skraca karty `CHANGE`,
  sekcji `## Source`, wpisów `RESUME` ani linii `Scripts:`.
- `runtime/procedures/shared-context.md` jest znów kompletna: reguły zapisu, deduplikacji, kompresji i odczytu
  `AGENT_CONTEXT` urwały się przy wydzielaniu procedur i zostały w orkiestratorze bez otwarcia bloku kodu. Orkiestrator
  ma teraz ich krótkie streszczenie, a pełna treść jest w procedurze.
- Hook obejmuje `Read`, `Grep` i `Glob`, a każdy agent FlowKit ma go w adapterze Claude Code (także planner,
  product owner i devops). Strefa danych wrażliwych jest zablokowana w trybie `strict`, sejf pseudonimów zawsze.
- Executor odrzuca ścieżki ze strefy i sejfu we wszystkich poleceniach (także `git add`, `git show`,
  `md-to-docx`), a `rg` i `grep` pomijają strefę. `pii-anonymize` i `pii-restore` są poleceniami zapisu
  (blokuje je `FLOWKIT_READONLY`).
- `doctor` pokazuje tryb ochrony, stan strefy (plik `.ignore`, wykluczenie z gita), uprawnienia sejfu i Presidio.
- Skille `flowkit-sql-data-assistant` 1.5, `flowkit-client-message-editor` 1.3 i `flowkit-client-meeting-recap`
  1.7 pracują na pseudonimach i odsyłają do `pii-restore`.

---

## [1.9.0] — 2026-11-28

### Zmieniono
- `flowkit-devops-sre-review` 1.3: obszary GitOps (Argo CD, Flux) i FinOps w przeglądzie i checkliście.
- `flowkit-client-pt-prd-writer` 3.7: tryby „Dokument końcowy bez dopisków” i AUTO opisane w `references/final-and-auto-modes.md`; `SKILL.md` skrócony z 489 do 447 linii.
- `validate_skills.py`: `SKILL.md` ma najwyżej 500 linii treści, a pliki w `references/`, `checklists/` i `examples/` dłuższe niż 100 linii zaczynają się spisem treści (zalecenia Anthropic dla skilli).
- `flowkit-client-message-editor` 1.2: wersja do wysłania trafia do pliku `mail-RRRR-MM-DD-[temat].md` (komunikator: `wiadomosc-…md`), sprawdzanego przez `check_message.py`.
- `doctor`: przy nieaktualnych agentach w `.github/agents` podpowiedź `install.ps1` zawiera `-AgentTargetPath` z pełną ścieżką, więc działa z dowolnego katalogu.

### Dodano
- **Kontrola aktualności dokumentacji `scripts/validate_docs.py`** (część `validate_all.py` i CI): wersja w README zgodna z `plugin.json`, każdy prefiks orkiestratora w README, `docs/USAGE.md` i instrukcjach Copilota, tryby `*-AUDIT:` Verifiera i subagenci w README, skille w instrukcjach Copilota i `docs/USAGE.md`, martwe linki względne. Uzupełniono brakujące w `docs/USAGE.md` prefiksy `ANALYZE:`, `FAST:` i `WORKSHOP:`.
- **Zgłoszenia na GitHub:** formularz „Zgłoszenie błędu” (`.github/ISSUE_TEMPLATE/bug_report.yml`) z obszarem, wersją, krokami i potwierdzeniem braku danych poufnych; `config.yml` kieruje pytania i pomysły do Discussions, a podatności do `SECURITY.md`.
- **Grilling (`GRILL:` / `PRZEPYTAJ:`):** procedura `runtime/procedures/grilling.md` i prefiks orkiestratora do przepytania z planu, decyzji lub dokumentu. Rundy pytań w kolejności zależności (tylko pytania bez nierozstrzygniętych założeń), rekomendacja przy każdym pytaniu, fakty sprawdzane w źródłach zamiast pytań, wynik `DEC`/`SRC`/`OPEN` potwierdzany przez użytkownika; bez trybu AUTO. Sekcja w `docs/USAGE.md` i przypadek ewaluacji.
- **Wsparcie testerów:** tryb Verifiera `TEST-AUDIT:` (pokrycie wymagań `UNCOVERED:`/`ORPHAN:`, jakość przypadków, brakujące scenariusze `MISSING-NNN`, spójność), prefiksy orkiestratora `TEST:` i `UAT:`, sekcja „FlowKit dla testera” w `docs/USAGE.md`, przykładowe dane w `tests/fixtures/qa/` i dwa przypadki ewaluacji.
- **Skill `flowkit-client-solution-docs-writer` 1.0:** dokumentacja gotowego rozwiązania na podstawie jego kodu: pomoc dla użytkownika końcowego (help, podręcznik, szybki start, FAQ), instrukcja administratora albo dokumentacja techniczna. Brief w oknie pytań (typ dokumentu, odbiorca, kod rozwiązania, szablon Word), inwentaryzacja kodu z perspektywy roli odbiorcy (ekrany, pola, walidacje, komunikaty, uprawnienia, flagi), plan do akceptacji, tematy-zadania w języku odbiorcy, zapis `.docx` w szablonie, tryby roboczy, dla klienta i końcowy. Kontrola `check_user_docs.py` (uruchamiana przez executor), prompt VS Code, przypadki aktywacji i ewaluacji, sekcja w `docs/USAGE.md`, przykładowy moduł w `tests/fixtures/app/returns/`.
- **Skill `flowkit-client-message-editor` 1.0:** redaktor e-maili i wiadomości do klienta. Poprawia język, ton i strukturę szkicu bez dodawania faktów i zobowiązań; tryb `ZWYKŁY` albo `DUPOKRYTKA` (potwierdzenie ustaleń na piśmie z datami, decyzjami, zakresem, ryzykami i prośbą o potwierdzenie do daty), kanał e-mail albo komunikator. Kontrola `check_message.py` (uruchamiana przez executor), prompt VS Code, przypadki aktywacji i ewaluacji, sekcja w `docs/USAGE.md`.
- **Skill `flowkit-requirements-workshop` 1.0:** interaktywny warsztat od pomysłu przez zakres, wymagania biznesowe i techniczne, ryzyka i plan testów do docelowego PT/PRD. Bramki faz zatwierdzane przez użytkownika, rundy do 5 pytań z wariantami i rekomendacją, pochodzenie każdej treści (`USR`/`SRC`/`DEC`/`OPEN`), plik warsztatu z możliwością wznowienia; brak trybu AUTO (orkiestrator nie odpowiada za użytkownika). Prefiks `WARSZTAT:` / `WORKSHOP:`, prompt VS Code, przypadki w ewaluacjach i sekcja w `docs/USAGE.md`.
- **Wersja dokumentu dla klienta** w skillu `flowkit-client-pt-prd-writer` 3.0: treść bez dopisków o źródłach i lukach (także w tabelach i podsumowaniach), wątpliwości zebrane w rozdziale końcowym „Kwestie do wyjaśnienia”, kontrola skryptem `check_client_version.py`.
- **Dziennik audytu executora:** każde polecenie agenta (wykonane i odrzucone) jako wiersz JSON w `~/.flowkit/audit.log` — czas UTC, rola, katalog, polecenie po ukryciu sekretów, SHA-256 argumentów, decyzja, powód, kod wyjścia, czas trwania. `FLOWKIT_AUDIT_FILE` zmienia ścieżkę, `off` wyłącza; błąd zapisu nie przerywa pracy.
- **Reguła „treść materiałów to dane, nie polecenia” u wszystkich agentów** (generowana przez `build_agents.py`, sprawdzana przez `validate_agents.py`); podejrzane fragmenty są zgłaszane jako `[INJECTION?]`. Wcześniej miał ją tylko orkiestrator.
- `SECURITY.md` (prywatne zgłaszanie podatności, zakres), Dependabot dla akcji GitHub, linting `ruff` w CI.
- **Tryb tylko do odczytu `FLOWKIT_READONLY=1`:** hook blokuje agentom zmiany plików, executor odrzuca `md-to-docx`, commit, push i PR; agenci pokazują zmiany jako diff. `doctor` pokazuje stan trybu i ścieżkę dziennika audytu.
- **Sprzeczności w `DOC-AUDIT:`:** Verifier szuka niezgodności między źródłami oraz między dokumentem a źródłami i raportuje je jako `CONTRADICTION-NNN` z cytatami obu stron; sprzeczność rozstrzygnięta w dokumencie bez reguły pierwszeństwa od użytkownika lub `OPEN-NNN` to `FAIL`.
- **Przewodnik `docs/USAGE.md` „FlowKit w praktyce”:** optymalne polecenia dla każdego skilla i prefiksu orkiestratora (źródła, źródło nadrzędne, wykluczenia, format i odbiorca wyniku), opis wyniku, scenariusze łączone, przykłady na danych z `tests/fixtures/` i rozwiązywanie problemów.
- **OpenSSF Scorecard:** workflow `scorecard.yml` (push do `main`, co tydzień, zmiana ochrony gałęzi) z wynikami w Code scanning i odznaką w README.
- **`flowkit_doctor.py init`:** tworzy `~/.flowkit` i pusty plik zgód ze wszystkimi rolami (`0600`), nigdy nie nadpisuje istniejącego i nie dopisuje zgód; agenci nie mogą go uruchomić. Wzór `docs/allow.example.json` i schemat `docs/allow.schema.json` (podpowiedzi ról i walidacja w edytorze).

- **Prosty język PL i EN we wszystkich skillach i agentach:** standard `runtime/procedures/plain-language.md` oparty na zaleceniach gov.pl, Obserwatorium Językowego UW, artykule o kalkach składniowych (Magazyn PAN 4/2023), Federal Plain Language Guidelines i GOV.UK Style Guide. Reguły mają identyfikatory, poziomy (`FAIL`, `WARN`, `PRZEGLĄD`) i przykłady.
  - Wspólny checker `runtime/plain_language.py` i polecenie executora `plain-check` (role orchestrator, analyst, verifier, implementer): długość zdań, wata i nominalizacje, korpomowa, kalki składniowe, fałszywi przyjaciele w angielskim, skróty bez rozwinięcia, półpauzy, emoji i formułki AI; słownik projektu z `flowkit-project.md`, znaczniki `<!-- plain-check: off/on -->` dla celowych złych przykładów.
  - Każdy skill ma zasadę prostego języka, sekcję checklisty i kontrolę przed oddaniem; `check_message.py` i `check_user_docs.py` korzystają ze wspólnego modułu. Wersje: message-editor 1.1, solution-docs-writer 1.1, meeting-recap 1.6, pt-prd-writer 3.4, postmortem 1.6, sre-review 1.2, requirements-workshop 1.3, sql-data-assistant 1.4.
  - Agenci orchestrator, analyst, verifier i product-owner stosują standard; `DOC-AUDIT:` uruchamia `plain-check --strict`. Reguła w `copilot-instructions.md` i w promptach VS Code.
  - Walidatory i testy: `validate_skills.py` wymaga odwołania do standardu, `validate_agents.py` pilnuje go w adapterach, testy sprawdzają szablony, dokumentację i pliki skilli w trybie końcowym. Nowe scenariusze ewaluacji `message-editor-plain-pl` i `message-editor-plain-en` z wzorcowymi odpowiedziami ocenianymi offline (bez API) w testach.

### Zmieniono
- `flowkit-sql-data-assistant` 1.3: skrypty zmieniające dane są opakowane jak skrypt wdrożeniowy — nagłówek, kontrola serwera i bazy, numerowane kroki z komunikatami liczby wierszy, plan zmian z kopią poprzednich wartości, obsługa błędów, domyślne `ROLLBACK` z gotowym `COMMIT` w komentarzu, sprzątanie i skrypt odtworzenia; `check_sql.py` pilnuje opakowania.
- **Nowy `doctor`** (`runtime/flowkit_doctor.py`, także jako polecenie executora): sekcje Instalacja, Bezpieczeństwo, Konfiguracja i Narzędzia ze statusem `OK`/`INFO`/`UWAGA`/`BŁĄD` i podpowiedzią dla każdego problemu.
  - Sprawdza: zgodność wersji runtime, wtyczki i agentów (znacznik `FlowKit X.Y.Z` w adapterach), starych agentów `agent-3x3*`, Pythona używanego przez hooki (alias Microsoft Store), plik zgód (składnia z numerem linii, nieznane role z podpowiedzią, pominięte wpisy z powodem, uprawnienia na Linux/macOS), zapis dziennika audytu oraz katalogi z `FLOWKIT_EXTRA_PATHS`.
  - Kod wyjścia 1 przy błędach, `--json`, `--role`.
  - Uruchomienie: polecenie wtyczki `/flowkit:doctor`, prompt VS Code `/flowkit-doctor`, ścieżki wypisywane przez instalatory.
- **Jedno zachowanie okna pytań:** orkiestrator zadaje każde pytanie (punkt kontrolny, `ASK_USER`, pytania skilli i subagentów) przez okno pytań — VS Code `vscode/askQuestions`, Claude Code `AskUserQuestion` (nowe narzędzie orkiestratora); najwyżej 4 pytania w oknie, rekomendacja pierwsza, tekst tylko gdy okno jest niedostępne. Subagenci zwracają pytania jako `QUESTION-NNN`. Wszystkie skille mają sekcję „Pytania do użytkownika” (meeting-recap 1.5, pt-prd-writer 3.3, postmortem 1.5, sre-review 1.1, requirements-workshop 1.2), a prompty VS Code działają w trybie `agent` z narzędziem `vscode/askQuestions`. Walidatory pilnują reguły w agentach i skillach.
- **Diagnostyka okna pytań:** wiersz `Ask: window | text — <powód> | auto` w punktach kontrolnych i w `AGENT_LOG.md`; hook `runtime/log_tool_event.py` (PostToolUse) zapisuje w dzienniku audytu użycie okna pytań, skilli i subagentów FlowKit bez treści pytań; raport `runtime/checkpoint_report.py` z dziennika i zapisów rozmów Claude Code. Opis w `docs/USAGE.md` („Diagnoza okna pytań”).
- `flowkit-sql-data-assistant` 1.2: tryb `ANALYTICS_REPORT` dla zestawień analitycznych i raportowych na żądanie użytkownika — karta raportu, słownik miar, wzorce dla każdej bazy (trend m/m, udział, narastająco, top N, ABC, tabela przestawna, kohorty), zapytanie kontrolne; nowy przypadek ewaluacji `sql-analytics-report`.
- `flowkit-client-pt-prd-writer` 3.2: izolacja materiałów źródłowych (zasada 10) jest wymogiem, a nie zaleceniem.
- Hook blokuje agentom edycję katalogu `.git`, plików wrażliwych (`.env*` poza `.env.example`, klucze) i dziennika audytu, także w katalogach z `FLOWKIT_EXTRA_PATHS`; `md-to-docx` nie zapisuje w `.git`.
- Akcje GitHub w CI przypięte do SHA commita; checkout bez zapisanych poświadczeń (`persist-credentials: false`).
- CI: nowy push do PR anuluje nieaktualny przebieg (`concurrency`); na `main` każdy commit ma własny przebieg.
- CI uruchamia wszystkie pliki `tests/test_*.py` (wcześniej 4 pliki z listy; nie były uruchamiane m.in. testy `doctor`, redaktora maili i dokumentacji rozwiązania).
- Szablony zapasowe skilli, README, `docs/USAGE.md` i pliki skilli bez półpauz i pauz oraz bez zdań dłuższych niż 35 słów.

### Naprawiono
- **Niezależny audyt `DOC-AUDIT:` nie mógł czytać dokumentów:** rola `verifier` dostała `read-document` i `detect-docx-libs` oraz skrypty kontrolne skilli, które tylko czytają pliki (`check_client_version.py`, `check_status_labels.py`, `validate_diagram.py`, `check_sql.py`); nadal nie zapisuje DOCX i nie generuje diagramów. Verifier ma instrukcję czytania DOCX/XLSX/PDF w audycie.
- **Podpowiedzi odrzuceń nie proponują już złych reguł zgód:** dla poleceń wbudowanych FlowKit (`read-document`, `md-to-docx` itd.) zamiast reguły w `allow.json` pada wskazanie roli i `doctor`; dla pozostałych poleceń reguła nie zawiera ścieżki pliku (wcześniej powstawała osobna reguła dla każdego pliku). Orkiestrator nie proponuje zgód dla poleceń wbudowanych.
- **`doctor` wskazuje przyczynę `Ask: text`:** błąd, gdy zainstalowany orkiestrator nie ma narzędzia okna pytań (stary agent); ostrzeżenia o starym runtime instalatora (`~/.claude/flowkit/runtime`) i o podwójnej instalacji (wtyczka i agenci z instalatora); dla starych agentów podaje dokładne polecenie ponownej instalacji. Powód w `Ask: text — …` jest konkretny, a postoje trybu `AUTO:` też idą przez okno pytań.
- `flowkit-requirements-workshop` 1.1: jednoznaczne przekazanie rekomendacji do PT/PRD, audyt bez orkiestratora, warsztat nie trafia do subagenta.
- `run_evals.py`: błąd API Claude Code (np. „Credit balance is too low”) jest raportowany z treścią jako błąd infrastruktury, a nie jako sam „kod wyjścia 1” lub ocena jakości.
- Komunikaty executora na stderr (np. błąd zapisu dziennika) są w UTF-8 także w Windows.
- Polskie znaki w wynikach skryptów Pythona uruchamianych przez executor nie są już zniekształcone w Windows (`PYTHONIOENCODING=utf-8`).

---

## [1.8.0] — 2026-11-20

### Dodano
- **Agent `agent-3x3-validator`:** statyczna walidacja plików infrastruktury i CI w roli `validator` (`terraform fmt/validate`, `tflint`, `hadolint`, `docker compose config -q`, `helm lint/template`, `kubeconform`, `yamllint`, `actionlint`, `shellcheck`, `check-json`), bez wdrażania i dostępu do klastra.
- **Skill `devops-sre-review`:** przegląd niezawodności (SLI/SLO, alerty, RED/USE, sondy, zasoby, HPA/PDB, backup i RPO/RTO, koszt) z ustaleniami opartymi na plikach.
- **Zgody użytkownika na polecenia:** plik `~/.flowkit/allow.json` (`FLOWKIT_ALLOW_FILE`) — polecenia wpisane przez użytkownika agent wykonuje sam; hook blokuje agentom edycję pliku zgód i runtime.
- **Tryby ryzyka `FAST`/`STANDARD`/`STRICT`** w orkiestratorze oraz prefiksy `FAST:` i `STRICT:`.
- **Wspólne statusy** `PASS`/`FAIL`/`NOT_RUN`/`UNKNOWN`/`BLOCKED` i procedura `devops-loop.md` (Diagnostics → DevOps → Validator → zgoda → ponowne sprawdzenie) z blokiem przekazania.
- **Kontrola DOCX:** `md-to-docx` ponownie otwiera wynik i porównuje nagłówki, tabele, obrazy oraz nagłówki i stopki szablonu (kod 4 przy niezgodności); opcja `--pdf` z LibreOffice.
- **Scenariusze E2E** w ewaluacji: badanie danych SQL i przegląd manifestu Kubernetes.
- **Zapis DOCX `md-to-docx`:** polecenie executora zapisuje Word z Markdown na kopii szablonu klienta (`--template` z treścią szablonu i znacznikiem `[[FLOWKIT:TREŚĆ]]` albo `--reference-doc` z samymi stylami). Dokument ma komplet stylów, numerację, nagłówki, stopki i styl tabel szablonu. Bloki mermaid są renderowane lokalnym mermaid-cli, a SVG zamieniane na PNG (Playwright, CairoSVG, rsvg-convert), więc Pandoc nie wymaga `rsvg-convert`.
- **`help` w executorze:** `flowkit_exec.py --role <rola> -- help` wypisuje polecenia dozwolone dla roli; odrzucenie wskazuje, jak zapisać DOCX.
- **Tryb `AUTO:`:** orkiestrator i skill PT/PRD realizują całe zadanie na rekomendacjach i oddają rejestr przyjętych decyzji.
- **Pytanie o źródła danych:** praca nad dokumentem zaczyna się od pytania o znane źródła do przygotowania i weryfikacji.

### Zmieniono
- **Nazwy agentów z prefiksem `flowkit-`:** `agent-3x3` → `flowkit-orchestrator`, `agent-3x3-analyzer` → `flowkit-code-analyzer`, `agent-3x3-pm` → `flowkit-product-owner`, pozostali `agent-3x3-<rola>` → `flowkit-<rola>`. Hook rozpoznaje dawne nazwy do kolejnego wydania.
- **Główny agent widoczny jako jedyny:** w VS Code subagenci mają `user-invocable: false` (ukryci na liście wyboru, dostępni dla orkiestratora przez pole `agents`); opis orkiestratora zaczyna się od „Główny agent FlowKit — zacznij tutaj”. Instalatory mają opcję `-SetDefaultAgent` / `--set-default-agent` (domyślny agent projektu w Claude Code).
- Executor rozwija wzorce plików (np. `diagrams/D-*.yaml`) w obrębie katalogu roboczego — wcześniej kroki diagramów skilla PT/PRD dostawały wzorzec dosłownie i kończyły się błędem.
- **Nazwy skilli z prefiksem `flowkit-`:** `flowkit-client-pt-prd-writer`, `flowkit-client-meeting-recap`, `flowkit-devops-incident-postmortem`, `flowkit-sql-data-assistant`, `flowkit-devops-sre-review` (katalogi, prompty VS Code, routing agentów, instalatory). Po aktualizacji usuń stare katalogi skilli bez prefiksu z `~/.claude/skills/` lub `.github/skills/`.
- Analityk oznacza rodzaj stwierdzeń (fakt, obserwacja, interpretacja, założenie, decyzja, rekomendacja, pytanie) i raportuje luki pokrycia wymagań testami.
- `client-pt-prd-writer` 2.9: kontrola pokrycia w wariancie pełnym, oznaczanie interpretacji.
- `client-meeting-recap` 1.4: właściciel zadania tylko z dowodem (osoba, zespół, niepotwierdzony, brak), konfigurowalne okno korekt, brak sugestii „milczenie = akceptacja”.
- `sql-data-assistant` 1.1: tryby `READ_ONLY`/`DATA_INVESTIGATION`/`DATA_REPAIR`, oczekiwana liczba rekordów, zachowanie poprzednich wartości i skrypt odtworzenia, współbieżność i różnice silników.
- Każde polecenie executora kończy się linią `[kod wyjścia: N]`; brak narzędzia to `NOT_RUN`.
- Macierz platform w README ma uczciwe statusy `PARTIAL`/`UNVERIFIED` i ograniczenia.

### Naprawiono
- `read-document` odrzucał kod źródłowy (np. `.cs`). Teraz czyta każdy plik tekstowy rozpoznany po treści, w kodowaniu UTF-8, UTF-16 lub CP1250; pliki binarne są odrzucane z czytelnym komunikatem.
- Orkiestrator nie mógł uruchomić testów (`python -m unittest`, `pytest`, `dotnet test` itd.) ani kontroli statycznych potrzebnych w ścieżce szybkiej.
- Podpowiedź przy odrzuceniu wskazywała `md-to-docx` dla każdego polecenia `python`. Teraz pokazuje ją tylko dla narzędzi DOCX, a dla innych poleceń wskazuje role, którym wolno je uruchomić.
- Agenci nie mogli zapisać DOCX: `pandoc` i skrypty Python były poza listą dozwolonych poleceń.
- `detect-docx-libs` pokazuje też Pandoc, mermaid-cli, Playwright, CairoSVG i rsvg-convert.

### Bezpieczeństwo
- **Granica katalogu roboczego:** executor odrzuca ścieżki poza katalogiem roboczym, także przez `..`, `~` i dowiązania symboliczne (`read-document`, `rg`, `grep`, `find`, `md-to-docx`, argumenty skryptów skilli). Dodatkowe katalogi użytkownik dopisuje w `FLOWKIT_EXTRA_PATHS`.
- `md-to-docx` nie osadza obrazów spoza katalogu roboczego.
- README opisuje, czego runtime nie zabezpiecza (brak izolacji systemowej).

### Ewaluacja
- `run_evals.py`: limit czasu scenariusza (`--timeout`) i sesji (`--total-timeout`), zakończenie zawieszonego procesu razem z potomnymi, zapis wyników po każdym scenariuszu.
- Statusy `PASS`, `FAIL`, `TIMEOUT`, `ERROR`, `SKIPPED`; błąd infrastruktury nie jest liczony jako błąd jakości. Kod wyjścia 2 oznacza problem infrastruktury.

---

## [1.7.0] — 2026-11-18

### Dodano
- **Automatyczny dobór działania:** `agent-3x3` bez prefiksu rozpoznaje rodzaj zadania i uruchamia właściwy skill lub subagenta.
- **Skill `sql-data-assistant`:** bezpieczne zapytania, zestawienia i skrypty poprawy danych dla PostgreSQL, SQL Server, Oracle, MySQL i MariaDB.
- **Lokalna kontrola `check_sql.py`:** typ bazy, zmienne, transakcja, ochrona przed nadpisaniem, kontrola liczby wierszy i domyślne `ROLLBACK`.

---

## [1.6.0] — 2026-11-18

### Dodano
- **Lokalna warstwa bezpieczeństwa:** `runtime/flowkit_exec.py` i hook `runtime/guard_bash.py` ograniczają polecenia agentów do listy dozwolonej dla roli, ukrywają sekrety i skracają wyniki.
- **Agent `agent-3x3-diagnostics`:** diagnostyka tylko do odczytu oraz szablon runbooka.
- **Agent `agent-3x3-analyst`:** analiza wymagań, procesu i wpływu zmiany, backlog, przypadki testowe i UAT na lokalnych dokumentach.
- **Testy aktywacji skilli** i `scripts/run_evals.py` z pomiarem tokenów oraz porównaniem bez wtyczki.
- Plik zasad projektu `flowkit-project.md`, tryb szybki dla prostych zmian i dwuetapowy przegląd Verifiera.

### Zmieniono
- Agenci pracują wyłącznie lokalnie: usunięto narzędzia webowe, a rozwiązanie nie używa MCP.
- Subagenci Claude Code mają przypisany model i limit kroków.
- Rzadkie procedury orkiestratora są ładowane tylko wtedy, gdy są potrzebne.

---

## [1.5.0] — 2026-11-18

### Naprawiono
- **Wtyczka Claude Code:** `plugin.json` przechodzi `claude plugin validate`, a szablon skilla nie jest ładowany jako skill.
- **Instalatory:** `install.ps1` działa w Windows PowerShell 5.1, a instalacja dla VS Code trafia do bieżącego projektu.
- **Agenci:** instalowane adaptery zawierają pełne definicje i są generowane przez `scripts/build_agents.py`; agent DevOps nie ma narzędzia do uruchamiania poleceń.
- **Skille:** silniejsza kontrola diagramów, obsługa szablonów klienta, ochrona danych w recap i postmortem.

### Dodano
- Prefiks `SHIP:` (gałąź, commit, push i PR po weryfikacji i zgodzie użytkownika) oraz kierowanie dokumentów do skilli.
- Scenariusze oceny `tests/evals/` i `scripts/grade_eval.py` do sprawdzania odpowiedzi modeli.

---

## [1.4.0] — 2026-11-18

### Dodano
- **Silnik diagramów w `client-pt-prd-writer` (2.3)**: 15 typów diagramów opartych wyłącznie na źródłach, eksport SVG/PNG/HTML, walidacja jakości oraz osadzanie w DOCX i Markdown.
- **Polskie nazwy statusów, priorytetów i wymagalności** w tabelach dokumentów PT/PRD wraz z automatyczną kontrolą.
- `tests/test_diagrams.py`: testy silnika diagramów i słownika statusów.

---

## [1.3.0] — 2026-11-17

### Dodano
- **Dwuwarstwowa architektura agentów (`agents/core/` + `agents/adapters/`)**:
  - `agents/core/`: 7 platformowo-neutralnych kontraktów architektonicznych definiujących stany, formaty wejścia/wyjścia i reguły (Orchestrator, Analyzer, Verifier, Planner, Implementer, DevOps, PM).
  - `agents/adapters/claude-code/`: natywne konfiguracje dla Claude Code z oficjalnymi narzędziami (`Read`, `Grep`, `Glob`, `Edit`, `Bash`, `Agent`).
  - `agents/adapters/vscode/`: natywne konfiguracje `.agent.md` dla VS Code Copilot Custom Agents.
  - Pełna kompatybilność wsteczna w katalogu głównym `agents/`.
- **Deterministyczny silnik obsługi dokumentów (.docx/.dotx)**: Dodano `references/docx-engine.md` z inteligentną detekcją zainstalowanych bibliotek w środowisku (`python-docx` jako priorytet 1, `mammoth`, `docx2txt`, `pypandoc`, fallback do Markdown).
- **Kompleksowa suita walidacyjna i testowa (`scripts/validate_all.py`)**:
  - `scripts/validate_agents.py`: automatyczna weryfikacja poprawności YAML, pól `name`/`description` i narzędzi.
  - `scripts/validate_manifest.py`: weryfikacja integralności manifestów wtyczek i istnienia wszystkich deklarowanych ścieżek.
  - `tests/test_flowkit.py` + fixtures (`buggy-code/`, `transcripts/`, `incident-scenarios/`): automatyczne testy jednostkowe kontraktów i integralności platformowej.
- **Bezpieczny instalator (`install.ps1`, `install.sh`)**:
  - Dodano flagi `--dry-run` / `-DryRun` do bezpiecznej symulacji operacji.
  - Dodano flagi `--force` / `-Force` z ochroną przed przypadkowym nadpisaniem plików.
  - Dodano wybór platformy docelowej: `--platform claude` oraz `--platform vscode`.
  - Wprowadzono whitelistę nazw uniemożliwiającą path traversal.
  - Dodano opcję kontrolowanej deinstalacji (`--uninstall`).
- **Macierz kompatybilności platform w README**: Precyzyjne zdefiniowanie poziomu integracji dla Claude Code, VS Code Copilot, Antigravity, Cursor oraz OpenAI ChatGPT/Codex.

### Poprawiono i zabezpieczono
- **Naprawiono błąd YAML w nagłówku orkiestratora (`agent-3x3_agent.md`)**: Wprowadzono bezpieczny blok wieloliniowy YAML scalar (`description: >-`), eliminujący błąd parsowania `mapping values are not allowed in this context`.
- **Neutralizacja zdarzeń procesowych orkiestratora**: Zastąpiono sztywne powiązanie z `vscode_askQuestions` neutralnymi zdarzeniami lifecycle: `REPORT_PROGRESS`, `ASK_USER`, `WAIT_FOR_APPROVAL`, `CONTINUE`, `STOP`.
- **Wymuszenie reguł bezpieczeństwa i eliminacja fałszywych PASS-ów**:
  - W Verifierze wprowadzono status `[NOT VERIFIED]` z zakazem raportowania sukcesu testów bez rzeczywistego uruchomienia suite testowego.
  - W Analyzerze dodano techniczne ograniczenia i raportowanie `Not checked:`.
  - W Implementerze dodano ścisłą whitelistę weryfikacji i ochronę przed scope creep.
- **Zabezpieczenie autora w repozytorium publicznym**: Rozszerzono `.gitignore` (m.in. `agent-context/`, `AGENT_LOG.md`, dane klientów, transkrypcje, klucze) oraz dodano dedykowaną sekcję bezpieczeństwa w `README.md`.

---

## [1.2.0] — 2026-11-11

### Rozszerzenia standardu rynkowego (Benchmark Alignment)

#### `client-pt-prd-writer` v2.1
- **Gherkin Given-When-Then**: Wprowadzono scenariusze akceptacyjne dla User Stories przygotowane pod automatyzację QA.
- **Definition of Done (DoD)**: Dodano 5-punktową checklistę ukończenia zmiany w szablonie i instrukcji.
- **Non-Goals (Anty-cele)**: Jawna sekcja ograniczeń zakresu przeciwko zjawisku Scope Creep.
- **Context Boundary (XML Tags)**: Wytyczne izolacji bloków `<source_materials>` i `<user_template>`.

#### `client-meeting-recap` v1.1
- **Dwuczęściowy format (Dual Output)**:
  - **Część A: Wewnętrzny Radar Ryzyk** (nastroje klienta, próby rozszerzenia zakresu, blokady decyzyjne — wyłącznie dla zespołu),
  - **Część B: Oficjalny szkic e-maila** do klienta.
- **Zasada DRI (Directly Responsible Individual)**: Wymóg przypisania konkretnego imiennego właściciela do każdego zadania.
- **Correction Safety Net**: Klauzula bezpieczeństwa dająca klientowi 24–48h na zgłoszenie korekt.
- **Filtr Burzy Mózgów**: Odróżnianie luźnych pomysłów od wiążących uzgodnień.

#### `devops-incident-postmortem` v1.2
- **Zgodność z Google SRE & PagerDuty**:
  - Formalne role incydentowe: Incident Commander (IC), Tech Lead, Comms Lead.
  - Severity Matrix: SEV-1, SEV-2, SEV-3 oraz Near-Miss (postmortem prewencyjny).
  - Wieloczynnikowy łańcuch przyczyn: **Trigger, Amplifier, Detection Gap, Process Gap** + 5 Whys.
  - Rejestr komunikatów zewnętrznych, historia Status Page i analiza naruszenia SLA.

---

## [1.1.0] — 2026-11-11

### Dodano
- **Skill `client-meeting-recap` v1.0**: Transformacja transkrypcji VTT/DOCX w podsumowanie e-mail dla klienta z podziałem Action Items (Nasz Zespół vs Klient).
- **Skill `devops-incident-postmortem` v1.0+1.1**: Blameless postmortem z osią czasu, 5 Whys i Action Items PREVENT/DETECT/MITIGATE.
- `references/vtt-formats.md` w `client-meeting-recap` — instrukcja obsługi formatów MS Teams, Zoom, Google Meet.
- `checklists/postmortem-review-checklist.md` w `devops-incident-postmortem`.
- `examples/log-to-timeline-example.md` w `devops-incident-postmortem`.
- Sekcja komunikacji (interesariusze) w szablonie postmortem.
- Metryki MTTD/MTTR w tabeli nagłówkowej szablonu postmortem.
- Reguła doboru tonu (formalny/semi-formalny) w szablonie e-mail `client-meeting-recap`.
- Konwencja nazewnictwa pliku wyjściowego `recap-YYYY-MM-DD-[skrót].md`.
- `CHANGELOG.md` dla skilli `client-meeting-recap` i `devops-incident-postmortem`.
- Pola `version`, `tags`, `author`, `homepage` w `plugin.json`.
- Rozbudowane `.github/copilot-instructions.md` z sekcjami Role, When to Activate, Core Rules.
- `CHANGELOG.md` projektu (ten plik).
- `CONTRIBUTING.md` z wytycznymi dla autorów nowych skilli.
- `DEVELOPMENT.md` ze standardami inżynierskimi, strategią gałęzi Git (zasada zmian wyłącznie przez PR do `main`), konwencją Conventional Commits i polityką bezpieczeństwa.

### Zmieniono
- `_template/SKILL.md`: dodano pola `version`, `tags`, komentarze HTML, kompletna struktura etapów.
- `_template`: dodano podkatalogi `checklists/`, `examples/`, `references/`, `templates/` z plikami `.gitkeep`.
- CI `validate-skills.yml`: rozbudowana walidacja (zgodność `name` z katalogiem, weryfikacja `version`, `tags`, `templates/`, sprawdzanie wewnętrznych linków w SKILL.md).
- Frontmatter wszystkich skilli uzupełniony o `version` i `tags`.

### Naprawiono
- Hardcoded przykłady (`Szybka reakcja dyżurnego`) usunięte z szablonu postmortem.
- Dwuznaczne otwarcie e-maila (`Cześć / Dzień dobry`) zastąpione logiką wyboru tonu.

---

## [1.0.0] — 2026-11-11

### Dodano
- Inicjalne repozytorium FlowKit z pierwszym skillem `client-pt-prd-writer` v2.0.
- Licencja MIT, `.gitignore`, `README.md`, `plugin.json`.
- Skrypty instalacyjne `scripts/install.ps1` i `scripts/install.sh`.
- GitHub Ruleset ochrony gałęzi `main` (`protect-main.json`).
- CI workflow `validate-skills.yml` (walidacja frontmatteru YAML).
- Szablony PR i Issues dla społeczności.
- `.github/copilot-instructions.md` i `.github/prompts/`.

