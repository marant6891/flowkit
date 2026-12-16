---
name: flowkit-pii-guard
version: "1.1"
tags: [pii, gdpr, rodo, anonymization, pseudonymization, presidio, privacy, data-protection]
description: >
  Chroni dane osobowe (RODO) w pracy z agentem: przed analizą anonimizuje materiały lokalnie
  (Presidio i reguły dla PESEL, NIP, REGON, dowodu, IBAN, kart, e-maili, telefonów, adresów, kolumn CSV/XLSX),
  a agent pracuje tylko na pseudonimach PII_TYP_NNN. Na końcu lokalnie podstawia prawdziwe wartości
  w gotowym SQL, mailu lub dokumencie (pii-restore), bez pokazywania ich modelowi. Użyj tylko, gdy
  użytkownik o to prosi (PII:, „zanonimizuj”, „dane wrażliwe”, „RODO”, „pseudonimy”) albo materiał leży
  w strefie dane-wrazliwe/. Nie używaj przy zwykłych zapytaniach SQL, sprawdzaniu danych i zestawieniach
  na materiale spoza strefy, nawet gdy zawiera dane osobowe: wtedy pracuj na nim bez anonimizacji.
---

# Cel

Model nie widzi prawdziwych danych osobowych. Surowe pliki leżą w strefie danych wrażliwych, lokalny silnik
tworzy z nich kopie z pseudonimami, a agent pracuje wyłącznie na kopiach. Gdy wynik (SQL, mail, dokument) ma
zawierać prawdziwe dane, lokalne polecenie `pii-restore` podstawia je w nowym pliku w strefie, którego agent
już nie czyta. Ochrona działa w runtime FlowKit (executor i hook), a nie tylko w instrukcjach.

# Pojęcia

| Pojęcie | Co to jest | Kto ma dostęp |
|---|---|---|
| Strefa danych wrażliwych | katalog `dane-wrazliwe/` w projekcie (inne: zmienna `FLOWKIT_PII_ZONE`) z surowymi plikami, słownikiem `_slownik.txt` i wynikami `_przywrocone/` | użytkownik; agent tylko w trybie `off` |
| Kopia zanonimizowana | katalog `dane-anon/` z plikami, w których dane zastąpiono pseudonimami | agent i użytkownik |
| Pseudonim | `PII_TYP_NNN`, np. `PII_OSOBA_001`, `PII_PESEL_003`; ta sama wartość ma zawsze ten sam pseudonim w projekcie | agent i użytkownik |
| Sejf | mapa pseudonim → wartość, poza projektem (`~/.flowkit/pii-vault/`, zmienna `FLOWKIT_PII_VAULT`) | tylko użytkownik i lokalny silnik, nigdy agent |
| Tryb | `FLOWKIT_PII=strict` (domyślny), `off` albo `disabled` (ochrona wyłączona) albo na stałe klucz `"pii"` w `~/.flowkit/allow.json` (zmienna ma pierwszeństwo); zmienia go tylko użytkownik przed sesją | użytkownik |

Typy danych, formaty plików i silniki: [typy i formaty](./references/entities-and-formats.md).

# Kiedy używać

Anonimizacja jest na żądanie, a nie domyślna:

| Sytuacja | Co robisz |
|---|---|
| Użytkownik pisze `PII:`, „zanonimizuj”, „RODO”, „pseudonimy” albo prosi, by model nie widział danych | ten skill, od etapu 1 |
| Materiał leży w `dane-wrazliwe/` | ten skill: strefa jest zablokowana, więc pracujesz na kopii |
| Zapytanie SQL, sprawdzenie danych, zestawienie lub raport na schemacie, eksporcie albo zgłoszeniu spoza strefy | bez tego skilla: pracujesz na oryginale, nie prosisz o przeniesienie plików i nie proponujesz anonimizacji |

W ostatnim przypadku przenoś do wyniku tylko dane potrzebne do celu (w raportach agregaty, gdy odpowiadają na
pytanie). Użytkownik sam decyduje, czy włączyć anonimizację, np. prefiksem `PII:`.

# Zasady nadrzędne (obowiązują zawsze)

