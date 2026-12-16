# Wsparcie środowisk (EOL)

Spis treści: 1. Zasady oceny · 2. Języki i środowiska · 3. Systemy w obrazach bazowych · 4. Runnery CI i IaC

**Stan na: 2026-12-16.** Daty pochodzą z harmonogramów producentów. Przed oddaniem raportu porównaj datę stanu
z dzisiejszą. Gdy minęło ponad 6 miesięcy, oznacz wszystkie oceny wsparcia jako „do potwierdzenia”. Podaj
wtedy link <https://endoflife.date>. Ta tabela to jedyne źródło oceny EOL w skillu: nie oceniaj wersji z pamięci.

## 1. Zasady oceny

| Status | Kiedy |
|---|---|
| `Wspierana` | koniec wsparcia (ostatnia kolumna) za więcej niż 6 miesięcy |
| `Wkrótce EOL` | koniec wsparcia w ciągu 6 miesięcy |
| `EOL` | data końca wsparcia minęła |
| `UNKNOWN` | wersji nie ma w tabeli, wsparcie zależy od dostawcy albo data jest bliżej niż 3 miesiące od daty stanu |

- Zakres (`>=3.9`, `^18`) oceniaj po najniższej dopuszczonej wersji i dopisz to w uwagach.
- Moniker .NET (`net6.0`) oceniaj jak wersję .NET; `netstandard2.0` to nie środowisko, oznacz „nie dotyczy”.
- Wersja środowiska w obrazie bazowym (np. `python:3.9-slim`) podlega tej samej ocenie co wersja w repozytorium.

## 2. Języki i środowiska

| Środowisko | Wersja | Koniec wsparcia | Uwagi |
|---|---|---|---|
| Python | 3.9 | 2025-10 | EOL |
| Python | 3.10 | 2026-10 | EOL |
| Python | 3.11 | 2027-10 | tylko poprawki bezpieczeństwa |
| Python | 3.12 | 2028-10 | tylko poprawki bezpieczeństwa |
| Python | 3.13 | 2029-10 | |
| Python | 3.14 | 2030-10 | |
| Node.js | 18 | 2025-04-30 | EOL |
| Node.js | 20 | 2026-04-30 | EOL |
| Node.js | 22 | 2027-04-30 | LTS w utrzymaniu |
| Node.js | 24 | 2028-04-30 | LTS |
| Node.js | wersje nieparzyste (19, 21, 23, 25) | około 6 miesięcy po wydaniu | nie do produkcji |
| .NET | 6, 7 | 2024 | EOL |
| .NET | 8 (LTS) | 2026-11-10 | EOL |
| .NET | 9 (STS) | 2026-11-10 | EOL |
| .NET | 10 (LTS) | 2028-11 | |
| .NET Framework | 4.5.2, 4.6, 4.6.1 | 2022-04-26 | EOL |
| .NET Framework | 4.6.2-4.8.1 | razem z systemem Windows | `UNKNOWN`, gdy system nieznany |
| Java | 8, 11, 17, 21, 25 (LTS) | zależy od dostawcy JDK | `UNKNOWN`; dopisz dostawcę z `java -version`; wersje inne niż LTS: EOL po wydaniu następnej |
| Go | 1.26, 1.27 | wspierane dwie najnowsze wersje | 1.25 i starsze: EOL |
| Ruby | 3.2 | 2026-03-31 | EOL |
| Ruby | 3.3 | 2027-03-31 | |
| Ruby | 3.4 | 2028-03-31 | |
| PHP | 8.1 | 2025-12-31 | EOL |
| PHP | 8.2 | 2026-12-31 | Wkrótce EOL (do potwierdzenia) |
| PHP | 8.3 | 2027-12-31 | |
| PHP | 8.4 | 2028-12-31 | |

## 3. Systemy w obrazach bazowych

| System | Wersja | Koniec wsparcia | Uwagi |
|---|---|---|---|
| Debian | 11 bullseye | 2026-08-31 (LTS) | EOL |
| Debian | 12 bookworm | 2028-06-30 (LTS) | |
| Debian | 13 trixie | 2030 | |
| Ubuntu | 20.04 | 2025-05 | EOL (bez płatnego wsparcia) |
| Ubuntu | 22.04 | 2027-04 | |
| Ubuntu | 24.04 | 2029-04 | |
| Alpine | 3.20 i starsze | 2026-04 i wcześniej | EOL |
| Alpine | 3.21 | 2026-11 | EOL |
| Alpine | 3.22 | 2027-05 | |
| Alpine | 3.23 | 2027-11 | |

Obraz bez tagu lub z tagiem `latest` nie ma oceny wersji: ustalenie higieny „przypnij tag lub digest”.

## 4. Runnery CI i IaC

| Składnik | Wersja | Koniec wsparcia | Uwagi |
|---|---|---|---|
| GitHub Actions `ubuntu-20.04` | runner | 2025-04 | EOL, zadania nie startują |
| GitHub Actions `ubuntu-22.04`, `ubuntu-24.04` | runner | wspierane | |
| Terraform | 0.x | brak wsparcia | EOL; 1.x: `UNKNOWN` (brak formalnego harmonogramu) |
| Kubernetes | wersja z `kubeVersion` | wspierane trzy najnowsze wersje | `UNKNOWN` bez danych o klastrze |
