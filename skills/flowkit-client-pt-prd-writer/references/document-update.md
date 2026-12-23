# UPDATE - aktualizacja istniejącego PT/PRD

Włącz przy zmianie dokumentu, nowych ustaleniach lub odpowiedziach. Obowiązuje również w AUTO i przy aktualizacji
jednego rozdziału. Zachowaj tryb odbiorcy. Na komentarze recenzenta odpowiadasz według `<runtime>/procedures/review-comments.md`,
łącznie z akceptacją odpowiedzi przed zapisem (w AUTO bez czekania, z listą decyzji w odpowiedzi). Kroki poniżej dołącz
wtedy, gdy przyjęta poprawka zmienia wymaganie, zakres lub sposób działania w więcej niż jednym miejscu.

Poprawka samego rysunku i jego nazw ma [krótką ścieżkę](./diagram-engine.md#poprawka-makiety-lub-diagramu).

1. Wskaż bazę, wersję, rejestr oraz nowe materiały SRC. Przy kilku możliwych bazach ustal właściwą.
   Uruchom na bazie kontrole z Etapu 6 i zapisz wynik: to braki sprzed zmiany.
   Zachowaj oryginał. Edytuj kopię tego samego formatu. Nie odtwarzaj Worda z Markdown.
2. Przed edycją zapisz [plan i raport](../templates/change-report.md). Spisz wszystkie ID, ich powiązania
   i sekcje bez ID. Domyślna operacja to PRESERVE. Dla każdej zmiany podaj źródło, przyczynę, oczekiwany
   wynik i lokalizację. Użyj ADD, MODIFY, REMOVE (wyłącznie z podstawą), RESOLVE (zamknięcie kwestii)
   lub REVIEW (decyzja potrzebna przed zmianą). Oddziel stan aplikacji od zatwierdzonego celu.
3. Prześledź zależności w obie strony do wyczerpania wpływu. Sprawdź FR, NFR, US, kryteria, testy,
   integracje, dane, makiety, modele diagramów, macierz, K, Z i historię. Przy konflikcie lub wpływie
   poza wyraźnie dozwolonym zakresem pozostaw zależny fragment i zgłoś blokadę. Nie rozszerzaj zakresu w AUTO.
4. Edytuj wyłącznie zaplanowane miejsca. Zachowaj ID i numerację klienta. Nowym elementom nadaj wolne
   numery bez ponownego używania wycofanych ID. Zapisz następców w rejestrze. Nową wersję oznacz jako
   roboczą do akceptacji. Jeżeli zmiana jest już wdrożona w dokumencie, nie zmieniaj wersji ani historii.
5. Przez executor roli analyst lub verifier uruchom skrypt skilla
   `python <skill>/scripts/check_document_changes.py baza.docx wynik.docx`.
   Kod 4 oznacza podgląd JSON. Porównaj każdą różnicę z wcześniejszym planem i obejrzyj treść przed i po.
   Wskaż treść przez pozycję w pliku (dla Worda sprawdź akapit lub wiersz w XML). Nie zatwierdzaj automatycznie listy z podglądu. Cofnij różnice spoza zakresu w kopii.
6. W osobnym JSON zachowaj baseline (SHA-256 pliku bazowego) i listę changes w kolejności podglądu.
   Dla każdego zatwierdzonego wpisu zachowaj op, before i after oraz dopisz source (np. SRC-007)
   i reason (przyczyna z planu). RESOLVE zwykle odpowiada MODIFY lub REMOVE. PRESERVE nie ma wpisu.
   Pozycje liczone od 1 obejmują linie MD lub bloki Worda (akapit, struktura tabeli, wiersz,
   ustawienia sekcji i części pakietu). Wartości po pozycji to rodzaj i SHA-256. Brak strony to null.
   Uruchom ponownie z `--plan plan.json`. Kod 1 blokuje wydanie. Kod 0 potwierdza zgodność różnic
   z listą, nie potwierdza znaczenia zmiany ani prawdziwości SRC. Sprawdź je ręcznie.
7. Wykonaj Etap 6 (z regułą „Braki sprzed zmiany”) i [kontrolę aktualizacji](../checklists/update-review-checklist.md).
   Po każdej późniejszej edycji powtórz porównanie. Raport i plan pozostają wewnętrzne.

Kontrola jest celowo czuła na zapis Worda, także metadane, zmiany XML i przesunięcia powtarzalnych
wierszy. Przy masowych różnicach nie dopuszczaj zbiorczego wyjątku. Ogranicz zapis do zmienianych
części lub zgłoś niepełną kontrolę. Skrypt nie renderuje stron i nie śledzi zewnętrznych plików.