1. **Najpierw anonimizacja.** Materiał z danymi osobowymi czytasz dopiero po `pii-anonymize`, wyłącznie
   z `dane-anon/`. Nie otwieraj surowego pliku „żeby sprawdzić”: hook i executor i tak odrzucą odczyt strefy.
2. **Pseudonimy są nienaruszalne.** Przepisuj je dokładnie (`PII_OSOBA_001`), bez tłumaczenia, odmiany,
   skracania i zmiany wielkości liter. W tekście odmieniaj słowo obok: „klient PII_OSOBA_001”, „u klienta
   PII_OSOBA_001”. Zmieniony pseudonim nie zostanie przywrócony.
3. **Nie zgaduj wartości.** Nie odtwarzaj danych z kontekstu (płeć z imienia, data urodzenia z PESEL, miasto
   z kodu). Gdy do zadania potrzebna jest cecha danych, poproś użytkownika o nią jako o fakt albo
   zaproponuj tryb `off`.
4. **Prawdziwe dane tylko lokalnie.** SQL, mail i dokument piszesz z pseudonimami, a prawdziwe wartości
   podstawia `pii-restore`. Wynik w `dane-wrazliwe/_przywrocone/` sprawdza i używa użytkownik. Nie próbuj go
   czytać, kopiować, dodawać do gita ani zamieniać na DOCX.
5. **Sejf i tryb należą do użytkownika.** Nie czytasz sejfu, nie zmieniasz `FLOWKIT_PII` ani
   `FLOWKIT_PII_ZONE` i nie przenosisz plików między strefą a resztą projektu.
6. **Ryzyko resztkowe mówisz wprost.** Reguły i NER nie łapią wszystkiego. Każdy wynik sprawdzasz
   `pii-scan`, a gdy Presidio nie działa, piszesz to w raporcie (`NER: NOT_RUN`).
7. **Prosty język** w raportach i odpowiedziach według standardu FlowKit
   `<runtime>/procedures/plain-language.md`.

# Tryby pracy

| Sytuacja | Tryb | Co robisz |
|---|---|---|
| Analiza, dokument, backlog, testy na danych z osobami, gdy użytkownik prosi o anonimizację | `strict` | anonimizacja → praca na `dane-anon/` |
| SQL poprawy danych dla konkretnych rekordów | `strict` | SQL z pseudonimami → `pii-restore plik.sql` |
| Mail lub pismo z danymi klienta | `strict` | treść z pseudonimami → `pii-restore plik.md` lub `.docx` |
| Zadanie wymaga oceny samych wartości (literówki w nazwiskach, format adresów, duplikaty po pisowni) | `off` | zaproponuj użytkownikowi tryb `off` na jedną sesję; po pracy wraca `strict` |

Tryb `off` włącza tylko użytkownik, przed uruchomieniem sesji (PowerShell: `$env:FLOWKIT_PII = "off"`,
bash: `export FLOWKIT_PII=off`). Każde polecenie agenta w tym trybie trafia do dziennika audytu
z oznaczeniem `"pii_mode": "off"`. Sejf pozostaje zablokowany także w trybie `off`.

Tryb `disabled` wyłącza ochronę danych osobowych w całości: strefa nie jest blokowana, `pii-anonymize`,
`pii-restore` i `pii-scan` są odrzucane, a `help` i `pii-status` pokazują `disabled`. W tym trybie nie używasz
tego skilla: pracujesz na oryginalnych plikach i nie proponujesz anonimizacji. Audyt oznacza polecenia
`"pii_mode": "disabled"`, a sejf nadal jest zablokowany.

# Pytania do użytkownika

Każde pytanie do użytkownika zadawaj przez okno pytań, gdy jest dostępne (VS Code: `#tool:vscode/askQuestions`,
Claude Code: `AskUserQuestion`):

- jedno pytanie to jedna pozycja z 2-4 wariantami; rekomendowany wariant pierwszy, oznaczony „(rekomendowane)”;
  użytkownik zawsze może odpowiedzieć własnymi słowami,
