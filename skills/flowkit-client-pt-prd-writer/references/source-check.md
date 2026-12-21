# Kontrola źródeł przed oddaniem dokumentu

Każdy opisywany element ma odpowiedź na dwa pytania:

1. **Skąd wiemy, że tak ma być?** Zgłoszenie, notatka, kod, decyzja użytkownika.
2. **Skąd system weźmie dane?** Tabela i pole, API, wyliczenie albo wpis użytkownika. Dotyczy wszystkiego, co
   pokazuje wartości: pól, kolumn, liczników, wykresów i raportów.

Spis treści: Źródło treści · Pochodzenie danych · Rejestr pochodzenia · Kontrola skryptem · Kontrola z otwartym źródłem.

## Źródło treści

Źródło mają wszystkie elementy FR, NFR, US, INT, DATA i RISK, a w wersji dla klienta także założenia Z-NN.
Źródłem jest `SRC-NNN`, `plik:linia`, decyzja użytkownika, analiza z uzasadnieniem, `ASSUMPTION-NNN` albo `OPEN-NNN`.
Element bez źródła usuń, przenieś do „Rekomendacji” albo zamień na pytanie. Nie dopisuj źródła, które go nie potwierdza.

## Pochodzenie danych

Ustal je w Etapie 3, zanim opiszesz element albo narysujesz go na makiecie. Dla każdej wartości podaj:

- **skąd jest wartość**: tabela i pole, odpowiedź API, wyliczenie (z regułą) albo wpis użytkownika,
- **kto ją zmienia**: rola albo system,
- **co widać, gdy jej brakuje**: puste pole, kreska, komunikat,
- **źródło** tej informacji, np. `SRC-003, plik:linia`.

Nazwa pola w kodzie nie wystarcza jako dowód znaczenia. Gdy nie wiadomo, skąd są dane, zapisz `OPEN-NNN`
(w wersji dla klienta kwestia K-NN). Nie zakładaj, że dane „na pewno są w systemie”.

Gdzie to zapisać:

- **wersja robocza:** tabela „Pochodzenie danych” w sekcji „Model danych” albo „Analiza wpływu”,
- **mała zmiana:** jeden wiersz, np. „Pochodzenie danych: kolumna Termin płatności (FR-001) z pola `DueDate` w ERP,
  zmienia księgowość, brak wartości to kreska (SRC-003)”,
- **wersja dla klienta i dokument końcowy:** rejestr pochodzenia. Do dokumentu trafia tylko to, co klient musi
  wiedzieć lub zatwierdzić, w języku klienta.

Przycisk, filtr albo zmiana układu, które nie pokazują nowych wartości, nie wymagają wpisu.

## Rejestr pochodzenia

Plik `<nazwa-dokumentu>-rejestr-pochodzenia.md` twórz ze [wzoru](../templates/source-register.md). Zachowaj nagłówki
kolumn „Źródło” i „Skąd wartość”, bo po nich skrypt rozpoznaje tabele. Można zapisać zakres: `FR-001–FR-003`. Treść bez
numeru (kontekst, liczby, terminy, role) opisz wierszem z nazwą rozdziału.

## Kontrola skryptem

```bash
python "${CLAUDE_SKILL_DIR}/scripts/check_pt_quality.py" roboczy.md --mode working
python "${CLAUDE_SKILL_DIR}/scripts/check_pt_quality.py" klient.docx --mode client --register rejestr.md
python "${CLAUDE_SKILL_DIR}/scripts/check_pt_quality.py" final.docx --mode final --register rejestr.md
```

| Wynik | Co oznacza |
|---|---|
| `FAIL` | Element bez źródła lub bez wpisu w rejestrze, pusta komórka w „Pochodzeniu danych”, źródło spoza listy |
| `WARN` | Wymaganie pokazuje dane bez wpisu o pochodzeniu, źródło bez odwołania, nieaktualny wpis w rejestrze |
| `INCOMPLETE` | Brak rejestru dla wersji klienta lub końcowej, brak numerowanych elementów albo wpis grupowy do sprawdzenia |

Gdy sprawdzasz cudzy dokument bez rejestru, powiedz wprost, że źródeł nie dało się potwierdzić.

## Kontrola z otwartym źródłem

Skrypt sprawdza tylko, czy źródło jest podane. Dlatego na końcu **otwórz źródła** i porównaj z dokumentem:

1. każdą integrację: system, kierunek, zakres danych, obsługa błędów,
2. każdą pozycję „Pochodzenia danych”,
3. każdą liczbę, limit, termin, rolę i właściciela, także w zwykłych akapitach i na makietach.

W recenzji opisz różnicę w raporcie. Przy tworzeniu lub aktualizacji popraw ją w uzgodnionym zakresie. Czego źródło nie potwierdza, usuń albo zamień na pytanie. W odpowiedzi podaj, ile elementów
porównano ze źródłem i czego nie dało się sprawdzić.

## Interpretacja wyniku

Kod 1 oznacza błąd, także przy pustym dokumencie. Kod 4 (INCOMPLETE) oznacza brak podstaw do pełnej
kontroli źródeł. W client i final wymagany jest osobny rejestr z tabelą materiałów (SRC i opis).
Przy braku numerowanych elementów sprawdź ręcznie treść, źródła i powiązania, zapisz wynik w rejestrze.
Nie zastępuj wyniku skryptu ręcznym PASS. Kontrola wersji klienta dotyczy formy, nie pochodzenia treści.

## Starsze rejestry

Kontrola czyta tabele „Klient / Wewnętrzne / Podstawa” i „Założenie / Pozycja robocza / Podstawa wyboru”.
Wiąże tylko Z z pierwszej kolumny. Jawny wpis w tabeli „Źródło” ma pierwszeństwo, również gdy jest pusty.
Listy pod nagłówkiem „Sekcje rozdziałów -> źródła” z zakresem FR-001..006 dają wskazówkę do ręcznej
weryfikacji (INCOMPLETE). Numery rozdziałów nie nadają źródła wszystkim wymaganiom. W kopii rejestru
przenieś potwierdzone wpisy do tabeli „Element | Co opisuje | Źródło”. Nie zmieniaj oryginału.
