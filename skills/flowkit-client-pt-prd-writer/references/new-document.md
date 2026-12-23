# Nowy dokument: Etapy 0-4

Czytaj tylko na ścieżce „Nowy dokument”. Po Etapie 4 przejdź do [pisania treści](./writing-rules.md).

Spis treści: Etap 0: szablon, wariant i tryb · Etap 1: źródła · Etap 2: pytania · Etap 3: obecna aplikacja ·
Etap 4: uzgodnienie zakresu.

## Etap 0: Szablon, wariant i tryb wyniku

1. Sprawdź, czy użytkownik dostarczył szablon (.docx, .dotx, .md, .pdf, wzór poprzedniego dokumentu, link). Gdy o nim
   wspomina, ale go nie załączył, poproś o niego jednym pytaniem. Dokument podany jako wzór daje strukturę, styl
   i poziom szczegółowości, **nie treść merytoryczną**.
2. **Jest szablon:** przeczytaj go w całości i spisz mapę sekcji według [instrukcji mapowania](./template-mapping.md).
   Zachowaj kolejność, numerację, nazwy sekcji, style, nagłówki, stopki, stronę tytułową, metryczkę i tabele. Nie
   dodawaj sekcji spoza szablonu. Brakujący element obowiązkowy (np. kwestie do wyjaśnienia) dołącz jako ostatni
   rozdział lub załącznik w stylu szablonu.
3. **Nie ma szablonu:** wybierz wariant.

   | Wariant | Kiedy | Szablon |
   |---|---|---|
   | **Skrócony** (domyślny dla małych zmian) | do 3 wymagań, jeden obszar aplikacji, bez nowych integracji, migracji danych, zmian uprawnień i architektury | [szablon skrócony](../templates/client-pt-prd-compact-template.md), 1-3 strony |
   | **Pełny** | pozostałe zmiany albo prośba o pełny dokument | [szablon pełny](../templates/client-pt-prd-template.md) |

   Wybór podaj jednym zdaniem w Etapie 4 („Wariant skrócony: zmiana obejmuje 2 wymagania w jednym ekranie”).
   Użytkownik może go zmienić. Gdy zakres urośnie ponad kryteria, przejdź na pełny i powiedz o tym.
4. **Format wyniku** jest taki jak format szablonu albo taki, o jaki prosi użytkownik. DOCX: napisz treść w Markdown
   i uruchom `md-to-docx` według [instrukcji DOCX](./docx-engine.md):
   - szablon z treścią, np. stroną tytułową: `--template`,
   - tylko strona tytułowa i style, bez rozdziałów: `--reference-doc`,
   - bez szablonu: `--title-page`. Strony tytułowej i stopki szablonu nie zastępuj.

   Markdown zamiast DOCX oddajesz tylko przy kodzie 3 (brak silnika), z dokładnym komunikatem i instrukcją instalacji.
5. **Tryb wyniku** (zasada 12):
   - wersja dla klienta: domyślnie, także na prośbę o dokument „do wysłania”, „czysty”, „bez dopisków o źródłach”,
   - końcowy bez dopisków: prośba o „wersję końcową” lub „ostateczną” albo wszystkie kwestie są rozstrzygnięte,
   - roboczy: wyłącznie na wyraźną prośbę o wersję roboczą lub z oznaczeniami źródeł.

   W razie wątpliwości zadaj jedno pytanie z tymi trzema możliwościami (rekomendowana: wersja dla klienta).