- najwyżej 4 pytania w jednym oknie; więcej pytań: najpierw blokujące, resztę w kolejnym oknie,
- warianty wypisane tylko tekstem nie są pytaniem; nie kończ odpowiedzi pytaniem, którego nie było w oknie,
- tekstem pytaj tylko wtedy, gdy okno jest niedostępne, zawiodło albo sesja nie jest interaktywna,
- pod pytaniami dopisz wiersz diagnostyczny `Ask: window`, `Ask: text — <powód>` albo `Ask: auto` (pytanie
  rozstrzygnięte rekomendacją w trybie AUTO); wiersz musi być zgodny z prawdą,
- gdy skill działa w subagencie wywołanym przez orkiestratora, nie czekaj na użytkownika: zwróć pytania jako
  `QUESTION-NNN: <pytanie> — options: 1. <rekomendowane> 2. … — why: <jedno zdanie>`.

Typowe pytania: czy materiał zawiera dane osobowe (gdy nie wiadomo), czy anonimizować także miejsca
i organizacje (`--add LOKALIZACJA,ORGANIZACJA`), czy wynik ma mieć prawdziwe dane (`pii-restore`).

# Etapy

### Etap 1: Sprawdź stan
Uruchom `pii-status` przez executor. Zapisz w odpowiedzi: tryb, czy strefa istnieje, czy działa Presidio.
Gdy użytkownik prosi o anonimizację materiału spoza strefy, podaj jednym zdaniem, że ma go przenieść do
`dane-wrazliwe/` (sam tego nie rób). Bez takiej prośby nie wysyłaj go do strefy. Gdy materiał trafił już do rozmowy w całości, napisz to wprost: te dane
model już widział, anonimizacja chroni tylko dalszą pracę.

### Etap 2: Zanonimizuj
`pii-anonymize dane-wrazliwe/<plik lub katalog>` (opcje: `--add LOKALIZACJA,ORGANIZACJA`, `--entities`,
`--engine regex|presidio`). Wynik trafia do `dane-anon/` z tą samą strukturą. Word i PDF stają się `.md`,
arkusz Excel osobnym `.csv`, CSV zachowuje kolumny. Nazwy firm, projektów lub osób, których silnik nie
rozpozna, użytkownik dopisuje do `dane-wrazliwe/_slownik.txt` ([wzór](./templates/slownik-template.md)),
a ty uruchamiasz anonimizację ponownie. Pseudonimy z poprzednich uruchomień się nie zmieniają.

### Etap 3: Sprawdź ryzyko resztkowe
`pii-scan dane-anon/<plik>` wskazuje wiersze i typy możliwych danych, bez wartości. Każde ustalenie oceń:
fałszywy alarm (np. numer zamówienia) albo brak w anonimizacji (poproś o wpis do słownika lub `--add`).

### Etap 4: Wykonaj zadanie na kopii
Pracuj na `dane-anon/` według właściwego skilla (SQL, mail, PT/PRD, notatka). Pseudonimy zostają w wyniku
(zasada 2). Przykłady: [SQL i mail z pseudonimami](./examples/pseudonyms-in-sql-and-mail.md).

### Etap 5: Podstaw prawdziwe dane (gdy potrzebne)
Gdy wynik ma zawierać prawdziwe dane, uruchom `pii-restore <plik>` (`.sql`, `.md`, `.txt`, `.csv`, `.html`,
`.docx`). Polecenie zapisuje nowy plik w `dane-wrazliwe/_przywrocone/` i podaje tylko liczbę podstawień oraz
nieznane pseudonimy. W SQL apostrofy w wartościach są podwajane (`O''Brien`). Dokument Word najpierw zapisz
przez `md-to-docx` z pseudonimami, potem przywróć `.docx`. Nieznany pseudonim oznacza literówkę w wyniku:
popraw plik i powtórz.

### Etap 6: Raport i weryfikacja
Oddaj raport według [wzoru](./templates/pii-report-template.md): silnik, liczby wykrytych danych, wynik
`pii-scan`, pliki wynikowe i ścieżkę pliku z prawdziwymi danymi, który użytkownik musi sprawdzić sam.
Raport zapisany w pliku sprawdź poleceniem `plain-check <raport.md>`. Na koniec przejdź przez [checklistę ochrony danych](./checklists/pii-checklist.md).
