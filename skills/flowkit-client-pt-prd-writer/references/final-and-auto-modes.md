# Tryby na żądanie: dokument końcowy i AUTO

Czytaj tylko część o trybie, który wybrał użytkownik.
Zasady nadrzędne z `SKILL.md` obowiązują bez zmian.

Spis treści:
- [Tryb „Dokument końcowy bez dopisków”](#tryb-dokument-końcowy-bez-dopisków)
- [Tryb AUTO: cała praca na rekomendacjach](#tryb-auto-cała-praca-na-rekomendacjach)

## Tryb „Dokument końcowy bez dopisków”

Cel: kompletny dokument **dokładnie w udostępnionym szablonie**, gotowy do
przekazania klientowi, bez śladów pracy skilla. Gdy użytkownik nie dał szablonu,
użyj szablonu zapasowego z tymi samymi regułami.

1. **Czego nie ma w dokumencie:** [oznaczeń roboczych](./client-version.md#treść-bez-dopisków) i
   [elementów kodu](./client-version.md#elementy-kodu), jak w wersji dla klienta.
   Nie ma też K-NN ani sekcji dodawanych przez skill (Materiały źródłowe, Założenia, Tematy do wyjaśnienia,
   Rekomendacje) - chyba że przewiduje je sam szablon. Identyfikatory wymagań (`FR-001` itd.) stosuj tylko, jeśli
   używa ich szablon.
2. **Struktura = szablon.** Żadnych dodanych, usuniętych ani przestawionych
   sekcji. Sekcja, której zmiana nie dotyczy, dostaje samo „Nie dotyczy.”
   (bez odwołań do źródeł).
3. **Treść nadal wyłącznie ze źródeł.** Pracuj jak w trybie roboczym (Etapy
   1-5), a oznaczenia prowadź w **rejestrze pochodzenia** poza dokumentem:
   sekcja szablonu → źródła, pochodzenie danych, przyjęte założenia, luki ([wzór](../templates/source-register.md)).
   Oddaj go jako osobny plik.
4. **Luki rozstrzyga użytkownik, nie skill.** Przed wygenerowaniem pokaż listę
   wszystkich `OPEN` i `ASSUMPTION` i dla każdej pozycji poproś o decyzję:
   - (a) uzupełnienie brakującej informacji,
   - (b) zatwierdzenie założenia jako ustalenia,
   - (c) pominięcie elementu w dokumencie,
   - (d) neutralne sformułowanie w języku klienta, bez identyfikatorów
     (np. „Do ustalenia z Zamawiającym przed rozpoczęciem prac”).

   Założenia zatwierdzone w (b) wpisz w treść jako ustalenia. Gdy klient ma je jeszcze zatwierdzić,
   a szablon ma sekcję na założenia albo użytkownik zgodzi się ją dodać, użyj rozdziału „Założenia
   realizacji” z [klauzulą akceptacji](./acceptance-assumptions.md).

   Nigdy nie wypełniaj luki samodzielnie „typową” treścią. Jeśli użytkownik
   każe generować bez odpowiedzi, zastosuj (d), a gdy element bez tej
   informacji nie ma sensu - (c), i wypisz te miejsca pod dokumentem.
   Tak rozstrzygasz tylko detale bez wpływu na zakres. Istotna luka lub konflikt
   blokuje dokument końcowy do decyzji użytkownika ([zasady decyzji](decision-policy.md)).
5. **Status dokumentu** w metryczce wpisz taki, jaki wskaże użytkownik; nie
   nadawaj samodzielnie statusu „Zaakceptowany”.
6. **Weryfikacja:** oprócz zwykłej checklisty wykonaj sekcję F
   [checklisty końcowej](../checklists/final-review-checklist.md) i uruchom
   `check_client_version.py <dokument> --mode final` oraz
   `check_pt_quality.py <dokument> --mode final --register <rejestr>` ([kontrola źródeł](./source-check.md)).

## Tryb AUTO: cała praca na rekomendacjach

Stosuj [zasady decyzji](decision-policy.md). Każda rekomendacja AUTO ma stan PROPOSED.

Włącz, gdy użytkownik użyje prefiksu `AUTO:` albo poprosi wprost o realizację całości bez pytań
(„zrób całość”, „akceptuj rekomendacje”, „bez dopytywania”). Skill przechodzi Etapy 0-6 bez
zatrzymywania się, a każde pytanie rozstrzyga swoją rekomendacją:

1. Pytań z Etapów 1, 2 i 4 nie zadajesz. Wypisz je z rozstrzygnięciami w odpowiedzi (pkt 7), nigdy w dokumencie:
   do dokumentu trafia ich wynik, czyli założenie albo kwestia.
2. Pytanie z „Propozycją domyślną” wynikającą z materiałów lub bezpieczną i odwracalną → przyjmij ją
   jako `ASSUMPTION-NNN (AUTO)`. Pytanie bez takiej propozycji → `OPEN-NNN`. Nigdy nie zgaduj treści
   merytorycznej: zasady 1, 3, 6 i 7 obowiązują bez zmian.
3. Plan sekcji i plan diagramów z Etapu 4 realizuj w wersji rekomendowanej (diagram tam, gdzie spełnia
   kryterium).
4. Gdzie trafia wynik pytania:
   - **wersja dla klienta** (domyślnie, status „Roboczy” lub zgodny z szablonem): założenia do rozdziału „Założenia
     realizacji” (Z-NN), luki do „Kwestii do wyjaśnienia” (K-NN), a powiązania z `ASSUMPTION-NNN` i `OPEN-NNN` do rejestru,
   - **dokument końcowy:** tylko detale bez wpływu na zakres rozstrzygaj sam: (d) neutralne sformułowanie, a gdy
     element bez informacji nie ma sensu, (c) pominięcie,
   - **wersja robocza** (na prośbę): `OPEN-NNN` i `ASSUMPTION-NNN (AUTO)` w treści.
5. Zapis: jeśli jest szablon, `md-to-docx` z `--template` lub `--reference-doc`; potem Etap 6 w całości.
6. Zatrzymaj się tylko, gdy: brak materiałów źródłowych, szablon wspomniany, ale niedostępny, polecenie
   zostało odrzucone dwa razy, albo działanie wymaga zgody (usunięcie plików, wysyłka, publikacja).
   W trybie końcowym zatrzymuje też istotna luka lub konflikt: pokaż listę decyzji i nie twórz dokumentu końcowego.
7. Pod dokumentem wypisz **rejestr decyzji AUTO**: każde pytanie, przyjętą rekomendację i jej
   identyfikator, aby użytkownik mógł je potwierdzić lub odrzucić po fakcie.