6. **Profil sekcji technicznych:** domyślnie zrównoważony, na prośbę biznesowy albo techniczny
   ([opis](./writing-rules.md#styl-sekcji-technicznych)).

## Etap 1: Źródła

Zbierz wszystko, co dostarczono: brief, ticket, e-mail, notatkę, dokumentację, kod, konfigurację, modele danych,
specyfikacje API, wymagania prawne, oczekiwania co do terminu i wdrożenia.

**Zapytaj o znane źródła danych** jednym blokiem, zanim zaczniesz analizę:

| ID | Pytanie |
|---|---|
| Q-001 | Jakie znane źródła mogę wykorzystać do przygotowania i weryfikacji dokumentu? (dokumentacja, repozytoria kodu, eksporty z Jira/Confluence, schematy baz danych, specyfikacje API, poprzednie wersje dokumentu) |
| Q-002 | Które źródło jest nadrzędne, gdy informacje są sprzeczne? |
| Q-003 | Czy są źródła, których nie wolno używać lub cytować (np. dane osobowe, materiały poufne)? |
| Q-004 | Kto może potwierdzić niejasności (rola lub osoba)? |
| Q-005 | Gdy zmiana dotyczy ekranu: czy masz zrzut obecnego ekranu (PNG) i grafiki do makiety (ikony, flagi, logotypy, projekt UI)? Gdzie są zasoby graficzne aplikacji? ([zasady](./diagram-selection.md#zrzut-i-grafiki-pytanie-na-starcie-i-inwentaryzacja)) |

Wskazane źródła odczytaj (`read-document`, wyszukiwanie w repozytorium). Gdy użytkownik ich nie zna albo pracujesz
w AUTO, pracuj na dostarczonych materiałach i zapisz brak źródeł weryfikujących jako `OPEN-NNN`.

Utwórz **rejestr źródeł**. W wersji roboczej to sekcja „Materiały źródłowe”, a w pozostałych trybach część
[rejestru pochodzenia](../templates/source-register.md):

| ID | Źródło | Typ | Data / wersja | Co z niego wynika |
|---|---|---|---|---|
| SRC-001 | Ticket JIRA-123 | Zgłoszenie | 05.11.2026 | Opis zmiany w formularzu zamówienia |

Przejdź przez [checklistę discovery](../checklists/discovery-checklist.md): każdy punkt jest w źródle, nie dotyczy albo
go brakuje.

## Etap 2: Pytania (tylko blokujące)

Pytaj tylko o informacje, bez których nie da się rzetelnie opisać **tej konkretnej** zmiany. Najwyżej 10 pytań,
najważniejsze najpierw, z numeracją po pytaniach z Etapu 1:

| ID | Obszar | Pytanie | Dlaczego ważne | Propozycja domyślna (opcjonalnie) |
|---|---|---|---|---|
| Q-006 | Zakres | Czy zmiana obejmuje także panel administracyjny? | Zmienia zakres FR i testów | Brak - wymaga decyzji klienta |

- Propozycję domyślną podawaj tylko, gdy wynika z materiałów lub jest bezpieczna i odwracalna. Przyjęta staje się
  `ASSUMPTION-NNN`.
- Gdy użytkownik nie zna odpowiedzi, zapisz `OPEN-NNN`, nie zgaduj.

## Etap 3: Obecna aplikacja (jeśli jest dostęp)

Ustal tylko to, czego dotyczy zmiana, bez opisu pozostałego stosu technologicznego i modułów:

- moduły, komponenty, endpointy, tabele i konfiguracje dotknięte zmianą,
- obecne zachowanie, dokładnie tak, jak wynika z kodu,
- zależności, integracje i obszary regresji,
- [pochodzenie danych](./source-check.md#pochodzenie-danych): skąd system weźmie każdą pokazywaną wartość; gdy nie
  wiadomo: `OPEN-NNN`,
- zasoby graficzne zmienianego ekranu, do pokazania w Etapie 4.

Każde stwierdzenie techniczne ma źródło, np. `SRC-002, src/orders/OrderService.cs:142, endpoint POST /api/orders`.
Nie wyprowadzaj zachowania systemu z samych nazw pól, tabel lub klas. Bez dostępu do kodu stosuj zasadę 6 i dodaj `OPEN-NNN`.

## Etap 4: Uzgodnienie zakresu

Przed napisaniem dokumentu pokaż użytkownikowi krótko:

1. jak rozumiesz zmianę (3-5 zdań ze wskazaniem źródeł),
2. wariant dokumentu, profil sekcji technicznych oraz sekcje wypełnione, „Nie dotyczy” i bez danych,
3. pytania z Etapu 2 i proponowane założenia. Przy każdym pytaniu z propozycją domyślną zapytaj, czy przyjąć ją jako
   założenie realizacji,
4. [plan diagramów](./diagram-selection.md#plan-diagramów) z decyzją dla każdego procesu, przepływu, integracji i relacji.

Pełny dokument generuj po odpowiedzi użytkownika. Gdy prosi wprost o wersję roboczą od razu, wygeneruj ją ze statusem
„Roboczy”, z lukami oznaczonymi jako `OPEN-NNN` i listą pytań na końcu. W trybie AUTO obowiązuje
[jego opis](./final-and-auto-modes.md#tryb-auto-cała-praca-na-rekomendacjach).
