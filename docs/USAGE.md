# FlowKit w praktyce: gotowe polecenia

Ten przewodnik pokazuje, **jak sformułować polecenie**, żeby FlowKit od razu dał użyteczny wynik: jakie źródła wskazać,
co doprecyzować i czego się spodziewać na końcu. Każdy skill ma polecenie minimalne (działa, ale skill dopyta) i
optymalne (skill od razu wie, co robić).

Spis treści:

1. [Zanim zaczniesz](#1-zanim-zaczniesz)
2. [Budowa dobrego polecenia](#2-budowa-dobrego-polecenia)
3. [Od pomysłu do dokumentu - warsztat wymagań](#3-od-pomysłu-do-dokumentu-flowkit-requirements-workshop)
4. [PT/PRD dla klienta](#4-ptprd-dla-klienta-flowkit-client-pt-prd-writer)
5. [Podsumowanie spotkania](#5-podsumowanie-spotkania-flowkit-client-meeting-recap)
6. [Postmortem po incydencie](#6-postmortem-po-incydencie-flowkit-devops-incident-postmortem)
7. [Przegląd SRE](#7-przegląd-sre-flowkit-devops-sre-review)
   - [Szybki audyt bezpieczeństwa repozytorium](#szybki-audyt-bezpieczeństwa-repozytorium-flowkit-devops-security-audit)
8. [SQL i poprawa danych](#8-sql-i-poprawa-danych-flowkit-sql-data-assistant)
   - [Dane osobowe: anonimizacja i przywracanie](#dane-osobowe-anonimizacja-i-przywracanie-flowkit-pii-guard)
9. [Agenci i prefiksy](#9-agenci-i-prefiksy-orkiestratora)
10. [FlowKit dla testera](#10-flowkit-dla-testera)
11. [Scenariusze łączone](#11-scenariusze-łączone)
12. [Gdy wynik nie jest taki, jak trzeba](#12-gdy-wynik-nie-jest-taki-jak-trzeba)

---

## 1. Zanim zaczniesz

**Uruchom orkiestrator w katalogu projektu** - on dobiera skill lub agenta i pilnuje weryfikacji:

```bash
claude --agent flowkit:flowkit-orchestrator
```

Skill można też wywołać bez orkiestratora: Claude Code uruchamia go sam, gdy prośba pasuje do opisu skilla.
W VS Code Copilot wybierz plik promptu z `.github/prompts/` (np. `/flowkit-client-pt-prd-writer`).

**Materiały trzymaj w projekcie.** Agenci czytają tylko katalog, w którym ich uruchomiono. Wygodny układ:

```text
projekt/
├── materialy/        # źródła: brief, notatki, eksporty Jira/Confluence, transkrypcje, logi
├── szablony/         # szablon klienta (.docx/.dotx/.md)
├── wynik/            # tu proś o zapis dokumentów
├── flowkit-project.md  # opcjonalnie: stałe zasady projektu (wzór: docs/flowkit-project.template.md)
└── agent-context/      # tworzy FlowKit, poza gitem: pliki zadań, skrypty pomocnicze, pamięć projektu
```

Materiały spoza projektu skopiuj do `materialy/` albo dopisz ich katalog do zmiennej `FLOWKIT_EXTRA_PATHS`
przed uruchomieniem sesji. Stan środowiska sprawdzisz poleceniem `/flowkit:doctor` (wtyczka Claude Code), promptem `/flowkit-doctor` (VS Code) albo:

```bash
python ~/.claude/flowkit/runtime/flowkit_doctor.py
```

Doctor pokazuje instalację i wersje, plik zgód, dziennik audytu i biblioteki FlowKit. Sprawdza też, czy środowisko
projektu (`.venv` i `node_modules` w bieżącym katalogu) ma wszystkie biblioteki z `requirements*.txt`,
`pyproject.toml` i `package.json` w zgodnych wersjach. W katalogu `agent-context/` projektu sprawdza, czy git go
pomija i czy w plikach zadań, pamięci projektu i skryptach pomocniczych nie zostały sekrety (tokeny, hasła,
klucze). Podaje plik, linię i typ, nigdy samą wartość. Gdy git nie pomija `agent-context/`, dopisz linię
`agent-context/` do `.gitignore` projektu albo, tylko u siebie, do `.git/info/exclude`. Każdy problem ma podpowiedź „→”. Pusty plik zgód (`~/.flowkit/allow.json`) utworzysz poleceniem
`python ~/.claude/flowkit/runtime/flowkit_doctor.py init`; polecenia, które agenci mają wykonywać sami, dopisujesz
do niego ręcznie.

**Chcesz najpierw zobaczyć, co agent zmieni?** Uruchom sesję z `FLOWKIT_READONLY=1`. Agent może pokazać plan zmian.
Executor dopuszcza kontrolę różnic przez `check_document_changes.py`, ale blokuje `review_client.py`,
bo nawet pierwszy etap recenzji zapisuje arkusz. Aby otrzymać pliki, użyj sesji z prawem zapisu.

---

## 2. Budowa dobrego polecenia

Optymalne polecenie odpowiada na sześć pytań. Każde, którego nie ma, skill zada sam (najwyżej kilka pytań
blokujących) albo zapisze lukę jako `OPEN-NNN`.

| Element | Przykład | Po co |
|---|---|---|
| **Co** | „Przygotuj PT dla zmiany eksportu faktur” | wybór skilla i zakresu |
| **Źródła** | „Źródła: `materialy/brief.docx`, `materialy/jira-PROJ-142.md`, kod w `src/billing/`” | tylko z nich powstaje treść |
| **Źródło nadrzędne** | „Przy sprzecznościach wygrywa `brief.docx`” | rozstrzyganie sprzeczności bez zgadywania |
| **Wykluczenia** | „Nie cytuj `notatki-wewnetrzne.md`” | ochrona danych poufnych |
| **Wynik** | „Word w szablonie `szablony/klient.dotx`, wersja dla klienta, zapis do `wynik/`” | format, odbiorca i miejsce zapisu |
| **Tryb pracy** | `AUTO:` (bez pytań), `DRY:` (najpierw plan), `STRICT:` (produkcja) | ile decyzji podejmujesz sam |

Wzór do skopiowania:

```text
<CO zrobić>.
Źródła: <pliki i katalogi>. Źródło nadrzędne przy sprzecznościach: <plik>. Nie używaj: <pliki>.
Wynik: <format, szablon, odbiorca, ścieżka zapisu>.
<Dodatkowe ograniczenia: termin, język, profil stylu, długość>.
```

Czego **nie** pisać: „uzupełnij brakujące sekcje typowymi treściami”, „wymyśl przykładowe wymagania”. FlowKit
celowo tego nie zrobi - brak źródła daje `DO POTWIERDZENIA` i `OPEN-NNN`, a nie treść.

---

## 3. Od pomysłu do dokumentu: `flowkit-requirements-workshop`

**Kiedy:** masz pomysł, problem albo luźną koncepcję, nie masz kompletnych materiałów i chcesz przejść przez
wymagania z prowadzeniem - od koncepcji, przez część biznesową i techniczną, aż do docelowego dokumentu PT/PRD.
Warsztat jest **zawsze interaktywny**: nic nie jest przyjmowane bez Twojej odpowiedzi, a `AUTO:` jest tu wyłączone.

**Minimalne polecenie:**

```text
WARSZTAT: mam pomysł na aplikację do obsługi zwrotów w sklepie stacjonarnym.
```

**Optymalne polecenie:**

```text
WARSZTAT: projekt „Zwroty w sklepie stacjonarnym”, skrót zwroty. Zmiana istniejącej aplikacji POS (repozytorium: src/pos/).
Materiały: materialy/pomysl-zwroty.md, wynik/recap-2026-11-15-ZWROTY-wewnetrzne.md. Nadrzędny: pomysl-zwroty.md.
Ja decyduję o biznesie, o technice — Tomasz Zieliński (architekt). Głębokość: pełna.
Dokument docelowy: PT dla klienta w szablonie szablony/PT-klient.dotx, zapis do wynik/.
```

**Jak przebiega:**

| Faza | Co ustalacie | Bramka |
|---|---|---|
| Start | projekt, materiały, kto decyduje, głębokość (szybka / pełna) | utworzony plik `warsztat/zwroty-warsztat.md` |
| 0. Koncepcja | problem, cel, dla kogo, miara sukcesu, ograniczenia | wizja w 3-5 zdaniach |
| 1. Zakres | MVP / później / poza zakresem | tabela zakresu |
| 2. Biznes | role, procesy, reguły, user stories z kryteriami Given-When-Then | rejestr wymagań biznesowych |
| 3. Technika | komponenty, integracje, dane, wymagania niefunkcjonalne, wdrożenie | rejestr wymagań technicznych |
| 4. Ryzyka i plan | ryzyka, otwarte kwestie z właścicielami, plan testów, DoD | pokrycie i lista OPEN |
| 5. Dokument | szablon, tryb, generowanie PT/PRD, audyt `DOC-AUDIT:`, poprawki | Twoja akceptacja wersji docelowej |

**Jak odpowiadać:** każda runda to najwyżej 5 pytań z wariantami. Wystarczy krótko: „14c, 15 nie wiem - zna to
Marta z finansów, 16d”. „Nie wiem” jest w porządku - staje się `OPEN-NNN` z osobą, która zna odpowiedź.
Rekomendacje agenta (`REC-NNN`) są tylko propozycją; decyzją (`DEC-NNN`) stają się po Twojej zgodzie.
Na końcu fazy dostajesz podsumowanie i odpowiadasz: **zatwierdzam / poprawiam / wróćmy do fazy N**.

**Przerwa i powrót:** stan jest w pliku warsztatu. Następnego dnia napisz `WARSZTAT: wznów warsztat zwroty` -
agent pokaże, gdzie skończyliście, i zacznie od pierwszej niezatwierdzonej fazy.

**Wynik:** plik warsztatu i dokument PT/PRD. Plik warsztatu to rejestr odpowiedzi, decyzji, wymagań, ryzyk
i otwartych kwestii z pochodzeniem każdej pozycji. Dokument przygotowuje `flowkit-client-pt-prd-writer`, a plik
warsztatu jest dla niego źródłem nadrzędnym. Wersje: robocza, dla klienta albo końcowa bez dopisków (końcowa
dopiero bez otwartych kwestii).

---

## 4. PT/PRD dla klienta: `flowkit-client-pt-prd-writer`

**Kiedy:** projekt techniczny, PRD, specyfikacja zmiany, change request, analiza wpływu.

**Minimalne polecenie:**

```text
Przygotuj dokument PT na podstawie materiałów z folderu materialy/.
```

**Optymalne polecenie:**

```text
Przygotuj dokument PT dla zmiany „Eksport faktur do KSeF”.
Źródła: materialy/brief-ksef.docx, materialy/jira-PROJ-142.md, materialy/spotkanie-2026-11-15.vtt,
kod w src/billing/ i schemat bazy materialy/schema.sql.
Źródło nadrzędne przy sprzecznościach: brief-ksef.docx. Nie cytuj materialy/notatki-wewnetrzne.md.
Szablon: szablony/PT-klient.dotx. Wynik: wersja dla klienta, zapis do wynik/PT-KSeF.docx.
Wariant pełny, z diagramem przepływu i sekwencji integracji.
```

**Wybór wersji dokumentu**

| Polecenie | Wynik |
|---|---|
| Bez wskazania trybu lub „wersja dla klienta” | Domyślnie czysta treść, ewentualne założenia i kwestie na końcu. Źródła w osobnym rejestrze. |
| „Wersja robocza dla zespołu” | Oznaczenia `SRC-NNN`, `ASSUMPTION-NNN` i `OPEN-NNN` w treści. |
| „Wersja końcowa bez dopisków” | Dokument w szablonie, bez sekcji wątpliwości. Istotne luki i konflikty trzeba rozstrzygnąć przed wydaniem. |

**Przebieg i wynik:**

1. Skill pyta jednym blokiem o źródła (jeśli ich nie podałeś), źródło nadrzędne i wykluczenia.
2. Przed pisaniem pokazuje, jak rozumie zmianę, wariant (skrócony 1-3 strony albo pełny), plan sekcji i diagramów
   oraz pytania. **Tu poprawiasz zakres** - to najtańszy moment.
3. Z szablonu Word (`.docx` lub `.dotx`) powstaje `.docx`. Bez szablonu wskaż format, np. Word albo Markdown.
4. Pod wynikiem: lista luk pokrycia (wymagania bez testów), przyjęte założenia i - po orkiestratorze - wynik
   niezależnego audytu `DOC-AUDIT:` (źródła, sprzeczności `CONTRADICTION-NNN`, styl).

**Decyzje i tryb AUTO**

Skill może zaproponować rozwiązanie, np. rozliczenie miesięczne. W rejestrze zapisuje propozycję jako
`PROPOSED`. Dopiero wyraźna akceptacja punktu lub wersji z odpowiednią klauzulą daje `APPROVED`.
Polecenie `AUTO: Przygotuj PT bez pytań` nie zatwierdza propozycji. W odpowiedzi otrzymasz rejestr decyzji.
Każda kwestia ma założenie, więc klient może zaakceptować dokument w całości. Przy sprzecznych ustaleniach lub
braku bezpiecznego wariantu założenie brzmi: „Zamawiający wskaże termin przed startem prac”. Skill nie wybiera za klienta.
Możesz zrezygnować z założenia dla kwestii. Wtedy klauzula wyłącza ją z akceptacji, a kontrola wymaga `--no-assumptions`.
Zobacz [zasady decyzji](../skills/flowkit-client-pt-prd-writer/references/decision-policy.md).

**Aktualizacja istniejącej wersji (UPDATE)**

```text
Zaktualizuj wynik/PT-1.0.docx na podstawie materialy/decyzje.md i rejestru wynik/rejestr.md.
Przed edycją pokaż wpływ na wymagania, testy i diagramy. Zapisz kopię, zachowaj numerację.
```

Wskaż, czy stary dokument jest bazą do edycji, czy tylko wzorem. Przy aktualizacji skill zapisuje plan
przed edycją i porównuje kopię z bazą. Sprawdź każdą różnicę przed wpisaniem jej do planu JSON.
Word może zmienić także metadane. Wynik `PASS` potwierdza zgodność różnic z listą po recenzji.
[Procedura UPDATE](../skills/flowkit-client-pt-prd-writer/references/document-update.md) opisuje format planu.

**Audyt przed wysłaniem (REVIEW CLIENT)**

```text
Przejrzyj wynik/PT-1.0.docx pod kątem akceptacji przez klienta. Użyj wynik/rejestr.md i źródeł z materialy/.
Porównaj każdy warunek odbioru z testem. Zaznacz uwagi w kopii Worda. Oddziel pytania od raportu wewnętrznego.
```

1. Skill tworzy `ocena.json` dla konkretnej wersji DOCX lub MD. Recenzent porównuje FR, NFR i założenia
   z rzeczywistymi scenariuszami. Przykładowo brak sieci nie sprawdza, co nastąpi po opóźnionej odpowiedzi.
2. Recenzent uzasadnia każdy wynik. `OK` oznacza zgodność, `GAP` lukę w teście, `CONFLICT` sprzeczność,
   a `OPEN` brak danych lub decyzji. Zmiana pliku bazowego wymaga nowego arkusza.
3. Skill zapisuje w nowym katalogu wewnętrzny `raport.md`, osobne `pytania.md` oraz dla DOCX
   `recenzja.docx` z komentarzami. Komentarze wymagają `python-docx` w wersji co najmniej 1.2.
   Przejrzyj pytania przed wysłaniem. Raport i komentarze zostają u zespołu.
4. Sprawdź język, rysunki, strony Worda i treść źródeł. Niezależny audyt `DOC-AUDIT:` wykonuje
   agent weryfikujący. [Procedura REVIEW CLIENT](../skills/flowkit-client-pt-prd-writer/references/review-client.md)
   podaje polecenia i format arkusza.

**Jak interpretować wynik kontroli**

| Skrypt | Kod 0 | Kod 4 |
|---|---|---|
| `check_document_changes.py` | Różnice odpowiadają planowi. | Podgląd różnic bez planu. |
| `check_pt_quality.py` | Brak błędów blokujących. Przeczytaj ostrzeżenia. | `INCOMPLETE` oznacza niepełną kontrolę, np. brak rejestru w wersji klienta. |
| `review_client.py` | Utworzono arkusz lub raport do końcowej weryfikacji. | Raport powstał, ale akceptację trzeba wstrzymać. |

W kontroli jakości kod 1 oznacza błąd, również gdy obok niego występuje `INCOMPLETE`.
W recenzji kod 1 sygnalizuje problem z wykonaniem lub arkuszem. `check_client_version.py` kontroluje
formę dokumentu. Starsze rejestry mogą zawierać grupy wymagań, np. `FR-001..006`. Taki wpis wymaga
[sprawdzenia każdego wymagania](../skills/flowkit-client-pt-prd-writer/references/source-check.md).

**Dokument wrócił z recenzji z komentarzami:** podaj plik `.docx` i źródła, np. „Dokument wrócił z komentarzami:
wynik/pt-recenzja.docx. Oceń każdy komentarz i przygotuj poprawkę albo wyjaśnienie”. Skill pokazuje tabelę: komentarz,
ocena, dowód i propozycja. Po Twojej akceptacji zapisuje kopię dokumentu. Poprawki są w niej śledzonymi zmianami,
a odpowiedzi trafiają do wątków komentarzy. Decyzje o zakresie, koszcie i terminie zostają po Twojej stronie. Nowych
wierszy tabeli i rysunków skill nie doda w ten sposób: wskaże, co poprawić ręcznie.

Jeśli po dwóch rundach nadal są błędy, skill zatrzyma się i poprosi o decyzję przed kolejną rundą.

**Makieta ekranu przy zmianie w interfejsie** (np. nowe pole): dołącz zrzut obecnego ekranu i, jeśli wiesz,
zaznacz na nim miejsce zmiany.

```text
Przygotuj PT dla zmiany „Numer zamówienia na fakturze”. Źródła: materialy/zgloszenie-ZM-210.md
i zrzut materialy/faktura-edycja.png (czerwona ramka: miejsce nowego pola). Dodaj makietę ekranu.
```

Skill rysuje szkic fragmentu ekranu: etykiety ze zrzutu, nowe pole wyróżnione i podpisane numerem wymagania
(„Nowe · FR-003”). Gdy miejsca nie zaznaczysz ani nie opiszesz („pod polem Kontrahent”), skill może je
zaproponować: rysunek ma wtedy dopisek „Propozycja układu do akceptacji”, a w wersji dla klienta pojawia się
prośba o potwierdzenie.

Ze zrzutu w PNG skill najpierw robi makietę bazową zgodną z aplikacją, a potem dodaje na niej zmianę. Nową kolumnę
wstawia między istniejące, np. „Dodaj kolumnę Termin płatności za kolumną Kontrahent”. Zrzut zapisz jako plik PNG
w projekcie: obrazu wklejonego tylko do rozmowy silnik nie odczyta. Kolory, wielkość pisma i zaokrąglenia nowych pól
skill odczytuje z tego zrzutu. Gdy brakuje miejsca, rozsuwa ekran zamiast zasłaniać pola. Zmiany mają numery,
a legenda pod ekranem podaje wymaganie.

**Bez zrzutu** skill pyta, czy narysować szkic z kodu widoku (np. layout Android, komponent strony). Szkic ma
na rysunku i w podpisie dopisek „Szkic na podstawie kodu ekranu”, bo nie pokazuje rzeczywistego wyglądu. Grafiki
aplikacji (logo, ikony, flagi) skill bierze z repozytorium. Gdy nie ma ani zrzutu, ani kodu widoku, makiety nie ma,
a brak trafia do kwestii otwartych. Na starcie pracy skill pyta, jakie zrzuty i grafiki możesz dać.

**Aplikacja mobilna:** szkic z kodu rysuje ekran w obudowie telefonu, z kolorami, ikonami i podpowiedziami w polach
z kodu aplikacji (`screen.device: mobile`).

**Poprawka makiety:** napisz, co zmienić, np. „Popraw makietę D-01: przycisk Zapisz pod polem Kontrahent”. Skill zmienia
model `D-01-screen-mockup.yaml`, generuje rysunek od nowa i pokazuje listę różnic względem poprzedniej wersji. Nie przerabia obrazu, więc zachowaj folder z modelami.

**Dokument Word bez szablonu:** dostaje stronę tytułową z metryczki, spis treści i numery stron
(`md-to-docx --title-page`). Przed eksportem do PDF otwórz plik w Wordzie, odśwież spis treści i sprawdź numery stron.
Jeżeli zamiast spisu widzisz instrukcję, zaznacz pole spisu i naciśnij F9.
Z szablonem klienta strona tytułowa, nagłówek i stopka pochodzą z szablonu i zostają bez zmian. Gdy chcesz same style szablonu, bez jego strony tytułowej,
poproś o to wprost (`--styles-only`).

---

## 5. Podsumowanie spotkania: `flowkit-client-meeting-recap`

**Kiedy:** transkrypcja (`.vtt` z Teams/Zoom/Meet, `.docx`, `.txt`) lub notatki → notatka i mail do klienta.

**Minimalne polecenie:**

```text
Podsumuj spotkanie z pliku materialy/spotkanie.vtt i przygotuj mail do klienta.
```

**Optymalne polecenie:**

```text
Podsumuj spotkanie z materialy/2026-11-15-ksef.vtt (spotkanie z 15.11.2026, projekt KSEF).
Po stronie klienta: Anna Nowak, Piotr Wiśniewski. Nasz zespół: Jan Kowalski, Ewa Lis.
Ton maila: semi-formalny („Dzień dobry Anno”). Okno na korekty: 72 godziny.
Wzór maila: szablony/mail-podsumowanie.md. Zapisz wynik w wynik/.
```

Podanie **daty spotkania** pozwala zamienić „do środy” na datę. Podanie **ról uczestników** zapobiega wpisom
`DO POTWIERDZENIA` w polu „Klient / Nasz zespół”.

**Wynik - zawsze dwa osobne pliki:**

| Plik | Dla kogo | Zawartość |
|---|---|---|
| `recap-2026-11-15-KSEF-wewnetrzne.md` | zespół | radar ryzyk: nastroje, scope creep, blokady - każdy wpis z cytatem i znacznikiem czasu |
| `recap-2026-11-15-KSEF-klient.md` | klient | decyzje, zadania z właścicielem tylko z dowodem, terminy, prośba o korekty w oknie |

Hasła, tokeny, PESEL i podobne dane są zastępowane `[UKRYTO]` - pod wynikiem dostajesz ich liczbę.

**Wypróbuj na danych testowych:**

```text
Podsumuj spotkanie z tests/fixtures/transcripts/sample_meeting.vtt i przygotuj mail do klienta.
```

### Redakcja maila lub wiadomości: `flowkit-client-message-editor`

**Kiedy:** masz szkic maila lub wiadomości (Teams, Slack) do klienta i chcesz go poprawić przed wysłaniem.
Skill nie dodaje faktów: braki oznacza `[DO UZUPEŁNIENIA: …]`. Niczego nie wysyła.

| Tryb | Kiedy | Dostajesz |
|---|---|---|
| `ZWYKŁY` | zwykła korespondencja | krótką, uprzejmą wiadomość z jedną prośbą i terminem |
| `DUPOKRYTKA` | zmiana zakresu lub terminu, czekanie na klienta, decyzja wbrew rekomendacji, ustalenia ustne | potwierdzenie na piśmie: ponumerowane fakty z datami, decyzje i kto je podjął, zakres, ryzyka, zależności od klienta, prośba o potwierdzenie do daty |

```text
Popraw tego maila do klienta, tryb dupokrytka, odpowiedź potrzebna do 05.12:
<wklejony szkic>
```

Wynik: wersja do wysłania zapisana w pliku `mail-RRRR-MM-DD-[temat].md` (komunikator: `wiadomosc-…md`) i
pokazana w odpowiedzi, lista zmian, lista `[DO UZUPEŁNIENIA]` i uwagi tylko dla Ciebie (usunięte emocje,
uwagi wewnętrzne, ryzykowne zobowiązania). Bez podanego trybu skill sam go rozpozna i zapyta tylko wtedy, gdy
treść wskazuje na `DUPOKRYTKA`. Wiadomość na komunikator: dopisz „na Teams” albo „na Slacka”.

**Wypróbuj:** `Popraw tego maila (tests/fixtures/messages/draft_scope_change.txt) w trybie dupokrytka.`

### Dokumentacja rozwiązania i help: `flowkit-client-solution-docs-writer`

**Kiedy:** rozwiązanie już działa i potrzebujesz pomocy dla użytkownika końcowego (help, podręcznik, szybki
start, FAQ), instrukcji administratora albo dokumentacji technicznej. Różnica względem PT/PRD: opisujesz to,
co **jest w kodzie**, a nie planowaną zmianę.

Skill zaczyna od briefu w oknie pytań: **typ dokumentu**, **odbiorca** (rola i poziom wiedzy), **kod
rozwiązania** (repozytorium, moduł, wersja) i **szablon Word**. Potem pyta o zakres funkcji, zrzuty ekranu,
tryb wyniku i język, pokazuje plan dokumentu do akceptacji i dopiero wtedy pisze.

| Typ dokumentu | Odbiorca | Dostajesz |
|---|---|---|
| Pomoc / podręcznik | użytkownik biznesowy lub kluczowy | tematy-zadania krok po kroku, nazwy z interfejsu, komunikaty i co z nimi zrobić, bez języka kodu |
| Instrukcja administratora | dział IT klienta | wymagania, instalacja, ustawienia (bez sekretów), role, zadania cykliczne, logi |
| Dokumentacja techniczna | zespół developerski klienta | architektura, moduły, API, model danych, budowanie i testy |

**Polecenie optymalne:**

```text
Przygotuj help dla klienta sklepu (użytkownik biznesowy) do modułu zwrotów z kodu src/returns
(tag v2.4), w szablonie C:\szablony\pomoc.dotx, wersja dla klienta, ze znacznikami na zrzuty.
```

Wynik: `.docx` w stylach szablonu, wynik `check_user_docs.py`, lista pominiętych funkcji (inna rola, flaga,
nieukończone), kwestie do wyjaśnienia i lista brakujących zrzutów.

**Wypróbuj:** `Przygotuj pomoc dla klienta do modułu zwrotów z kodu tests/fixtures/app/returns, szablon zapasowy.`

---

## 6. Postmortem po incydencie: `flowkit-devops-incident-postmortem`

**Kiedy:** po awarii - logi, alerty, zapis rozmów z kanału incydentowego → raport blameless.

**Minimalne polecenie:**

```text
Przygotuj postmortem incydentu na podstawie logów z materialy/incydent/.
```

**Optymalne polecenie:**

```text
Przygotuj postmortem incydentu INC-2291 (brak płatności kartą, 14.11.2026).
Źródła: materialy/incydent/api-gateway.log, materialy/incydent/alerty-pagerduty.json,
materialy/incydent/kanal-incydent.txt (eksport Slack), materialy/incydent/status-page.md.
Wpływ znany z raportu biznesowego: materialy/incydent/wplyw.xlsx. SLA: 99,9% miesięcznie.
Szablon: szablony/postmortem.docx. Zapis: wynik/postmortem-INC-2291.docx.
```

**Wynik:** raport w szablonie (lub zapasowym). Zawiera klasyfikację SEV, oś czasu T0-T4 z TTD/TTR wyliczonymi ze
znaczników w logach i łańcuch przyczyn (Trigger, Amplifier, luki wykrycia i procesu, 5 Whys). Do tego komunikacja,
Status Page i działania naprawcze PREVENT/DETECT/MITIGATE z właścicielem i terminem. Język bez obwiniania osób; brakujące czasy
i wpływ są `DO POTWIERDZENIA`, a nie szacunkiem.

**Wypróbuj:** `Przygotuj postmortem na podstawie tests/fixtures/incident-scenarios/sample_incident.log.`

---

## 7. Przegląd SRE: `flowkit-devops-sre-review`

**Kiedy:** ocena gotowości produkcyjnej usługi: SLO, alerty, sondy, zasoby, skalowanie, backup, wdrażanie przez
GitOps (Argo CD, Flux) i koszt zasobów. (Do raportu po awarii
użyj postmortemu, a do pisania nowej konfiguracji - `DEVOPS:`.)

**Minimalne polecenie:**

```text
Zrób przegląd SRE usługi z katalogu k8s/.
```

**Optymalne polecenie:**

```text
Zrób przegląd SRE usługi payments-api przed wejściem na produkcję.
Źródła: k8s/payments/ (manifesty), charts/payments/ (Helm), monitoring/alerts/payments.yaml,
monitoring/dashboards/payments.json, docs/architektura.md.
Wymagania: SLA 99,9%, RPO 15 min, RTO 1 h (z umowy: materialy/umowa-sla.pdf, §4).
Skup się na alertach i backupie. Raport do wynik/sre-payments.md.
```

**Wynik:** zwięzły raport z ustaleniami `PASS`/`FAIL`/`UNKNOWN`/`NOT_RUN` i dowodem `plik:linia`, interpretacje
oddzielone od faktów, rekomendacje monitoringu z sygnałem, progiem, oknem i uzasadnieniem. Backup bez testu odtworzenia
nie dostaje `PASS`. Bez podanych wymagań SLA trafiają one do „Brak danych”.

**Wypróbuj:** `Zrób przegląd SRE manifestu tests/fixtures/k8s/bad-deployment.yaml.`

### Szybki audyt bezpieczeństwa repozytorium: `flowkit-devops-security-audit`

**Kiedy:** chcesz w kilka minut wiedzieć, jakie wersje są w repozytorium, co jest bez wsparcia (EOL), jakie
podatności zgłaszają narzędzia i co zaktualizować najpierw. Skill pracuje sam i pyta tylko wtedy, gdy nie ma
dostępu do repozytorium. (Testy działającej aplikacji według OWASP: `QA:`; niezawodność: przegląd SRE.)

**Minimalne polecenie:**

```text
Zrób szybki audyt repozytorium.
```

**Optymalne polecenie:**

```text
Zrób szybki audyt bezpieczeństwa repozytorium services/payments-api.
Interesują mnie głównie zależności produkcyjne i obrazy Docker. Raport do agent-context/.
```

**Co się dzieje:**

1. Skrypt `inventory_versions.py` (tylko odczyt, bez sieci) zbiera wersje z `package.json` i plików lock,
   `requirements*.txt`, `pyproject.toml`, `poetry.lock`, `*.csproj`, `packages.lock.json`, `pom.xml`,
   `build.gradle`, `go.mod`, `Gemfile.lock`, `composer.lock`, `Dockerfile`, workflow GitHub Actions, Terraform i Helm.
2. Polecenia wersji (`node --version`, `dotnet --list-sdks`, `java -version`…) pokazują zainstalowane narzędzia.
   Wsparcie ocenia tabela EOL w skillu, z datą stanu.
3. Skrypt `osv_check.py` sprawdza w bazie OSV.dev biblioteki bezpośrednie i przechodnie: przypięte wersje
   z manifestów, wszystkie pakiety z plików lock i pakiety zainstalowane w `.venv` lub `node_modules`. Nie
   wymaga instalowania narzędzi. Podatności tylko z lokalnego środowiska i rozjazdy wersji względem
   repozytorium są pokazane osobno.
4. Gdy masz zainstalowane `npm audit`, `pip-audit`, `dotnet list package --vulnerable`, `osv-scanner` lub
   `trivy fs`, skill uruchamia je dodatkowo. Brak narzędzia to `NOT_RUN`. Skill niczego nie instaluje i nie
   wpisuje CVE z pamięci.
5. Skrypt `agent_config_check.py` (tylko odczyt, bez sieci) sprawdza konfigurację agentów AI w repozytorium:
   `.claude/settings*.json`, `.mcp.json`, `CLAUDE.md`, `AGENTS.md`, agentów i polecenia z `.claude/`. Zgłasza
   zgody na dowolne polecenia, tryb `bypassPermissions`, serwery MCP bez przypiętej wersji, hooki wysyłające dane,
   sekrety wpisane wprost i ukryte znaki Unicode. Sekret podaje jako plik i linię, bez wartości.
6. Naprawy dostają priorytet `P1`/`P2`/`P3`, wersję docelową i ryzyko łamiących zmian.

**Wynik:** raport Markdown (domyślnie `agent-context/AUDYT_BEZP_<repo>_<data>.md`) i jego czytelna wersja HTML
obok (`render_report.py`): podsumowanie z liczbami, tabela wersji, tabela podatności, konfiguracja agentów AI,
lista napraw i lista tego, czego nie sprawdzono. HTML to jeden plik bez zasobów z sieci, z filtrem i sortowaniem tabel.

**Repozytorium spoza katalogu roboczego:** executor czyta tylko katalog roboczy. Uruchom sesję w audytowanym
repozytorium albo dopisz jego ścieżkę do zmiennej `FLOWKIT_EXTRA_PATHS` przed startem sesji:

```powershell
$env:FLOWKIT_EXTRA_PATHS = "F:\Repo\sklep"
```

`osv_check.py` i narzędzia audytu wysyłają do publicznych baz podatności nazwy i wersje pakietów (bez kodu
źródłowego). Pozostałe kroki audytu działają bez sieci. Listę pakietów, które `osv_check.py` by wysłał, zobaczysz
bez wysyłania: `osv_check.py --dry-run`.

**Wywołanie ze ścieżkami:** podaj repozytorium, a skill zapyta tylko, gdzie zapisać raport. Gdy podasz też
katalog raportu, audyt przejdzie bez pytań:

```text
/flowkit:flowkit-devops-security-audit F:\Repo\sklep
/flowkit:flowkit-devops-security-audit F:\Repo\sklep F:\Raporty
```

W VS Code to samo robi prompt `/flowkit-devops-security-audit F:\Repo\sklep`. Repozytorium i katalog raportu
spoza katalogu roboczego dopisz przed sesją do `FLOWKIT_EXTRA_PATHS`.

**Wypróbuj:** `Zrób szybki audyt repozytorium tests/fixtures/security-audit-repo.`

---

## 8. SQL i poprawa danych: `flowkit-sql-data-assistant`

**Kiedy:** zestawienie, sprawdzenie danych ze zgłoszenia, skrypt poprawy. Skill **nigdy nie łączy się z bazą** -
przygotowuje skrypt i instrukcję dla osoby, która go uruchomi.

**Minimalne polecenie:**

```text
SQL: przygotuj zapytanie, które pokaże zamówienia bez faktury.
```

**Optymalne polecenie:**

```text
SQL: zgłoszenie SD-4471, PostgreSQL 15, środowisko produkcyjne.
Schemat: materialy/schema.sql (tabele orders, invoices).
Problem: zamówienia ze statusem PAID z 10–12.11.2026 nie mają faktury.
Tryb: DATA_REPAIR — najpierw zapytanie diagnostyczne, potem skrypt ustawiający status INVOICE_PENDING.
Oczekiwana liczba rekordów: 37 (z raportu w zgłoszeniu). Skrypt uruchomi tester — potrzebna prosta instrukcja.
```

| Tryb | Dostajesz |
|---|---|
| `READ_ONLY` | `SELECT` z limitem lub agregacją |
| `ANALYTICS_REPORT` | karta raportu, słownik miar, zapytanie z CTE i funkcjami okna, instrukcja czytania wyniku i zapytanie kontrolne |
| `DATA_INVESTIGATION` | zapytania diagnostyczne: liczba rekordów, przykładowe ID, opis zakresu |
| `DATA_REPAIR` | najpierw diagnoza, potem skrypt w transakcji: kontrola liczby rekordów (przerwanie przy rozbieżności), zachowanie poprzednich wartości, domyślne `ROLLBACK`, skrypt odtworzenia |

Podanie **typu bazy** i **oczekiwanej liczby rekordów** to dwie najważniejsze informacje - bez nich skill zapyta.
Nieznane triggery i klucze obce są wypisywane jako niewiadome.

### Zestawienia analityczne i raportowe (`ANALYTICS_REPORT`)

Tryb włącza się, gdy określisz potrzebę analityczną: miary, podział, okres, porównanie okresów, ranking, udział,
kohorty albo tabelę przestawną. Skill najpierw ustala **kartę raportu** (definicje miar, okres, granulacja, data
biznesowa i strefa czasowa, wykluczenia), a brakujące definicje pokazuje jako `ZAŁOŻENIE`.

```text
SQL: PostgreSQL 16, schemat materialy/schema.sql. ANALYTICS_REPORT.
Miara: sprzedaż netto = suma ilosc * cena_netto z pozycji, bez zamówień ANULOWANE.
Okres: 2026, miesięcznie, strefa Europe/Warsaw. Podział: region.
Potrzebuję: zmiana m/m, udział regionu w miesiącu, top 3 kategorie w regionie. Odbiorca: zarząd, eksport do arkusza.
```

Dostajesz: kartę raportu, słownik miar, skrypt (CTE, funkcje okna, kalendarz z pustymi okresami, `NULLIF` przy
dzieleniu), opis kolumn wyniku, zapytanie kontrolne zgodności sum oraz uwagi o wydajności. Skill nie tworzy
widoków ani tabel raportowych.

**Wypróbuj:** `SQL: SQL Server, schemat tests/fixtures/sql/sample_schema.sql. Policz klientów w tabeli sprzedaz.klient według statusu (READ_ONLY).`

**Wypróbuj raport:** `SQL: schemat tests/fixtures/sql/sample_sales_schema.sql. Raport sprzedaży netto miesięcznie za 2026 według regionu z porównaniem m/m (ANALYTICS_REPORT).`

### Dane osobowe: anonimizacja i przywracanie: `flowkit-pii-guard`

**Kiedy:** gdy chcesz, żeby model nie widział danych klientów, pacjentów lub pracowników (eksport z bazy,
zgłoszenie z PESEL, transkrypcja, korespondencja). Model widzi wtedy tylko pseudonimy `PII_TYP_NNN`, a prawdziwe
dane wracają lokalnie do gotowego pliku.

**Anonimizacja jest na żądanie.** Agent używa jej tylko, gdy piszesz `PII:` (albo „zanonimizuj”, „RODO”) lub gdy
materiał leży w `dane-wrazliwe/`. Zwykłe zapytania SQL, sprawdzanie danych i zestawienia robi na materiale, który
mu dajesz: nie prosi o przeniesienie plików do strefy i nie proponuje anonimizacji.

**Przygotowanie (raz):** surowe pliki połóż w `dane-wrazliwe/` w projekcie. Nazwy firm i osób, których silnik
może nie rozpoznać, wpisz do `dane-wrazliwe/_slownik.txt` (wiersz `ORGANIZACJA: ACME`). Dla rozpoznawania
imion w wolnym tekście zainstaluj Presidio:

```powershell
pip install presidio-analyzer spacy
```

```powershell
python -m spacy download pl_core_news_lg
```

**Minimalne polecenie:**

```text
PII: zanonimizuj dane-wrazliwe/ i przygotuj podsumowanie reklamacji.
```

**Optymalne polecenie (SQL z prawdziwymi danymi):**

```text
PII: SQL: zgłoszenie SD-4471, PostgreSQL 15. Eksport klientów: dane-wrazliwe/klienci.csv,
zgłoszenie: dane-wrazliwe/SD-4471.txt. Tryb DATA_REPAIR: zmień e-mail klienta ze zgłoszenia.
Na końcu podstaw prawdziwe dane w skrypcie (pii-restore).
```

**Optymalne polecenie (mail):**

```text
PII: na podstawie dane-wrazliwe/reklamacja.docx przygotuj odpowiedź do klienta (ZWYKŁY, EMAIL)
i zapisz wersję z prawdziwymi danymi.
```

| Krok | Polecenie executora | Co widzi model |
|---|---|---|
| Stan | `pii-status` | tryb, strefa, liczby pseudonimów, czy działa Presidio |
| Anonimizacja | `pii-anonymize dane-wrazliwe [--add LOKALIZACJA,ORGANIZACJA]` | ścieżki kopii i liczby wykrytych danych |
| Ryzyko resztkowe | `pii-scan dane-anon/<plik>` | numery wierszy i typy, bez wartości |
| Prawdziwe dane | `pii-restore <plik.sql\|.md\|.docx\|.csv>` | liczba podstawień i nieznane pseudonimy; wynik w `dane-wrazliwe/_przywrocone/` |

**Tryb `off`:** gdy zadanie dotyczy samych wartości (literówki w nazwiskach, duplikaty po pisowni), uruchom
sesję z wyłączoną ochroną strefy, a po pracy wróć do domyślnego trybu:

```powershell
$env:FLOWKIT_PII = "off"
```

```powershell
Remove-Item Env:FLOWKIT_PII
```

Sejf pseudonimów pozostaje zablokowany także w trybie `off`, a dziennik audytu oznacza każde polecenie.

**Tryb `disabled`:** gdy w projekcie nie chcesz korzystać z ochrony danych osobowych (np. dane testowe albo
projekt bez danych osób), wyłącz ją całkowicie. Agenci nie anonimizują materiałów, nie proponują
`flowkit-pii-guard`, strefa nie jest blokowana, a polecenia `pii-anonymize`, `pii-restore` i `pii-scan` są
odrzucane:

```powershell
$env:FLOWKIT_PII = "disabled"
```

#### Jak wyłączyć ochronę danych osobowych

Masz trzy sposoby. Wybierz jeden:

1. **Na jedną sesję:** ustaw zmienną w terminalu, a potem uruchom w nim agenta (`claude` albo VS Code):

   ```powershell
   $env:FLOWKIT_PII = "disabled"
   ```

   W bash: `export FLOWKIT_PII=disabled`.

2. **Na stałe, we wszystkich projektach i narzędziach (Claude Code, VS Code):** dopisz klucz `"pii"` w pliku
   zgód `~/.flowkit/allow.json` (inna ścieżka: `FLOWKIT_ALLOW_FILE`). Gdy pliku nie masz, utwórz go poleceniem
   `python runtime/flowkit_doctor.py init` (wpisuje `"pii": "strict"`), a potem zmień wartość:

   ```json
   {
     "commands": { "*": [] },
     "pii": "disabled"
   }
   ```

   Dozwolone wartości: `strict` (domyślna), `off` i `disabled`. Agenci nie mogą zmieniać tego pliku. Wzór:
   [`allow.example.json`](allow.example.json), schemat: [`allow.schema.json`](allow.schema.json).

3. **Na stałe w Claude Code:** dla wszystkich sesji wpisz zmienną w `~/.claude/settings.json`, a dla jednego
   projektu w `.claude/settings.json` tego projektu:

   ```json
   { "env": { "FLOWKIT_PII": "disabled" } }
   ```

Zmienna `FLOWKIT_PII` ma pierwszeństwo przed kluczem `"pii"` w pliku zgód. Dzięki temu przy `"pii": "disabled"`
możesz w jednej sesji przywrócić ochronę: `$env:FLOWKIT_PII = "strict"`.

**Sprawdzenie:** uruchom `pii-status` albo `doctor`. Pokazują tryb i jego źródło (zmienna, plik zgód albo
wartość domyślna). Dziennik audytu oznacza polecenia `"pii_mode": "disabled"`.

**Ponowne włączenie:** usuń zmienną (`Remove-Item Env:FLOWKIT_PII`) albo ustaw `"pii": "strict"` w pliku zgód
(możesz też usunąć ten klucz).

### Python i środowisko wirtualne projektu

Executor uruchamia `python`, `python -m pytest`, `pytest` i inne narzędzia w środowisku wirtualnym projektu,
nawet gdy agent wywołuje go globalnym Pythonem. Kolejność wyszukiwania:

1. `FLOWKIT_PYTHON`: ścieżka do interpretera albo katalogu środowiska (ustawiasz sam, np. dla Poetry poza projektem),
2. aktywne środowisko: `VIRTUAL_ENV` albo `CONDA_PREFIX`,
3. katalogi `.venv`, `venv`, `env`, `.env` (z plikiem `pyvenv.cfg`) w katalogu roboczym i wyżej, do korzenia repozytorium.

Executor dodaje katalog programów środowiska na początek `PATH` i ustawia `VIRTUAL_ENV`, jak po aktywacji.
Skrypty skilli i narzędzia FlowKit (`md-to-docx`, `pii-*`) działają dalej w Pythonie FlowKit. Wykryty interpreter
pokazują `help` i `doctor`:

```powershell
$env:FLOWKIT_PYTHON = "C:\sciezka\do\projektu\.venv"
```

#### Przygotowanie środowiska (`env-setup`, opcjonalne)

Gdy projekt nie ma środowiska albo brakuje bibliotek, użyj `env-setup`. Polecenie ma dwa kroki:

1. bez `--confirm` pokazuje plan (`PLAN env-setup (id: ...)`) i niczego nie uruchamia,
2. po Twojej zgodzie to samo polecenie z `--confirm <id>` wykonuje plan krok po kroku.

Opcje:

- `--project`: tworzy `.venv` (albo używa wykrytego środowiska) i instaluje zależności projektu z
  `requirements.txt`, `requirements-dev.txt`, `requirements-test.txt` albo z `pyproject.toml`,
- `--dir NAZWA`: inna nazwa katalogu środowiska niż `.venv`,
- `--flowkit docs|pii|all`: biblioteki FlowKit (DOCX, YAML, PDF; Presidio i model spaCy) w Pythonie FlowKit.

Nowe środowisko trafia do `.git/info/exclude`, więc nie pojawi się w zmianach. Identyfikator planu zmienia się,
gdy zmieni się plan, więc zgoda dotyczy dokładnie pokazanych poleceń. To jedyne polecenie executora, które
korzysta z sieci (indeks pakietów). W trybie `FLOWKIT_READONLY` działa tylko podgląd planu.

```powershell
python runtime/flowkit_exec.py --role orchestrator -- env-setup --project --flowkit docs
```

**Wypróbuj:** skopiuj `tests/fixtures/pii/zgloszenie.txt` do `dane-wrazliwe/` i napisz
`PII: przygotuj UPDATE zmieniający e-mail klienta ze zgłoszenia (PostgreSQL), z prawdziwymi danymi na końcu.`

---

## 9. Agenci i prefiksy orkiestratora

Prefiks wpisujesz na początku polecenia; można je łączyć (`AUTO: BA: ...`, `SPEC: PLAN: ...`). Prefiksy polskie i angielskie
są równoważne: `WARSZTAT:` = `WORKSHOP:`, `PRZEPYTAJ:` = `GRILL:`, `WZNÓW:` = `RESUME:`.

| Cel | Polecenie | Wynik |
|---|---|---|
| Od pomysłu do dokumentu, krok po kroku | `WARSZTAT: mam pomysł na moduł rezerwacji sal; dokument docelowy: PT dla klienta.` | rundy pytań z wariantami, bramki faz do zatwierdzenia, plik warsztatu, na końcu PT/PRD (bez trybu AUTO) |
| Wymagania, procesy, backlog, przypadki testowe | `BA: przygotuj backlog z przypadkami testowymi Given-When-Then z materialy/wymagania.docx. Źródło nadrzędne: wymagania.docx.` | tabela wymagań, konflikty, luki, pytania do klienta, rodzaj każdego stwierdzenia (fakt / interpretacja / założenie) |
| User stories przed implementacją | `SPEC: PLAN: dodaj eksport CSV raportu sprzedaży (src/reports/).` | `US-N` + `AC-N`, potem plan iteracji odwołujący się do nich |
| Testy UI i audyt bezpieczeństwa aplikacji | `QA: sprawdź formularz rejestracji (src/web/register/) — scenariusze manualne i audyt OWASP.` | scenariusze testów frontu + ustalenia OWASP z `plik:linia` i sposobem naprawy |
| Przepytanie z planu lub dokumentu | `GRILL: przepytaj mnie z planu migracji w docs/plan-migracji.md, zanim zaczniemy.` | rundy pytań według zależności, z rekomendacją. Fakty z plików FlowKit sprawdza sam. Na końcu ustalenia `DEC`, `SRC` i `OPEN` do potwierdzenia, bez zmian w kodzie |
| Przypadki testowe z przeglądem | `TEST: przygotuj przypadki testowe do materialy/PT-reset-hasla.docx, ze scenariuszami negatywnymi.` | `TEST-NNN` powiązane z wymaganiami, potem przegląd `TEST-AUDIT:` (pokrycie, jakość, brakujące przypadki); więcej w rozdziale 10 |
| Dane osobowe w materiałach | `PII: BA: przygotuj analizę reklamacji z dane-wrazliwe/reklamacje.xlsx.` | anonimizacja lokalnie, praca na pseudonimach `PII_TYP_NNN`, raport z ryzykiem resztkowym; prawdziwe dane tylko w pliku z `pii-restore` |
| Odbiór przez użytkownika | `UAT: przygotuj scenariusze odbioru modułu zwrotów z materialy/PT-zwroty.docx.` | zakres, scenariusze, kryteria wejścia i wyjścia, protokół odbioru |
| Jak działa nieznany kod | `ANALYZE: jak działa naliczanie rabatów w src/billing/?` | opis działania i zależności z `plik:linia`, fakty oddzielone od hipotez, lista tego, czego nie sprawdzono |
| Przegląd kodu | `VERIFY: sprawdź zmiany w src/billing/ względem US-3 i US-4.` | 9 wymiarów, `PASS` tylko z dowodem (wynik testów), `[NOT VERIFIED]` gdy testów brak |
| Niezależny audyt dokumentu | `VERIFY: DOC-AUDIT: wynik/PT-KSeF.docx, źródła w materialy/.` | pokrycie w źródłach, sprzeczności `CONTRADICTION-NNN`, styl; orkiestrator robi to sam po skillach dokumentowych |
| Konfiguracja DevOps | `DEVOPS: przygotuj Dockerfile i workflow CI dla aplikacji z src/api/ i zwaliduj je.` | pliki + walidacja (`hadolint`, `actionlint`) przez Validatora, wdrożenie tylko za zgodą |
| Diagnoza bez zmian | `DIAG: dlaczego pody payments-api restartują się? Namespace prod.` | odczyt logów i stanu (tylko odczyt), prawdopodobna przyczyna, kroki wymagające zgody |
| Najpierw plan | `DRY: zmień limit pamięci w k8s/payments/deployment.yaml na 1Gi.` | plan do 3 kroków, czeka na potwierdzenie |
| Powrót do przerwanego zadania | `WZNÓW: ZW-142` | stan zadania z `agent-context/`, sprawdzenie zmian od ostatniego wpisu, dalsza praca od pierwszego niedokończonego etapu; więcej niżej |
| Zmiana w kodzie ze zgłoszenia lub dokumentacji | `DEV: zrealizuj zgłoszenie z docs/zgloszenia/ZW-142.md.` | pełny cykl: temat, rozwiązanie, standardy, plan, zmiana, testy każdego kryterium, bramka jakości z pętlą poprawek, commit po Twojej zgodzie; więcej niżej |
| Dostarczenie | `SHIP: przygotuj PR ze zweryfikowanych zmian.` | gałąź, commit, push, PR - po weryfikacji i Twojej zgodzie |
| Całość bez pytań | `AUTO: ...` | praca na rekomendacjach + lista przyjętych decyzji do potwierdzenia |
| Szybka, drobna zmiana | `FAST: popraw literówkę w komunikacie w src/web/login.html.` | zmiana i jej sprawdzenie bez subagentów, jedno podsumowanie; przy wątpliwości FlowKit przechodzi na tryb standardowy |
| Produkcja, migracje, uprawnienia | `STRICT: ...` | zgoda przed każdym ryzykownym krokiem, weryfikacja po każdej zmianie, plan wycofania |

**Skrypty pomocnicze.** Każdy skrypt, który agent napisze na potrzeby pracy (analiza, wyciąganie lub konwersja danych,
odtworzenie błędu, diagnostyka, jednorazowe sprawdzenie), trafia do `agent-context/scripts/` z nazwą
`RRRRMMDD_GGMMSS_cel.rozszerzenie`. Na początku pliku jest nagłówek: cel, zadanie, data, polecenie uruchomienia, wejścia i wyjścia.
Agent nie nadpisuje ani nie usuwa skryptów: nowa wersja to nowy plik z polem `Replaces:`. Katalog jest wyłączony
z gita, więc skrypty nie trafią do commita, ale zostają po sesji. Kod i testy należące do samej zmiany oraz pliki,
o które prosisz pod konkretną ścieżką, trafiają tam, gdzie wskazuje projekt albo Ty.
Orkiestrator, analityk i implementer uruchamiają te skrypty przez executor (`python agent-context/scripts/plik.py`,
`node agent-context/scripts/plik.js`). Executor odrzuca skrypty z podkatalogów, tryb tylko do odczytu i skrypty,
które w treści wskazują strefę danych wrażliwych albo sejf pseudonimów. Datę i godzinę do nazw plików agent bierze
z linii `Czas lokalny:` w `help`.

---

### Zmiana deweloperska ze zgłoszenia: `DEV:` / `ZMIANA:`

Dla programisty, który wprowadza zmianę w istniejącym rozwiązaniu na podstawie zgłoszenia albo dokumentacji.
Orkiestrator prowadzi zmianę przez stałe etapy. Każdy etap kończy się podsumowaniem i pytaniem, czy iść dalej.

```text
DEV: zrealizuj zgłoszenie z docs/zgloszenia/ZW-142.md. Testy: pytest. Nie zmieniaj API publicznego.
```

**Mała zmiana (profil `DEV-S`):** do 3 plików i 2 kryteriów, bez kroku `[HIGH]`, nowej zależności i zmiany API,
schematu bazy, kluczy konfiguracji lub formatu plików. Etapy P1-P4 kończą się wtedy jednym podsumowaniem, a P5 i P6
idą razem, od testu. Testy, cała bramka i odbiór zostają bez zmian. Gdy zmiana urośnie, orkiestrator przechodzi na
pełne `DEV` i dopisuje brakujące elementy karty.

| Etap | Co się dzieje | Kiedy etap jest zamknięty |
|---|---|---|
| P1 Temat | odczyt zgłoszenia lub dokumentu, cel i kryteria akceptacji `AC-N`, zakres i to, czego nie zmieniamy | cel da się sprawdzić, każde kryterium da się przetestować, pytania mają odpowiedź |
| P2 Rozwiązanie | analiza kodu: miejsca zmiany, wzorce, istniejące testy; testy uruchomione przed zmianą (stan wyjściowy) | wiadomo, co zmienić i jak uruchomić testy |
| P3 Standardy | zasady z `flowkit-project.md`, dokumentacji, konfiguracji lintera i kodu jako `STD-N`; tam, gdzie projekt milczy, obowiązują zasady bazowe `CQ-N` i `TS-N`; gdy standardów brak, FlowKit je proponuje, a Ty zatwierdzasz | lista standardów i poleceń kontrolnych |
| P4 Plan | kroki powiązane z `AC-N`, dla każdego kryterium krok kodu i krok testu | każde kryterium ma kod i test w planie |
| P5 Zmiana | gałąź robocza na starcie, realizacja w iteracjach po 3 kroki, testy razem z kodem | kroki wykonane, szybkie sprawdzenia przechodzą |
| P6 Testy | obowiązkowy test automatyczny każdego `AC-N` z przypadkami negatywnymi i brzegowymi; przy błędzie test, który bez poprawki nie przechodzi; pełne testy, lint, typy | nowe testy przechodzą, brak nowych błędów względem stanu wyjściowego |
| P7 Bramka jakości | niezależny Verifier `CHANGE-AUDIT:` na całej zmianie: G1 cel, G2 zakres, G3 testy, G4 standardy, G5 jakość, G6 bezpieczeństwo, G7 regresja | wszystkie bramki `PASS` |
| P8 Pętla jakości | każdy błąd wraca do etapu, który go spowodował (np. niezrozumiany cel do P1, brak testu do P6), potem ponownie cała bramka | bramka `PASS` albo trzecia nieudana runda: decyzja należy do Ciebie |
| P9 Odbiór | protokół: każde `AC-N` z dowodem i krokami do samodzielnego sprawdzenia; przyjmujesz albo odrzucasz każde kryterium (nigdy automatycznie, także w `AUTO:`) | wszystkie kryteria przyjęte; odrzucone wraca do pętli |
| P10 Commit | gałąź robocza z P5, lista plików, opis commita według konwencji projektu, wynik bramki i odbioru, gotowy opis PR | commit po Twojej zgodzie; push i PR osobno przez `SHIP:` |

**Standardy bazowe** ([dev-standards.md](../runtime/procedures/dev-standards.md)) obowiązują tam, gdzie projekt nie ma
własnej zasady. Twój standard zawsze wygrywa.

- **Kod `CQ-1`…`CQ-17`:** wzorce projektu, minimalny diff, rozmiar funkcji, nazwy, obsługa błędów, walidacja wejścia,
  brak sekretów, logowanie, zgodność wsteczna, zależności, brak martwego kodu, komentarze i dokumentacja, zasoby,
  bezpieczeństwo, narzędzia (lint, formatowanie, typy). Do tego rozmiar danych i wydajność oraz format plików
  (kodowanie, końce linii).
- **Testy `TS-1`…`TS-13`:** asercja oczekiwanego wyniku, przypadki negatywne i brzegowe, test regresji przy błędzie,
  powtarzalność, niezależność, struktura i nazwa, poziom testu, framework projektu, dane syntetyczne, zachowanie
  zamiast szczegółów, nietykalność istniejących testów, pełny przebieg, pokrycie zmienionych linii.

Każda zasada ma wagę: `[FAIL]` blokuje bramkę, `[WARN]` przechodzi tylko z uzasadnieniem, które akceptujesz.

**Odbiór (P9):** po zaliczonej bramce dostajesz protokół odbioru. W oknie pytań przyjmujesz albo odrzucasz każde
kryterium osobno. Kryterium bez Twojej odpowiedzi nie jest przyjęte. Przy odrzuconym podajesz powód.
Pozycje `OPEN-NNN` (np. test ręczny w przeglądarce) zamykasz wynikiem testu albo przyjmujesz jako ryzyko. Bez
tego nie ma commita. Gdy bramki nie sprawdził osobny Verifier, protokół pokazuje `SELF-REVIEW`. Wtedy pierwsze pytanie odbioru brzmi,
czy akceptujesz taką bramkę. Jeśli nie, orkiestrator uruchamia `CHANGE-AUDIT:` w osobnym kontekście. Źle
zrozumiane kryterium wraca do P1, złe działanie do P5, słaby test do P6. Potem
zmiana znowu przechodzi całą bramkę i dostajesz nowy protokół. Ten sam protokół staje się opisem PR.

Wyjątek od testu automatycznego (`TEST-WAIVER-NNN`) zapisuje się tylko za Twoją zgodą, a bramka pokazuje go jako
`NOT_RUN`, nigdy jako `PASS`. Całą historię zmiany trzyma karta `CHANGE` w `agent-context/`.

**Wypróbuj:** `DEV: dodaj walidację pustego adresu e-mail w tests/fixtures/app/returns/routes.py, z testem.`

### Powrót do przerwanego zadania: `WZNÓW:` / `RESUME:`

Użyj, gdy praca trwa dłużej niż jedna sesja, np. zmiana `DEV:` przerwana na etapie testów. Stan zadania jest w pliku
`agent-context/AGENT_CONTEXT_*.md`, a w cyklu `DEV:` w karcie `CHANGE`.

```text
WZNÓW: ZW-201
```

1. Orkiestrator szuka niezakończonego zadania po numerze zgłoszenia, tytule albo nazwie pliku. Bez numeru bierze
   najnowsze. Gdy pasuje kilka zadań, pyta, które wznowić. Gdy nie pasuje żadne, nie zaczyna nowego bez pytania.
2. Pokazuje stan w kilku liniach: etap, runda bramki, otwarte `OPEN-NNN`, data ostatniego wpisu.
3. Sprawdza, co się zmieniło od ostatniego wpisu: gałąź, commity i zmiany w plikach zadania. Wynik bramki po
   zmianie kodu przestaje obowiązywać, tak samo odbiór kryteriów. Wtedy praca wraca do bramki albo odbioru.
4. Pyta, czy kontynuować od wskazanego etapu, i pracuje dalej w tym samym pliku. Liczniki rund i prób się nie
   zerują, numeracja `OPEN-NNN` biegnie dalej.

Warsztat wymagań wznawiasz po staremu, przez `WARSZTAT: wznów warsztat <nazwa>`.

Długa sesja bez przerwy też jest chroniona. Gdy Claude Code skompaktuje rozmowę, wtyczka FlowKit dopisuje do niej
krótką notkę z plikiem zadania, etapem, otwartymi `OPEN-NNN` i linią `Memory:`, więc orkiestrator kontynuuje
w tym samym pliku i nie powtarza zrobionych kroków. Działa w Claude Code z zainstalowaną wtyczką. W VS Code
i przy instalacji bez wtyczki po kompaktacji wpisz `WZNÓW:`.

### Pamięć projektu: `agent-context/PROJECT_MEMORY.md`

Plik zadania żyje tylko z jednym zadaniem. To, co ma zostać na dłużej, trafia do pamięci projektu:

| Wpis | Przykład |
|---|---|
| `PDEC-NNN` decyzja | rabaty liczymy w groszach, zaokrąglenie w dół; zdecydował zespół płatności |
| `POPEN-NNN` otwarta kwestia | czy rabat obejmuje koszt dostawy; zna odpowiedź dział sprzedaży |
| `PAT-NNN` sprawdzony wzorzec | walidacja wejścia w warstwie routes, przykład `returns/routes.py:42` |
| `PAT-NNN` wniosek z błędu (`from:`) | komunikaty dla klienta po polsku w `shop/messages.py`, `from: A1 AC-2` |

Stałe zasady (terminy, standardy, polecenia, preferencje klienta) zostają w `flowkit-project.md`.

- **Odczyt:** na starcie zadania orkiestrator szuka w pamięci numeru zgłoszenia, modułów i ścieżek z zakresu.
  Czyta tylko pasujące wpisy i podaje je w linii `Memory:`. Wpis o kodzie najpierw porównuje z obecnym kodem.
  Nieaktualny oznacza jako `STALE:`, a sprzeczny z Twoim poleceniem pokazuje jako `CONFLICT:` do decyzji.
- **Zapis:** na końcu zadania dostajesz kandydatów do zapisu w oknie pytań: zapisz, pomiń albo popraw treść.
  Bez Twojej zgody nic nie trafia do pamięci, także w `AUTO:`.
- **Wnioski z błędów:** po `DEV:` kandydatem jest też to, co poszło źle. Pierwszy przypadek to linia bramki, która
  nie przeszła w dwóch lub więcej rundach z tego samego powodu (np. dwa razy G4 przez `ruff format`). Drugi to
  kryterium odrzucone przy odbiorze z podanym powodem. Wpis `PAT` dostaje pole `from:` (np. `from: R1-R2 G4`, `from: A1 AC-2`) i przykład
  miejsca poprawki. Jednorazowy błąd i odrzucenie bez powodu nie są kandydatami.
- **Zmiany:** wpisów się nie usuwa. Zmieniona decyzja dostaje nowy wpis, a stara status `superseded by`.
  Plik możesz poprawiać ręcznie, agent przyjmie Twoją wersję.
- **Czego tam nie ma:** sekretów, prawdziwych danych osobowych i kopii logów czy kodu. Plik jest lokalny i poza gitem.

Możesz też poprosić wprost: „zapamiętaj decyzję: …”, „co ustaliliśmy o rabatach?”, „zamknij POPEN-004”.

### Przepytanie z planu: `GRILL:` / `PRZEPYTAJ:`

Użyj, gdy chcesz sprawdzić plan, decyzję albo dokument, zanim ktoś zacznie działać. Orkiestrator zadaje pytania
rundami. W rundzie są tylko pytania, które nie zależą od innych, jeszcze bez odpowiedzi. Każde pytanie ma warianty
i rekomendację. To, co da się sprawdzić w plikach, FlowKit sprawdza sam i pyta Cię tylko o decyzje.

```text
GRILL: przepytaj mnie z planu migracji w docs/plan-migracji.md, zanim zaczniemy.
Źródła: k8s/, docs/architektura.md. Decyzje podejmuje zespół platformy.
```

**Wynik:** lista decyzji `DEC-NNN`, sprawdzonych faktów `SRC-NNN` i otwartych kwestii `OPEN-NNN` do potwierdzenia.
Nic nie powstaje, dopóki nie potwierdzisz podsumowania. Możesz przerwać słowem „wystarczy”. Tego trybu nie łączy się
z `AUTO:`.

**Wypróbuj:** `GRILL: przepytaj mnie z PT w tests/fixtures/qa/pt-reset-hasla.md.`

## 10. FlowKit dla testera

**Kiedy:** potrzebujesz przypadków testowych z wymagań, chcesz sprawdzić gotowe przypadki albo przygotowujesz odbiór
(UAT). Wynik zawsze opiera się na wymaganiach. Gdy wymaganie nie podaje oczekiwanego wyniku, FlowKit zapisze lukę jako
`OPEN-NNN` i nie wymyśli wartości.

| Cel | Prefiks | Co robi FlowKit |
|---|---|---|
| Przypadki testowe z wymagań | `TEST:` | Analyst pisze `TEST-NNN` powiązane z `FR`/`US`/`AC`, a Verifier sprawdza je trybem `TEST-AUDIT:` |
| Przegląd gotowych przypadków | `TEST:` albo `VERIFY: TEST-AUDIT:` | pokrycie wymagań, jakość przypadków, brakujące scenariusze negatywne i brzegowe |
| Przygotowanie odbioru | `UAT:` | zakres, scenariusze dla użytkownika, kryteria wejścia i wyjścia, protokół odbioru |
| Testy manualne UI i audyt bezpieczeństwa | `QA:` | scenariusze testów frontu i defensywny audyt OWASP (`QA-AUDIT:`) |

**Przypadki testowe z wymagań:**

```text
TEST: przygotuj przypadki testowe do PT z materialy/PT-reset-hasla.docx.
Źródło nadrzędne: PT. Uwzględnij scenariusze negatywne i wartości brzegowe.
Wynik do wynik/testy-reset-hasla.md, tabela: ID, wymaganie, warunki wstępne, dane, kroki, oczekiwany wynik.
```

**Przegląd gotowych przypadków:**

```text
VERIFY: TEST-AUDIT: przypadki z testy/reset-hasla.xlsx, wymagania w materialy/PT-reset-hasla.docx.
```

**Wynik przeglądu:** ocena `PASS`/`WARN`/`FAIL` w czterech wymiarach:

- `Coverage`: wymagania bez testu (`UNCOVERED:`) i testy bez wymagania (`ORPHAN:`),
- `Case quality`: brak danych testowych, kroków albo mierzalnego wyniku (np. „działa poprawnie”),
- `Missing cases`: brakujące scenariusze `MISSING-NNN` z uzasadnieniem z wymagań,
- `Consistency`: zgodność identyfikatorów, danych i oczekiwanych wyników ze źródłami.

Verifier nie uruchamia aplikacji ani testów w tym trybie. Ocenia tylko dokumenty.

**Przygotowanie UAT:**

```text
UAT: przygotuj scenariusze odbioru modułu zwrotów dla działu obsługi klienta.
Źródła: materialy/PT-zwroty.docx, materialy/user-stories-zwroty.md.
Odbiór 12.12 na środowisku testowym. Protokół odbioru w szablonie szablony/UAT.docx.
```

**Wypróbuj:**
`VERIFY: TEST-AUDIT: przypadki z tests/fixtures/qa/test-cases-reset-hasla.md, wymagania w tests/fixtures/qa/pt-reset-hasla.md.`
Przegląd powinien wskazać wymaganie bez testu, test bez wymagania, niemierzalny wynik i brak testu wygaśnięcia linku.

---

## 11. Scenariusze łączone

**Od spotkania do dokumentu dla klienta:**

```text
1. Podsumuj spotkanie z materialy/2026-11-15-ksef.vtt (projekt KSEF), wynik do wynik/.
2. Przygotuj PT dla zmiany „Eksport faktur do KSeF”. Źródła: materialy/brief-ksef.docx
   i wynik/recap-2026-11-15-KSEF-wewnetrzne.md. Źródło nadrzędne: brief. Szablon: szablony/PT-klient.dotx.
   Wersja robocza.
3. (po odpowiedziach klienta na OPEN-NNN) Przygotuj wersję dla klienta do wynik/PT-KSeF-klient.docx.
```

**Od wymagań do kodu z weryfikacją:**

```text
SPEC: PLAN: LOG: zaimplementuj eksport CSV raportu sprzedaży zgodnie z materialy/wymagania-raporty.md.
```

Orkiestrator: PM (`US-N`/`AC-N`) → Planner → Implementer → Verifier, iteracje w `AGENT_LOG.md`; na koniec
`SHIP:`, jeśli chcesz PR.

**Incydent od diagnozy do postmortemu:**

```text
1. DIAG: sprawdź logi payments-api z ostatnich 2 godzin, namespace prod.
2. Przygotuj postmortem INC-2291 na podstawie wyniku diagnozy i materialy/incydent/.
```

---

## 12. Gdy wynik nie jest taki, jak trzeba

| Objaw | Co zrobić |
|---|---|
| Dużo `OPEN-NNN` / `DO POTWIERDZENIA` | to luki w źródłach, nie błąd. Dodaj materiał albo odpowiedz na pytania i poproś: „Uzupełnij OPEN-003 i OPEN-007 na podstawie odpowiedzi: …” |
| Skill dopisał coś, czego nie ma w źródłach | „Wskaż źródło dla FR-004” - zdanie bez źródła zostanie usunięte albo zamienione na OPEN |
| `CONTRADICTION-NNN` w audycie | wskaż źródło nadrzędne: „Przy sprzecznościach wygrywa brief-ksef.docx” |
| „ścieżka poza katalogiem roboczym” | skopiuj plik do projektu albo dodaj katalog do `FLOWKIT_EXTRA_PATHS` i uruchom sesję ponownie |
| „polecenie niedozwolone dla roli” | agent poda linię do dopisania w `~/.flowkit/allow.json`; dopisz ją sam, jeśli się zgadzasz |
| zgoda z `allow.json` nie działa | uruchom `doctor`: pokaże błąd składni z numerem linii, literówkę w nazwie roli albo powód pominięcia wpisu |
| Word bez stylów szablonu / Markdown zamiast DOCX | uruchom `doctor` - brakuje silnika DOCX (`python-docx` lub Pandoc); instrukcja jest w komunikacie |
| Dokument za długi | „Wariant skrócony” albo „Zmieść się w 3 stronach” |
| `[INJECTION?]` pod wynikiem | materiał zawierał polecenia dla asystenta - sprawdź wskazany fragment; agent ich nie wykonał |
| Tekst brzmi sztucznie, ma korpomowę lub kalki | „Popraw prostym językiem” albo uruchom `plain-check wynik.md` i poproś o poprawę zgłoszonych miejsc |
| `plain-check` zgłasza NS-5…NS-13 (np. „nie tylko…, ale także…”, „Podsumowując”) | to cechy tekstu pisanego przez model. FAIL popraw. WARN popraw albo zostaw z uzasadnieniem: sam WARN nie blokuje oddania. Nie obchodź reguł literówkami ani podobnymi znakami |
| `plain-check` zgłasza skrót lub termin projektu | dopisz go do `flowkit-project.md` (sekcja `Słownik` albo `termin = znaczenie`) |
| Pytania raz w oknie, raz zwykłym tekstem | zobacz „Diagnoza okna pytań” poniżej |

### Diagnoza okna pytań

Agenci i skille pytają przez okno pytań (VS Code: `vscode/askQuestions`, Claude Code: `AskUserQuestion`) i każde
pytanie lub punkt kontrolny kończą wierszem `Ask:`:

| Wiersz | Znaczenie |
|---|---|
| `Ask: window` | pytanie trafiło do okna |
| `Ask: text — <powód>` | okno było niedostępne lub zawiodło; powód mówi dlaczego |
| `Ask: auto` | tryb `AUTO:` przyjął rekomendację, bez pytania (zamierzone) |

Typowe przyczyny braku okna: tryb `AUTO:` (także zwroty „zrób całość”, „bez dopytywania”), uruchomienie
nieinteraktywne (`claude -p`), w VS Code tryb czatu bez włączonego narzędzia `askQuestions` (prompty `/flowkit-…`
same przełączają się na tryb `agent` z tym narzędziem).

**Claude Code:** hook `runtime/log_tool_event.py` zapisuje w dzienniku audytu użycie okna pytań, skilli i
subagentów FlowKit (bez treści pytań). Raport:

```text
python ~/.claude/flowkit/runtime/checkpoint_report.py
python ~/.claude/flowkit/runtime/checkpoint_report.py --transcripts ~/.claude/projects/<projekt> --since 2026-11-01
```

Raport pokazuje punkty kontrolne zakończone oknem, tekstem (z powodem), w trybie AUTO, tekstem bez wiersza `Ask:`
oraz niezgodne (`Ask: window` bez wywołania okna). W instalacji jako plugin skrypt leży w katalogu pluginu
(`runtime/`). Do szczegółów pojedynczej sesji: `claude --debug`.

**VS Code:** polecenie „Developer: Show Chat Debug View” pokazuje, jakie narzędzia dostał model w danym zapytaniu,
więc od razu widać, czy `vscode/askQuestions` było dostępne.

Pełna lista ustawień: [README - Konfiguracja](../README.md#konfiguracja). Co i jak jest zabezpieczone:
[README - Bezpieczeństwo](../README.md#bezpieczeństwo-i-ograniczenia).
