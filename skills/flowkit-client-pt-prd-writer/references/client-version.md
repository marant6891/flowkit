# Tryb „Wersja dla klienta”

Domyślny tryb wyniku: czysty dokument do przekazania klientowi, także gdy **nie wszystko jest rozstrzygnięte**. Ten plik
jest jedynym miejscem z zasadami tego trybu. Rozdział „Założenia realizacji” opisują
[założenia realizacji](./acceptance-assumptions.md).

Spis treści: Treść bez dopisków · Elementy kodu · Luki w treści · Kwestie do wyjaśnienia · Struktura · Rejestr
pochodzenia · Kontrola.

## Treść bez dopisków

W rozdziałach, tabelach, streszczeniu i podsumowaniach nie ma:

- `SRC-NNN`, `plik:linia`, kolumn „Źródło” i legendy oznaczeń,
- `ASSUMPTION-NNN`, `OPEN-NNN`, `Q-NNN`, `REC-NNN` i kodów stanów decyzji,
- „DO POTWIERDZENIA”, „Brak danych”, „Nie analizowano”, oznaczeń interpretacji, komentarzy i placeholderów.

**Zostają** identyfikatory wymagań (`FR-001`, `US-001` itd.) i konkrety techniczne ze źródeł, w tym przykłady
komunikatów JSON/XML i kontrakty API. Służą osobom technicznym po stronie klienta.

Bez dostępu do kodu opisz wpływ na obszary znane ze źródeł. To, czego nie sprawdzono, zapisz
jako kwestię K-NN tylko wtedy, gdy wymaga decyzji klienta.

## Elementy kodu

Ścieżki plików, nazwy funkcji i klas, identyfikatory z podkreśleniem (`build_map_summary`), klucze uprawnień
i konfiguracji (`home.dashboard`) oraz adresy stron (`/dashboard`) zastąp nazwą, którą zna klient („Pulpit”, „usługa
zestawienia liczników”, „uprawnienie Panel główny”). Szczegóły zapisz w rejestrze pochodzenia.

Wyjątek: przykłady komunikatów oraz sekcje o API, integracjach, kontraktach i modelu danych (z takim słowem
w nagłówku). Tam endpointy, pola i kody odpowiedzi są treścią dokumentu.

## Luki w treści

- Brakująca informacja to krótkie odwołanie: „Do ustalenia (K-03)”. W tabeli stoi tylko w komórce, której dotyczy.
- Element, który bez tej informacji nie ma sensu, opisz tylko w rozdziale „Kwestie do wyjaśnienia”.
- **Metryczka i streszczenie zarządcze są czyste:** bez K-NN, Z-NN, „Do ustalenia” i zdań o kwestiach. Nieznane pole
  metryczki to „Do wskazania”, zapisane w rejestrze i w odpowiedzi, bez K-NN. Streszczenie opisuje rozwiązanie.

## Kwestie do wyjaśnienia

Ostatni rozdział dokumentu (albo sekcja szablonu na otwarte tematy), w języku klienta. Zawsze tabela, także przy jednej
kwestii:

| Nr | Kwestia | Czego dotyczy | Potrzebna decyzja lub informacja | Kto decyduje |
|---|---|---|---|---|
| K-01 | Model rozliczeń | Rozdział 6, FR-003 | Czy obsługiwać rozliczenia miesięczne, roczne czy oba warianty | Zamawiający |

- „Kto decyduje” wpisuj tylko ze źródła, inaczej „Do wskazania”.
- Wewnętrzne obawy, ryzyka relacji z klientem i uwagi o jakości materiałów nie trafiają do dokumentu.
- Gdy są kwestie albo przyjęte założenia, przed tym rozdziałem jest rozdział „Założenia realizacji”. Pomiń go tylko na
  wyraźną prośbę użytkownika.
- Kwestia to luka, o której decyduje klient albo która wpływa na zakres. Pozostałe braki, np. brak dostępu do kodu lub
  szczegół nieustalony w zgłoszeniu, zapisz w rejestrze jako `OPEN-NNN` i podaj użytkownikowi w odpowiedzi.
- Bez kwestii wpisz „Brak otwartych kwestii.”

## Struktura

- **Szablon użytkownika** ma pierwszeństwo. Oba rozdziały końcowe dołącz w jego stylu albo wpisz do sekcji, które na nie
  przewiduje.
- **Szablon skrócony** jest już wersją dla klienta: wypełnij go.
- **Szablon pełny** jest wersją roboczą. Usuń „Materiały źródłowe” z legendą i kolumny „Źródło”, a rozdział 21 zastąp
  rozdziałami „Założenia realizacji” i „Kwestie do wyjaśnienia”.
- **Rysunki** generuj, sprawdzaj i osadzaj z `--mode final`. Wątpliwości, także z „Uwag do rysunku”, przenieś do kwestii.

## Rejestr pochodzenia

Treść nadal pochodzi wyłącznie ze źródeł. Plik `<nazwa-dokumentu>-rejestr-pochodzenia.md` ([wzór](../templates/source-register.md))
zawiera: element i sekcję ze źródłami `SRC-NNN`, pochodzenie danych, powiązania K-NN z `OPEN-NNN` i Z-NN z
`ASSUMPTION-NNN`, podstawę wyboru każdego założenia i stan decyzji. Nie przekazuj go klientowi.

## Kontrola

`check_client_version.py <dokument> --mode client` musi dać `PASS`. Trafienie popraw w dokumencie, nie w rejestrze. Skrypt
sprawdza oznaczenia, elementy kodu, metryczkę, odwołania K-NN i Z-NN, założenie dla każdej kwestii i klauzulę akceptacji.

- `--questions-heading "Tytuł"`, gdy szablon nazywa rozdział kwestii inaczej,
- `--no-assumptions`, gdy użytkownik zrezygnował z założeń.

Na prośbę oddaj z tej samej treści dwie wersje: roboczą dla zespołu i dla klienta.
