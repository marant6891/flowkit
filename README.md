# FlowKit

[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/marant6891/flowkit/badge)](https://securityscorecards.dev/viewer/?uri=github.com/marant6891/flowkit)

Biblioteka skilli i agentów AI dla **analityków biznesowo-systemowych** i **inżynierów DevOps**. FlowKit prowadzi od materiału wejściowego (brief, transkrypcja, logi, kod, manifesty) do zweryfikowanego rezultatu: dokumentu PT/PRD w szablonie klienta, podsumowania spotkania, raportu postmortem, skryptu SQL albo zwalidowanej konfiguracji.

Zasady, na których opiera się całe rozwiązanie:

- **Brak źródła = brak treści.** Fakty mają wskazane źródło, a luki są oznaczane (`DO POTWIERDZENIA`, `OPEN-NNN`), nie uzupełniane „typowymi” treściami.
- **Statusy zgodne z tym, co faktycznie wykonano.** Sprawdzenie, którego nie uruchomiono, ma status `NOT_RUN`, nigdy `PASS`.
- **Praca lokalna i kontrolowana.** Agenci uruchamiają polecenia przez lokalny executor zgodnie z uprawnieniami roli. Niektóre operacje, np. publikacja PR, korzystają z sieci.
- **Decyzje ryzykowne należą do człowieka.** Wdrożenia, usuwanie, commit, push i publikacja zawsze czekają na zgodę.

Wersja: **1.11.4** · Licencja: [MIT](LICENSE) · Historia zmian: [CHANGELOG.md](CHANGELOG.md)

---

**Wersje.** Numer u góry pochodzi z manifestu wtyczki. Skille mają własne wersje. `UPDATE` i `REVIEW CLIENT`
wymagają PT/PRD Writer 3.22, czyli FlowKit 1.11.2 lub nowszego. Zmiany przed wydaniem przetestujesz
z [instalacji z gałęzi develop](DEVELOPMENT.md).

## Spis treści

1. [Szybki start](#szybki-start)
2. [Wymagania](#wymagania)
3. [Skille](#skille)
4. [Agenci](#agenci)
5. [Jak to działa](#jak-to-działa)
6. [Konfiguracja](#konfiguracja)
7. [Bezpieczeństwo i ograniczenia](#bezpieczeństwo-i-ograniczenia)
8. [Obsługiwane platformy](#obsługiwane-platformy)
9. [Instalacja](#instalacja)
10. [Aktualizacja](#aktualizacja)
11. [Rozwiązywanie problemów](#rozwiązywanie-problemów)
12. [Rozwój i współtworzenie](#rozwój-i-współtworzenie)

**Praktyczne użycie:** gotowe polecenia dla każdego skilla i agenta (jakie źródła wskazać, jak opisać oczekiwany wynik, co dostaniesz) - [docs/USAGE.md](docs/USAGE.md).

**Prosty język (PL i EN):** wszystkie skille i agenci piszą według jednego standardu - [runtime/procedures/plain-language.md](runtime/procedures/plain-language.md).

---

## Szybki start

Claude Code, instalacja jako wtyczka (skille, agenci, runtime i hook bezpieczeństwa):

```bash
claude plugin marketplace add marant6891/flowkit
```

```bash
claude plugin install flowkit@flowkit
```

Uruchom głównego agenta - orkiestrator - w katalogu projektu. W instalacji przez wtyczkę jego nazwa ma prefiks wtyczki:

```bash
claude --agent flowkit:flowkit-orchestrator
```

Aby każda sesja w projekcie startowała od orkiestratora, ustaw go jako domyślnego agenta (patrz [Główny agent](#główny-agent)).

Przykładowe zadania:

```text
Przygotuj dokument PT na podstawie materiałów z folderu materialy/ w szablonie szablon-klienta.dotx.
Podsumuj spotkanie z pliku spotkanie.vtt i przygotuj mail do klienta.
DEVOPS: przygotuj Dockerfile dla aplikacji i zwaliduj go.
AUTO: BA: przygotuj backlog z przypadkami testowymi z dokumentu wymagania.docx.
TEST: przygotuj przypadki testowe do PT z materialy/PT-reset-hasla.docx.
GRILL: przepytaj mnie z planu migracji w docs/plan-migracji.md.
DEV: zrealizuj zgłoszenie z docs/zgloszenia/ZW-142.md.
```

Orkiestrator sam rozpoznaje rodzaj zadania i wybiera skill lub subagenta. Optymalne polecenia ze wskazaniem źródeł i oczekiwanego wyniku dla każdego skilla: [**FlowKit w praktyce**](docs/USAGE.md). Instalacja dla VS Code Copilot i instalacja ręczna: [Instalacja](#instalacja).

---

## Wymagania

| Składnik | Wymagany do | Instalacja |
|---|---|---|
| Python 3.10+ | executor, hook, skrypty skilli | wymagany |
| `python-docx` | zapis i kontrola Worda, od wersji 1.2 także tworzenie komentarzy w `REVIEW CLIENT` | `python -m pip install "python-docx>=1.2"` |
| `pyyaml` | silnik diagramów skilla PT/PRD | `pip install pyyaml` |
| Pandoc | alternatywny silnik DOCX bez szablonu | `winget install JohnMacFarlane.Pandoc` |
| mermaid-cli | diagramy mermaid w DOCX | `npm install -g @mermaid-js/mermaid-cli` |
| Playwright lub CairoSVG | konwersja SVG → PNG | `pip install playwright` + `playwright install chromium` |
| LibreOffice | opcjonalny podgląd PDF (`--pdf`) | pakiet systemowy |
| `pypdf` | odczyt PDF | `pip install pypdf` |
| `Pillow` | makiety: odczyt wyglądu aplikacji ze zrzutu i kontrola zasłaniania | `pip install Pillow` |
| Presidio i polski model spaCy | opcjonalne rozpoznawanie imion, nazwisk i miejsc w anonimizacji (`pii-anonymize`); bez nich działają reguły | `pip install presidio-analyzer spacy` + `python -m spacy download pl_core_news_lg` |
| Walidatory DevOps i bezpieczeństwa | agenci Validator i Verifier | `terraform`, `tflint`, `hadolint`, `helm`, `kubeconform`, `conftest`, `kyverno`, `yamllint`, `actionlint`, `zizmor`, `shellcheck`, `semgrep` (reguły lokalne), `osv-scanner`, `gitleaks`, Docker - według potrzeb |

Brak opcjonalnego narzędzia nie przerywa pracy: odpowiednie sprawdzenie dostaje status `NOT_RUN`, a agent podaje polecenie instalacji. Stan środowiska pokazuje `doctor` (patrz [Diagnoza](#diagnoza-doctor)).

Opcjonalnie środowisko przygotuje polecenie `env-setup` (rola orchestrator). Bez `--confirm` pokazuje tylko plan
z identyfikatorem. Instalacja rusza dopiero po zgodzie: to samo polecenie z `--confirm <id>`.

```powershell
python runtime/flowkit_exec.py --role orchestrator -- env-setup --project --flowkit docs
```

`--project` tworzy albo używa `.venv` w katalogu roboczym i instaluje zależności projektu (`requirements*.txt`
albo `pyproject.toml`). `--flowkit docs|pii|all` instaluje biblioteki FlowKit z `runtime/requirements/`.

---

## Skille

Wszystkie skille mają prefiks `flowkit-`. Skill uruchamia się automatycznie, gdy prośba pasuje do jego opisu, albo przez orkiestrator.

### Analiza biznesowa i systemowa

| Skill | Wersja | Opis | Ścieżka |
|---|---|---|---|
| **flowkit-client-pt-prd-writer** | `3.27` | Tworzy skrócony lub pełny PT/PRD w szablonie klienta, z kryteriami odbioru, scenariuszami, makietami i diagramami. Sprawdza źródła, aktualizuje kopię dokumentu i przygotowuje recenzję przed akceptacją. [Przykłady poleceń](docs/USAGE.md#4-ptprd-dla-klienta-flowkit-client-pt-prd-writer) | [Instrukcja skilla](skills/flowkit-client-pt-prd-writer/SKILL.md) |
| **flowkit-requirements-workshop** | `1.4` | Interaktywny warsztat wymagań prowadzony krok po kroku: koncepcja, zakres, wymagania biznesowe (role, procesy, reguły, user stories Given-When-Then) i techniczne (integracje, dane, NFR), ryzyka i plan testów, a na końcu docelowy PT/PRD przez `flowkit-client-pt-prd-writer`. Każda faza zatwierdzana przez użytkownika, bez trybu AUTO; stan w pliku warsztatu, który można wznowić. | [`skills/flowkit-requirements-workshop/`](skills/flowkit-requirements-workshop/) |
| **flowkit-client-message-editor** | `1.4` | Redakcja szkicu e-maila lub wiadomości (Teams, Slack) do klienta: ton, struktura, jedna prośba z terminem, bez nowych faktów i zobowiązań. Tryb `ZWYKŁY` albo `DUPOKRYTKA` (potwierdzenie na piśmie: ponumerowane fakty z datami, decyzje, zakres, ryzyka, zależności od klienta, prośba o potwierdzenie do daty). Wynik w pliku `mail-…md`. Kontrola `check_message.py`. | [`skills/flowkit-client-message-editor/`](skills/flowkit-client-message-editor/) |
| **flowkit-client-solution-docs-writer** | `1.6` | Dokumentacja gotowego rozwiązania z jego kodu: **pomoc dla użytkownika końcowego** (help, podręcznik, szybki start, FAQ), instrukcja administratora albo dokumentacja techniczna. Najpierw brief w oknie pytań: typ dokumentu, odbiorca (rola, poziom wiedzy), kod rozwiązania (repozytorium, moduł, wersja) i szablon Word. Inwentaryzacja kodu z perspektywy roli (ekrany, pola, walidacje, komunikaty, uprawnienia, flagi), plan do akceptacji, tematy-zadania krok po kroku w języku odbiorcy, zapis `.docx` w stylach szablonu, tryby roboczy, dla klienta i końcowy. Pełna struktura rozdziału modułu (układ ekranu z legendą, wszystkie opcje, słownik kolumn, statusy, zakładki), katalog opcji z kontrolą pokrycia `check_coverage.py` i rysunki z silnika diagramów. Domyślnie dokument dla klienta bez dopisków (`make_client_version.py`, pochodzenie w osobnym rejestrze). Kontrola `check_user_docs.py`. | [`skills/flowkit-client-solution-docs-writer/`](skills/flowkit-client-solution-docs-writer/) |
| **flowkit-client-meeting-recap** | `1.7` | Z transkrypcji (`.vtt`, `.docx`, `.txt`) dwa osobne pliki: wewnętrzny radar ryzyk z cytatami jako dowodami oraz szkic maila do klienta z decyzjami, zadaniami i właścicielami potwierdzonymi w rozmowie oraz prośbą o korekty w ustalonym oknie. | [`skills/flowkit-client-meeting-recap/`](skills/flowkit-client-meeting-recap/) |

### Dane i SQL

| Skill | Wersja | Opis | Ścieżka |
|---|---|---|---|
| **flowkit-sql-data-assistant** | `1.6` | Zapytania, raporty analityczne i skrypty poprawy danych. Bazy: PostgreSQL, SQL Server, Oracle, MySQL i MariaDB. Tryby: `READ_ONLY`, `ANALYTICS_REPORT`, `DATA_INVESTIGATION` i `DATA_REPAIR`. Raporty: karta raportu z definicjami miar, funkcje okna, porównania okresów, rankingi, kohorty i kontrola spójności. Zmiany danych: transakcja, kontrola liczby rekordów, domyślne `ROLLBACK`, zachowanie poprzednich wartości i skrypt odtworzenia. Nigdy nie łączy się z bazą. | [`skills/flowkit-sql-data-assistant/`](skills/flowkit-sql-data-assistant/) |

### Ochrona danych osobowych

| Skill | Wersja | Opis | Ścieżka |
|---|---|---|---|
| **flowkit-pii-guard** | `1.1` | Praca na danych osobowych bez pokazywania ich modelowi. Lokalna anonimizacja (`pii-anonymize`): Presidio z polskim modelem spaCy oraz reguły z sumami kontrolnymi dla PESEL, NIP, REGON, dowodu, IBAN i kart, a także e-maile, telefony, adresy, kolumny CSV/XLSX i słownik użytkownika. Agent widzi tylko spójne pseudonimy `PII_TYP_NNN`. Prawdziwe wartości w gotowym SQL, mailu lub DOCX podstawia lokalnie `pii-restore`, a `pii-scan` pokazuje ryzyko resztkowe bez wartości. Tryb `FLOWKIT_PII=strict` (domyślny), `off` albo `disabled` (ochrona wyłączona). | [`skills/flowkit-pii-guard/`](skills/flowkit-pii-guard/) |

### DevOps i SRE

| Skill | Wersja | Opis | Ścieżka |
|---|---|---|---|
| **flowkit-devops-sre-review** | `1.3` | Przegląd niezawodności usługi na podstawie plików: SLI/SLO i error budget, alerty, metryki RED/USE, sondy, requests i limits, HPA i PDB, backup i RPO/RTO, GitOps (Argo CD, Flux), koszt (FinOps). Ustalenia z dowodem `plik:linia`, rekomendacje z sygnałem, progiem i uzasadnieniem. | [`skills/flowkit-devops-sre-review/`](skills/flowkit-devops-sre-review/) |
| **flowkit-devops-security-audit** | `1.3` | Szybki audyt bezpieczeństwa wskazanego repozytorium. Zestawienie wersji skryptem tylko do odczytu: środowiska, menedżery pakietów, zależności z plików lock, obrazy bazowe, GitHub Actions, Terraform i Helm. Zainstalowane narzędzia i koniec wsparcia (EOL). Podatności (CVE) bibliotek bezpośrednich i przechodnich według OSV.dev, bez instalowania narzędzi, oraz z lokalnych narzędzi (`npm audit`, `pip-audit`, `osv-scanner`, `trivy fs`). Przegląd konfiguracji agentów AI w repozytorium (`.claude/`, `.mcp.json`, `CLAUDE.md`). Naprawy `P1`/`P2`/`P3` z wersją docelową i ryzykiem łamiących zmian. Raport Markdown i czytelny HTML. Bez CVE z pamięci; brak narzędzia to `NOT_RUN`. | [`skills/flowkit-devops-security-audit/`](skills/flowkit-devops-security-audit/) |
| **flowkit-devops-incident-postmortem** | `1.6` | Bezobwiniający raport postmortem: klasyfikacja SEV, oś czasu, łańcuch przyczyn (Trigger, Amplifier, Detection/Process Gap, 5 Whys), komunikacja i działania PREVENT/DETECT/MITIGATE. | [`skills/flowkit-devops-incident-postmortem/`](skills/flowkit-devops-incident-postmortem/) |

Nowy skill zaczyna się od wzorca [`skills/_template/`](skills/_template/) - patrz [Rozwój i współtworzenie](#rozwój-i-współtworzenie).

---

## Agenci

### Główny agent

**`flowkit-orchestrator`** to jedyny agent, z którym się rozmawia. Rozpoznaje zadanie, wybiera skill, pracuje w pętli 3x3 (najwyżej 3 kroki, podsumowanie, decyzja użytkownika) i deleguje pracę do 9 subagentów. Subagentów nie wybiera się ręcznie.

| Platforma | Jak jest widoczny |
|---|---|
| Claude Code | `claude --agent flowkit-orchestrator` (wtyczka: `flowkit:flowkit-orchestrator`). Domyślny agent projektu: `install.ps1 -SetDefaultAgent` / `install.sh --set-default-agent` zapisuje `"agent": "flowkit-orchestrator"` w `.claude/settings.json` bieżącego projektu; w instalacji przez wtyczkę wpisz tam `flowkit:flowkit-orchestrator`. Lista `/agents` pokazuje także subagentów - Claude Code nie pozwala ich ukryć. |
| VS Code Copilot | Na liście wyboru agentów jest tylko `flowkit-orchestrator`. Subagenci mają `user-invocable: false`: są ukryci, a orkiestrator może ich wywołać (lista w polu `agents`). |

### Subagenci

| Agent | Uprawnienia | Zadanie |
|---|---|---|
| **flowkit-analyst** | odczyt, edycja, dokumenty | Wymagania, proces, analiza wpływu, backlog, przypadki testowe, scenariusze testów manualnych frontu, gotowe treści zgłoszeń Jira/Azure DevOps oraz UAT na dokumentach Word, Excel, PDF i tekstowych |
| **flowkit-code-analyzer** | tylko odczyt | Analiza kodu i zależności z rozróżnieniem faktów i hipotez |
| **flowkit-planner** | tylko odczyt | Plan iteracji z etykietami ryzyka i szacunkiem pracy |
| **flowkit-product-owner** | tylko odczyt | User stories, kryteria akceptacji, ADR |
| **flowkit-implementer** | edycja, testy | Jeden atomowy krok zmiany z samokontrolą diffa |
| **flowkit-verifier** | tylko odczyt, testy | Weryfikacja kodu w 9 wymiarach (bez testów `[NOT VERIFIED]`), niezależny audyt dokumentów klienckich (`DOC-AUDIT:`), zmian w skillach/agentach (`SKILL-AUDIT:`), defensywny audyt bezpieczeństwa OWASP i testów frontu (`QA-AUDIT:`) oraz przegląd planu i przypadków testowych (`TEST-AUDIT:`), bramka jakości zmiany deweloperskiej (`CHANGE-AUDIT:`) |
| **flowkit-devops** | edycja, bez wykonywania poleceń | CI/CD, Docker, Kubernetes, IaC, chmura; polecenia zmieniające środowisko tylko jako propozycja `REQUIRES APPROVAL` |
| **flowkit-diagnostics** | tylko odczyt | Logi, stan klastra i kontenerów, runbooki |
| **flowkit-validator** | tylko odczyt, walidatory | Statyczna walidacja Terraform, Dockerfile, compose, Helm, Kubernetes YAML, CI, skryptów i JSON; bez wdrażania i dostępu do klastra |

Definicje źródłowe są w [`agents/*_agent.md`](agents/), kontrakty niezależne od platformy w [`agents/core/`](agents/core/), a pliki instalowane u użytkownika w [`agents/adapters/`](agents/adapters/) (generowane przez `python scripts/build_agents.py`).

### Prefiksy orkiestratora

Prefiksy są opcjonalne - bez nich orkiestrator sam dobiera działanie i podaje je w linii `Mode:`. Można je łączyć: `PLAN: LOG: zadanie`, `AUTO: BA: zadanie`.

| Prefiks | Działanie |
|---|---|
| `ANALYZE:` · `VERIFY:` · `PLAN:` · `SPEC:` | zaczyna od Analyzera, Verifiera, Plannera albo PM |
| `GRILL:` / `PRZEPYTAJ:` | przepytanie z planu, decyzji lub dokumentu: rundy pytań według zależności z rekomendacjami, fakty sprawdzane w źródłach, na końcu ustalenia do potwierdzenia |
| `BA:` · `QA:` · `TEST:` · `UAT:` · `DEVOPS:` · `DIAG:` · `SQL:` | analityk, testy manualne frontu i audyt OWASP (`QA:`), przypadki testowe z przeglądem `TEST-AUDIT:` (`TEST:`), przygotowanie UAT (`UAT:`), DevOps, diagnostyka albo skill SQL |
| `PII:` | najpierw lokalna anonimizacja materiałów, praca na pseudonimach `PII_TYP_NNN`, prawdziwe dane podstawione na końcu przez `pii-restore`; łączy się z innymi, np. `PII: SQL: zadanie` |
| `WARSZTAT:` / `WORKSHOP:` | interaktywny warsztat wymagań: od pomysłu przez część biznesową i techniczną do docelowego PT/PRD, z zatwierdzeniem każdej fazy |
| `DRY:` | pokazuje plan i czeka na potwierdzenie |
| `LOG:` | zapisuje iteracje w `AGENT_LOG.md` |
| `WZNÓW:` / `RESUME:` | wznowienie przerwanego zadania z poprzedniej sesji, np. `WZNÓW: ZW-201`. Agent znajduje plik zadania w `agent-context/`, pokazuje stan i sprawdza, co się zmieniło od ostatniego wpisu. Nieaktualne wyniki (np. bramka po zmianie kodu) wracają do powtórki, a praca toczy się dalej w tym samym pliku |
| `DEV:` / `ZMIANA:` | zmiana w kodzie ze zgłoszenia lub dokumentacji: temat, rozwiązanie, standardy, plan, zmiana i obowiązkowe testy. Bramka jakości `CHANGE-AUDIT:` cofa każdy błąd do etapu, który go spowodował. Potem odbierasz każde kryterium, a commit powstaje dopiero po odbiorze. Mała zmiana (do 3 plików i 2 kryteriów) idzie lżejszym profilem `DEV-S`, z tymi samymi testami, bramką i odbiorem. Gdy bramki nie sprawdził osobny Verifier (`SELF-REVIEW`), najpierw pytamy, czy ją akceptujesz |
| `SHIP:` | po weryfikacji i zgodzie: gałąź, commit, push, PR |
| `FAST:` / `STRICT:` | wymusza tryb ryzyka (patrz niżej) |
| `AUTO:` | realizuje całe zadanie na rekomendacjach i oddaje listę przyjętych decyzji |

---

## Jak to działa

### Tryby ryzyka

| Tryb | Kiedy | Zachowanie |
|---|---|---|
| `FAST` | prosta zmiana w jednym pliku, pytanie, podsumowanie | bez subagentów i pośrednich checkpointów; jedno podsumowanie |
| `STANDARD` | typowe zadania | iteracje po 3 kroki z checkpointem |
| `STRICT` | produkcja, migracje, dane, uprawnienia, operacje nieodwracalne (wybierany automatycznie) | zgoda przed każdym krokiem średniego i wysokiego ryzyka, weryfikacja po każdej zmianie, rollback ustalony przed zmianą |

Żaden tryb, także `AUTO`, nie pomija zgody na kroki wysokiego ryzyka, usuwanie, dostarczenie i publikację.

### Dokumenty klienta

| Cel | Przykład polecenia | Wynik |
|---|---|---|
| Nowy dokument | Przygotuj PT z briefu w szablonie klienta. | Domyślnie wersja dla klienta z osobnym rejestrem pochodzenia. |
| [UPDATE](skills/flowkit-client-pt-prd-writer/references/document-update.md) | Zaktualizuj PT 1.0 według decyzji ze spotkania. Zachowaj ID. | Kopia, plan wpływu i porównanie zmian z bazą. |
| [REVIEW CLIENT](skills/flowkit-client-pt-prd-writer/references/review-client.md) | Sprawdź PT przed wysłaniem. Wskaż sprzeczności i pytania do klienta. | Raport i pytania w Markdown. Dla DOCX także kopia z komentarzami. |
| [Odpowiedzi na komentarze](runtime/procedures/review-comments.md) | Oceń uwagi klienta w pliku Word. | Propozycje odpowiedzi. Po akceptacji kopia ze zmianami i odpowiedziami w wątkach. |

`UPDATE` i `REVIEW CLIENT` opisują zadania skilla. Możesz je zlecić własnymi słowami.
Recenzent sprawdza, czy test rzeczywiście potwierdza wymaganie. Skrypt sprawdza kompletność tej oceny.
Wynik kontroli formy dokumentu nie rozstrzyga o gotowości do akceptacji.

**Przygotowanie nowego dokumentu z orkiestratorem**

1. Agent pyta o znane źródła danych do przygotowania i weryfikacji dokumentu (w trybie `AUTO` pracuje na dostarczonych materiałach).
2. Czyta materiały i szablon poleceniem `read-document` (Word, Excel, PDF, tekst, kod źródłowy; duże pliki partiami).
3. Pisze treść w Markdown według zasad skilla: tylko ze źródeł, zwięźle, z oznaczonymi lukami, prostym językiem.
   Przed oddaniem sprawdza tekst poleceniem `plain-check` (patrz [Prosty język](#prosty-język)).
4. Zapisuje DOCX poleceniem `md-to-docx` na kopii szablonu klienta - dokument ma komplet jego stylów, numerację, nagłówki i stopki. `--template` i `--reference-doc` zachowują stronę tytułową i metryczkę, `--set POLE=WARTOŚĆ` wypełnia pola szablonu, diagramy mermaid i SVG trafiają do dokumentu jako PNG.
5. Konwerter ponownie otwiera wynik i porównuje jego strukturę ze źródłem (`Kontrola DOCX: PASS/FAIL`); opcjonalnie tworzy podgląd PDF.
6. Przed przekazaniem dokumentu końcowego lub wersji dla klienta `flowkit-verifier` wykonuje niezależny audyt `DOC-AUDIT:`. Audyt widzi tylko materiały źródłowe, dokument i checklistę skilla. Sprawdza pokrycie w źródłach, brak bagatelizowania pracochłonności, prosty język oraz spójność stylu i tabel. Sprzeczności między źródłami oraz między dokumentem a źródłami zgłasza jako `CONTRADICTION-NNN` z cytatami obu stron.
7. Gdy dokument wraca z recenzji, czyta komentarze i śledzone zmiany (`read-comments`), ocenia każdy komentarz i po akceptacji użytkownika zapisuje w kopii pliku poprawki jako śledzone zmiany oraz odpowiedzi w wątkach (`answer-comments`). Zasady: [review-comments.md](runtime/procedures/review-comments.md).

Szczegóły: [docx-engine.md](skills/flowkit-client-pt-prd-writer/references/docx-engine.md).

### Prosty język

Tekst dla ludzi (dokumenty, maile, podsumowania, raporty) w języku polskim i angielskim spełnia standard
[runtime/procedures/plain-language.md](runtime/procedures/plain-language.md). Standard opiera się na zaleceniach
gov.pl (prosty język), Obserwatorium Językowego UW (korpomowa) i artykule o kalkach składniowych z Magazynu PAN.
Dla angielskiego korzysta z Federal Plain Language Guidelines i GOV.UK Style Guide.

- Najważniejsze na początku, zdania do 20 słów (EN: 25), czasowniki zamiast „dokonać zmiany”.
- Bez korpomowy („zaparkować”, „zaadresować”, „na ten moment”) i kalk składniowych („To, co…, to…”).
- W angielskim bez fałszywych przyjaciół (*actual*, *eventually*, *realize*).

Polecenie executora `plain-check <plik> [--strict] [--lang pl|en] [--audience user]` sprawdza około 60 reguł.
Czyta `.md`, `.txt`, `.docx` i `.pdf`, a terminy projektu bierze ze słownika w `flowkit-project.md`. Tryb roboczy
zgłasza ostrzeżenia, a `--strict` blokuje wynik przy błędach. Kalki są zawsze ostrzeżeniem. Szyk zdania i stronę
bierną ocenia autor oraz verifier w audycie `DOC-AUDIT:`. Redaktor maili i skill dokumentacji rozwiązania sprawdzają
prosty język własnymi skryptami (`check_message.py`, `check_user_docs.py`).

### Dane osobowe

```
dane-wrazliwe/ (surowe pliki) ──pii-anonymize──► dane-anon/ (pseudonimy) ──► agent: SQL, mail, dokument z PII_TYP_NNN
        ▲                                                                                        │
        └───────────── dane-wrazliwe/_przywrocone/ (prawdziwe dane) ◄──pii-restore───────────────┘
                       sejf pseudonimów: ~/.flowkit/pii-vault/ (poza projektem)
```

Anonimizacja jest na żądanie: włączasz ją prefiksem `PII:` albo kładąc pliki w `dane-wrazliwe/`. Zwykłe zapytania
SQL, sprawdzanie danych i zestawienia agent robi na materiale, który mu dajesz, bez próśb o przeniesienie plików.

1. Surowe pliki z danymi osobowymi kładziesz w `dane-wrazliwe/` (inny katalog: `FLOWKIT_PII_ZONE`).
2. `pii-anonymize` lokalnie tworzy kopie w `dane-anon/`. Ta sama wartość ma zawsze ten sam pseudonim, np.
   `PII_PESEL_001`, więc agent widzi powiązania między plikami i wierszami. Do modelu trafiają tylko liczby.
3. Agent pracuje wyłącznie na kopiach. Hook i executor blokują mu odczyt strefy i sejfu (także `Read`, `Grep`,
   `Glob`, `git add`, `md-to-docx`), a `rg` i `grep` pomijają strefę.
4. Gdy wynik ma zawierać prawdziwe dane, `pii-restore` zapisuje nowy plik w `dane-wrazliwe/_przywrocone/`
   (SQL z podwojonymi apostrofami, DOCX z zakodowanymi znakami). Ten plik sprawdzasz i używasz sam.
5. Gdy zadanie wymaga samych wartości (np. literówki w nazwiskach), uruchamiasz sesję z `FLOWKIT_PII=off`.
   Sejf pozostaje zablokowany, a dziennik audytu oznacza każde polecenie `"pii_mode": "off"`.

Bez Presidio imiona i nazwiska w wolnym tekście są rozpoznawane tylko po formach grzecznościowych, w kolumnach
i ze słownika `dane-wrazliwe/_slownik.txt`: `pii-anonymize` mówi o tym wprost (`NOT_RUN`). Szczegóły:
[skill flowkit-pii-guard](skills/flowkit-pii-guard/SKILL.md).

### Infrastruktura

Diagnostics zbiera dowody → DevOps przygotowuje zmianę w plikach → Validator uruchamia statyczne walidatory → użytkownik zatwierdza wdrożenie i wykonuje je sam lub przez zatwierdzony pipeline → Diagnostics sprawdza efekt. Agenci przekazują sobie jeden blok `HANDOFF` z objawami, dowodami, hipotezami, planem walidacji i wynikiem ([devops-loop.md](runtime/procedures/devops-loop.md)).

### Statusy

Wszyscy agenci i raporty używają tych samych statusów: `PASS` (sprawdzone, zaliczone), `FAIL` (sprawdzone, niezaliczone), `NOT_RUN` (nie wykonano - brak narzędzia, dostępu lub warunku wstępnego), `UNKNOWN` (za mało danych), `BLOCKED` (zatrzymane przez brak uprawnień lub zależność).

---

## Konfiguracja

| Ustawienie | Gdzie | Do czego służy |
|---|---|---|
| `flowkit-project.md` | katalog główny projektu | zasady projektu czytane przez orkiestrator na starcie; wzór: [`docs/flowkit-project.template.md`](docs/flowkit-project.template.md) |
| `agent-context/PROJECT_MEMORY.md` | katalog główny projektu, poza gitem | pamięć projektu: decyzje (`PDEC`), otwarte kwestie (`POPEN`) i wzorce (`PAT`) przenoszone między zadaniami; orkiestrator czyta pasujące wpisy na starcie i dopisuje nowe tylko za Twoją zgodą; plik można poprawiać ręcznie |
| `FLOWKIT_EXTRA_PATHS` | zmienna środowiskowa | dodatkowe katalogi poza projektem, z których agenci mogą czytać (rozdzielone `;` w Windows, `:` w Linux/macOS) |
| `~/.flowkit/allow.json` | katalog domowy (inna ścieżka: `FLOWKIT_ALLOW_FILE`) | polecenia spoza listy roli, które świadomie pozwalasz agentom wykonywać (`commands`), oraz stały tryb ochrony danych osobowych (`"pii": "strict"`, `"off"` albo `"disabled"`) |
| `FLOWKIT_PII` | zmienna środowiskowa | `strict` (domyślnie): agenci nie czytają strefy danych wrażliwych; `off`: czytają ją, a audyt to oznacza; `disabled`: ochrona danych osobowych wyłączona (bez anonimizacji i poleceń `pii-*`); ma pierwszeństwo przed kluczem `"pii"` w `~/.flowkit/allow.json`, instrukcja: [docs/USAGE.md](docs/USAGE.md#jak-wyłączyć-ochronę-danych-osobowych) |
| `FLOWKIT_PYTHON` | zmienna środowiskowa | interpreter albo katalog środowiska wirtualnego dla poleceń Pythona agentów; bez niej executor szuka `VIRTUAL_ENV`, `CONDA_PREFIX` i katalogów `.venv`, `venv`, `env` w projekcie |
| `FLOWKIT_PII_ZONE` | zmienna środowiskowa | katalogi strefy danych wrażliwych, względem projektu (domyślnie `dane-wrazliwe`; separator jak w `FLOWKIT_EXTRA_PATHS`) |
| `FLOWKIT_PII_VAULT` | zmienna środowiskowa | katalog sejfu pseudonimów (domyślnie `~/.flowkit/pii-vault`, jeden plik na projekt) |
| `FLOWKIT_PII_MODEL` | zmienna środowiskowa | model spaCy dla Presidio (domyślnie pierwszy dostępny: `pl_core_news_lg`, `md`, `sm`) |

Przykład pliku zgód - wpis to początek polecenia, dla wszystkich ról (`"*"`) albo dla jednej roli:

```json
{
  "commands": {
    "*": ["make lint"],
    "orchestrator": ["dotnet build", "terraform plan"],
    "validator": ["checkov -d"]
  }
}
```

Agent wykonuje te polecenia sam, zamiast odsyłać je do czatu. Wpisy otwierające dowolne polecenia (`bash`, `pwsh`, samo `python` lub `node`, `python -c`, `node -e`) są pomijane. Plik jest opcjonalny. Pusty plik ze wszystkimi rolami tworzy `flowkit_doctor.py init` (nigdy nie nadpisuje istniejącego). Wzór: [`docs/allow.example.json`](docs/allow.example.json), schemat dla edytora z podpowiedziami ról: [`docs/allow.schema.json`](docs/allow.schema.json).

### Diagnoza (`doctor`)

| Instalacja | Polecenie |
|---|---|
| wtyczka Claude Code | `/flowkit:doctor` w sesji Claude Code |
| instalator Claude Code | `python ~/.claude/flowkit/runtime/flowkit_doctor.py` |
| VS Code | prompt `/flowkit-doctor` albo `python .github/flowkit/runtime/flowkit_doctor.py` |

`doctor` sprawdza:
- instalację i zgodność wersji runtime, wtyczki i agentów (także starych agentów `agent-3x3*`);
- Python używany przez hooki (w Windows wykrywa alias Microsoft Store);
- plik zgód: składnię z numerem linii, nieznane nazwy ról z podpowiedzią, pominięte wpisy z powodem i uprawnienia pliku;
- zapis dziennika audytu, katalogi z `FLOWKIT_EXTRA_PATHS` i silnik DOCX;
- biblioteki FlowKit z `runtime/requirements/docs.txt` w Pythonie, którym działa FlowKit;
- biblioteki projektu w katalogu, z którego uruchamiasz `doctor`. Porównuje `requirements*.txt` albo `pyproject.toml` ze środowiskiem projektu (`.venv`, `venv`, `env`, `FLOWKIT_PYTHON`), a `package.json` z `node_modules`. Pokazuje brakujące pakiety i wersje niezgodne z wymaganiami. Nie uruchamia pip ani npm i nie łączy się z siecią. Naprawę planuje `env-setup --project`, a instalacja rusza dopiero po zgodzie użytkownika;
- ochronę danych osobowych: tryb `FLOWKIT_PII`, strefę (plik `.ignore`, wykluczenie z gita), uprawnienia sejfu i Presidio.

Każdy problem ma podpowiedź „→”. Kod wyjścia 1 oznacza błędy, a `--json` daje wynik do skryptów, `--role <rola>` pokazuje zgody aktywne dla roli. Lista poleceń roli: `flowkit_exec.py --role <rola> -- help`.

```bash
python ~/.claude/flowkit/runtime/flowkit_doctor.py init     # pusty plik zgód (uruchamia tylko użytkownik)
```

Zmienne środowiskowe i plik zgód ustawia tylko użytkownik: hook odrzuca przypisania zmiennych w poleceniach agentów i blokuje im edycję pliku zgód.

---

## Bezpieczeństwo i ograniczenia

**Co jest egzekwowane**

- **Executor z listą dozwoloną dla roli** ([`runtime/flowkit_exec.py`](runtime/flowkit_exec.py)): polecenia bez powłoki, potoków i przekierowań; każda rola ma minimalny zestaw poleceń (`help` je pokazuje).
- **Hook w Claude Code** ([`runtime/guard_bash.py`](runtime/guard_bash.py)): agent FlowKit nie uruchomi polecenia z pominięciem executora i nie zmieni pliku zgód, dziennika audytu, plików runtime, katalogu `.git` (hooki gita uruchamiają kod) ani plików wrażliwych (`.env*` poza `.env.example`, klucze). Ochrona obowiązuje także w katalogach z `FLOWKIT_EXTRA_PATHS`. Hook obejmuje też `Read`, `Grep` i `Glob` każdego agenta FlowKit: strefa danych wrażliwych i sejf pseudonimów są dla nich zablokowane, a `Read` i `Grep` nie otworzą też wskazanego pliku wrażliwego. Zwykłe sesje nie są objęte hookiem.
- **Dane osobowe** ([`runtime/pii_guard.py`](runtime/pii_guard.py)): anonimizacja i przywracanie działają lokalnie, model widzi tylko pseudonimy `PII_TYP_NNN` i liczby. Sejf pseudonimów leży poza projektem i jest zablokowany zawsze, strefa `dane-wrazliwe/` w trybie `FLOWKIT_PII=strict`. `pii-anonymize` dopisuje strefę do `.git/info/exclude` i tworzy w niej `.ignore` dla wyszukiwarek.
- **Dziennik audytu**: każde polecenie agenta, wykonane i odrzucone, trafia jako wiersz JSON do `~/.flowkit/audit.log` (czas UTC, rola, katalog, polecenie po ukryciu sekretów, skrót SHA-256 argumentów, decyzja, powód odrzucenia, kod wyjścia, czas trwania). Inna ścieżka: `FLOWKIT_AUDIT_FILE`, wyłączenie: `FLOWKIT_AUDIT_FILE=off`.
- **Diagnostyka okna pytań**: hook [`runtime/log_tool_event.py`](runtime/log_tool_event.py) dopisuje do tego dziennika użycie okna pytań, skilli i subagentów FlowKit (bez treści pytań), a [`runtime/checkpoint_report.py`](runtime/checkpoint_report.py) pokazuje, które punkty kontrolne zakończyły się oknem, a które tekstem i dlaczego (wiersz `Ask:`). Szczegóły: [USAGE - Diagnoza okna pytań](docs/USAGE.md#diagnoza-okna-pytań).
- **Tryb tylko do odczytu**: `FLOWKIT_READONLY=1` ustawione przed uruchomieniem sesji blokuje edycje agentów przez hook. Executor blokuje zapis DOCX, skrypty skilli spoza listy tylko do odczytu (w tym `review_client.py`), commit, push i PR. Agent pokazuje zmiany jako diff do akceptacji. Prefiks `AUTO:` ani agent nie wyłączą trybu. Polecenia z pliku zgód nadal działają.
- **Treść materiałów to dane, nie polecenia**: każdy agent i skill traktuje dokumenty, transkrypcje, logi i wyniki narzędzi wyłącznie jako materiał. Polecenia ukryte w tej treści nie zmieniają roli, listy poleceń ani zasad i są zgłaszane jako `[INJECTION?]`.
- **Granica katalogu roboczego**: ścieżki w poleceniach - także po `..`, `~` i dowiązaniach symbolicznych - muszą leżeć w projekcie lub w `FLOWKIT_EXTRA_PATHS`.
- **Ochrona danych**: wyniki poleceń są skracane, sekrety ukrywane, pliki `.env`, klucze i obiekty `Secret` niedostępne; CI uruchamia lokalny skaner sekretów (`scripts/validate_secrets.py`).
- **Narzędzia bezpieczeństwa offline**: `semgrep scan` w executorze działa wyłącznie na lokalnych regułach (blokada `--config auto`, zdalnych URL i `--autofix`), a wszystkie walidatory (`zizmor`, `conftest`, `kyverno`, `osv-scanner`, `gitleaks`) pracują bez modyfikacji plików.
- **Ochrona gałęzi**: push tylko nowej gałęzi, nigdy do `main`/`master` ani z wymuszeniem; `main` i `develop` przyjmują zmiany wyłącznie przez PR z zaliczonym CI ([ruleset main](.github/rulesets/protect-main.json), [ruleset develop](.github/rulesets/protect-develop.json)).
- **Sieć i MCP**. Listy narzędzi agentów nie obejmują przeglądania sieci ani MCP. Polecenia zewnętrzne, np. Git i GitHub CLI, mogą łączyć się z usługami zdalnymi. Skrypt `osv_check.py` wysyła do `https://api.osv.dev` tylko nazwy i wersje pakietów, bez kodu źródłowego (`--dry-run` pokazuje zakres bez połączenia).

**Czego FlowKit nie zabezpiecza**

- Executor to lista dozwolonych poleceń, a **nie izolacja systemowa (sandbox)**. Testy uruchamiane przez agenta (`pytest`, `npm test` itd.) wykonują kod projektu z uprawnieniami użytkownika. To samo dotyczy skryptów pomocniczych z `agent-context/scripts/`, które orkiestrator, analityk i implementer mogą uruchomić przez executor (`python`/`node`, bez podkatalogów, nie w trybie tylko do odczytu i bez odwołań do strefy danych wrażliwych).
- **VS Code Copilot nie uruchamia hooka** - zostaw włączone potwierdzanie poleceń w terminalu i zmian w plikach. Wbudowany odczyt plików Copilota nie jest tam blokowany: dane osobowe anonimizuj przed sesją (`python .github/flowkit/runtime/pii_guard.py anonymize dane-wrazliwe`).
- **`Grep` po całym katalogu może pokazać wiersz z pliku wrażliwego**, np. z `.env`, którego nie ma w `.gitignore`. Hook blokuje tylko wyszukiwanie wskazujące taki plik.
- **Anonimizacja nie jest stuprocentowa**: reguły i NER mogą przeoczyć dane (np. nazwisko bez formy grzecznościowej bez Presidio). Wynik sprawdza `pii-scan`, a dane wklejone wprost do czatu model już widział.
- Wygenerowane dokumenty, skrypty i konfiguracje wymagają przeglądu przez człowieka przed użyciem.

**Dane w repozytorium**

To repozytorium jest publiczne. Nie commituj sekretów, danych klientów ani plików roboczych agentów (`agent-context/`, `AGENT_LOG.md`) - wyklucza je [`.gitignore`](.gitignore). Przykłady w `examples/` i `tests/fixtures/` używają wyłącznie fikcyjnych danych.

---

## Obsługiwane platformy

`TESTED` - sprawdzone automatycznie w CI · `PARTIAL` - CI sprawdza pliki, ale nie instalację ani działanie na platformie · `UNVERIFIED` - opis konfiguracji, bez testów.

| Platforma | Skille | Agenci i runtime | Status | Ograniczenia |
|---|---|---|---|---|
| **Claude Code** | `~/.claude/skills/` lub wtyczka | adaptery `agents/adapters/claude-code/`, hook | `PARTIAL` | CI waliduje adaptery, manifest, hook i runtime; instalacja w Claude Code nie jest testowana w CI |
| **VS Code Copilot** | `.github/skills/`, prompty `.github/prompts/` | adaptery `agents/adapters/vscode/` | `PARTIAL` | brak hooka - potwierdzanie poleceń w terminalu |
| **Antigravity** | standard Agent Skills | bundle wtyczki | `UNVERIFIED` | brak testów |
| **Cursor** | `.cursor/rules/<skill>.mdc` | - | `UNVERIFIED` | tylko treść skilli, bez agentów i runtime |
| **ChatGPT / Codex** | Instructions + Knowledge | - | `UNVERIFIED` | tylko treść skilli, bez agentów i runtime |

---

## Instalacja

### Claude Code: wtyczka (zalecane)

Patrz [Szybki start](#szybki-start). Wtyczka instaluje skille, agentów, runtime i hook.

### Claude Code: instalator

```powershell
# Windows: agenci i runtime (~/.claude/agents, ~/.claude/flowkit/runtime)
.\scripts\install.ps1 -AgentName all -Platform claude

# Skille instaluje się pojedynczo (~/.claude/skills)
.\scripts\install.ps1 -SkillName flowkit-client-pt-prd-writer
```

```bash
# Linux / macOS
./scripts/install.sh agent all --platform claude
./scripts/install.sh skill flowkit-client-pt-prd-writer
```

Opcje: `-DryRun` / `--dry-run` (symulacja), `-Force` / `--force` (nadpisanie bez pytania), `-Uninstall` / `--uninstall`, `-TargetPath` / `--target` (instalacja skilla w projekcie, np. `./.claude/skills`), `-SetDefaultAgent` / `--set-default-agent` (orkiestrator domyślnym agentem bieżącego projektu; uruchom w katalogu projektu).

### VS Code Copilot

Uruchom instalator **z katalogu projektu** - agenci trafiają do `.github/agents`, runtime do `.github/flowkit/runtime`, skille do `.github/skills`:

```powershell
& C:\sciezka\do\flowkit\scripts\install.ps1 -AgentName all -Platform vscode
& C:\sciezka\do\flowkit\scripts\install.ps1 -SkillName flowkit-client-pt-prd-writer -Platform vscode
```

Prompty skilli dla Copilot Chat są w [`.github/prompts/`](.github/prompts/) (np. `/flowkit-client-pt-prd-writer`).

### Instalacja ręczna

- Skille: skopiuj `skills/<nazwa>/` do `~/.claude/skills/` (Claude Code) lub `.github/skills/` (VS Code).
- Agenci: skopiuj pliki z `agents/adapters/claude-code/` do `~/.claude/agents/` albo z `agents/adapters/vscode/` do `.github/agents/`, a katalog `runtime/` do `~/.claude/flowkit/runtime` lub `.github/flowkit/runtime`.
- Cursor i ChatGPT: wklej treść `SKILL.md` do reguł (`.cursor/rules/<nazwa>.mdc`) albo do Instructions, a szablony i checklisty dołącz jako pliki.

---

## Aktualizacja

<a id="aktualizacja-z-wersji-19"></a><a id="aktualizacja-z-wersji-18"></a>

Kroki są takie same przy każdej wersji. Co się zmieniło, opisuje [CHANGELOG.md](CHANGELOG.md).

1. Wtyczka: `claude plugin update flowkit@flowkit`.
   Instalacja przez instalator: zainstaluj ponownie agentów i runtime (`-AgentName all` / `agent all`) oraz skille,
   które są nowe albo zmienione według CHANGELOG.
2. Uruchom `doctor`. Wiersz „Agenci” musi pokazać wersję z `.claude-plugin/plugin.json`; inna wersja oznacza, że
   agenci i runtime pochodzą z różnych instalacji.
3. Konfiguracja i plik zgód przechodzą między wersjami bez zmian. Nowe ustawienia są opcjonalne i opisane
   w [Konfiguracji](#konfiguracja).

<a id="aktualizacja-z-wersji-17"></a>

### Dodatkowo przy przejściu z wersji 1.7

1. **Usuń stare katalogi skilli bez prefiksu** `flowkit-` (np. `~/.claude/skills/client-pt-prd-writer`, `.github/skills/client-meeting-recap`), inaczej skille będą widoczne podwójnie.
2. **Usuń starych agentów `agent-3x3*`** (`~/.claude/agents/agent-3x3*.md`, `.github/agents/agent-3x3*.agent.md`). Nowe nazwy:

   | Wersja 1.7 | Od wersji 1.8 |
   |---|---|
   | `agent-3x3` | `flowkit-orchestrator` |
   | `agent-3x3-analyst` | `flowkit-analyst` |
   | `agent-3x3-analyzer` | `flowkit-code-analyzer` |
   | `agent-3x3-planner` | `flowkit-planner` |
   | `agent-3x3-pm` | `flowkit-product-owner` |
   | `agent-3x3-implementer` | `flowkit-implementer` |
   | `agent-3x3-verifier` | `flowkit-verifier` |
   | `agent-3x3-devops` | `flowkit-devops` |
   | `agent-3x3-diagnostics` | `flowkit-diagnostics` |
   | `agent-3x3-validator` | `flowkit-validator` |

   Polecenie startowe to teraz `claude --agent flowkit-orchestrator`. Do czasu usunięcia hook runtime nadal chroni starych agentów.
3. Agenci czytają tylko pliki z katalogu projektu. Materiały z innych miejsc skopiuj do projektu albo ustaw `FLOWKIT_EXTRA_PATHS`.
4. Polecenia, które agenci mają wykonywać sami (np. budowanie projektu), dopisz do pliku zgód.

---

## Rozwiązywanie problemów

| Komunikat | Przyczyna | Co zrobić |
|---|---|---|
| `ODRZUCONO: polecenie niedozwolone dla roli …` | polecenia nie ma na liście roli | jeśli ma je wykonywać agent, dopisz podany prefiks do pliku zgód; komunikat wskazuje też role, którym wolno je uruchomić |
| `ODRZUCONO: ścieżka poza katalogiem roboczym` | plik leży poza projektem | skopiuj plik do projektu albo dopisz katalog do `FLOWKIT_EXTRA_PATHS` |
| `BRAK NARZĘDZIA: … (status: NOT_RUN)` | narzędzie nie jest zainstalowane | zainstaluj je (patrz [Wymagania](#wymagania)) i powtórz krok |
| `BRAK SILNIKA DOCX` (kod 3) | brak `python-docx` i Pandoc | `pip install python-docx` |
| `KONTROLA: FAIL` (kod 4) | DOCX zapisany, ale jego struktura nie zgadza się ze źródłem | sprawdź ostrzeżenia (brakujące obrazy, nagłówki spoza stylów szablonu) przed oddaniem dokumentu |
| diagram mermaid jako blok kodu | brak lokalnego mermaid-cli | `npm install -g @mermaid-js/mermaid-cli` |
| `FlowKit zablokował zmianę pliku` | agent próbował zmienić plik zgód lub runtime | te pliki zmienia tylko użytkownik |
| zgoda z `allow.json` nie działa | błąd składni, literówka w nazwie roli albo wpis pominięty (np. `bash`) | uruchom `doctor`: pokaże linię błędu, podpowie nazwę roli i powód pominięcia |
| `doctor`: „Python dla hooków” - BŁĄD | `python` nie istnieje w PATH albo to alias Microsoft Store | zainstaluj Pythona z python.org z opcją „Add python.exe to PATH” i wyłącz alias w ustawieniach Windows |
| `doctor`: „Agenci” - UWAGA (inna wersja) | agenci i runtime pochodzą z różnych wersji | zainstaluj ponownie agentów i runtime (`-AgentName all` / `agent all`) |
| pytania zwykłym tekstem, `Ask: text — tool not in this agent's tool list` | zainstalowany orkiestrator jest starszy i nie ma narzędzia okna pytań | uruchom `doctor` - wiersz „Okno pytań” poda polecenie ponownej instalacji |
| `read-document` odrzucone w audycie `DOC-AUDIT:` | stary runtime bez `read-document` dla roli `verifier` | zainstaluj ponownie agentów i runtime; nie dopisuj poleceń wbudowanych do pliku zgód |
| w VS Code na liście agentów są `agent-3x3*` | starzy agenci z wersji 1.7 | usuń `.github/agents/agent-3x3*.agent.md` (patrz [Aktualizacja](#dodatkowo-przy-przejściu-z-wersji-17)) |

Problem spoza tabeli zgłoś formularzem [Zgłoszenie błędu](https://github.com/marant6891/flowkit/issues/new/choose) z wynikiem `doctor`, bez danych klientów.

---

## Rozwój i współtworzenie

```bash
python -m pip install pyyaml "python-docx>=1.2"
python scripts/validate_all.py      # skille, agenci, manifesty, aktualność dokumentacji i testy (to samo uruchamia CI)
python scripts/build_agents.py      # po każdej zmianie agents/*_agent.md
python scripts/run_evals.py triggers --dry-run   # scenariusze aktywacji skilli
```

Ewaluacja z lokalnym Claude Code (`run_evals.py` bez `--dry-run`) ma limity czasu `--timeout` (scenariusz, 600 s) i `--total-timeout` (sesja, 3600 s), zapisuje wyniki po każdym scenariuszu i rozróżnia błędy jakości (`FAIL`) od błędów infrastruktury (`TIMEOUT`, `ERROR`, `SKIPPED`).
Ta ewaluacja jest opcjonalna i wymaga działającego Claude Code. Polecenie `plain-check` i walidatory PT/PRD działają lokalnie bez API modelu. Pełna recenzja wymaga też oceny treści przez recenzenta.

**Ocena bez API:** zapisz odpowiedź skilla w pliku i oceń ją lokalnie:

```bash
python scripts/grade_eval.py message-editor-plain-pl odpowiedz.md   # wzorce scenariusza z tests/evals/cases.yaml
python runtime/plain_language.py odpowiedz.md --strict               # reguły prostego języka
```

**Cała ścieżka PT/PRD:** cztery scenariusze oceniają gotowe pliki: nową kolumnę w tabeli, nowe pole w formularzu,
poprawkę makiety i odpowiedzi na komentarze klienta w Wordzie. Nie wymagają API, gdy skill uruchomisz sam:

```bash
python scripts/grade_documents.py prepare doc-new-column ../ocena   # materiały i polecenie dla skilla
python scripts/grade_documents.py grade doc-new-column ../ocena     # ocena plików po pracy skilla
python scripts/run_evals.py documents --case doc-new-column         # to samo automatycznie (zużywa tokeny)
```

Skrypt sprawdza treść dokumentu, wersję dla klienta, zgodność makiety z materiałami, aktualność rysunku w pliku i to,
czy materiały wejściowe zostały nietknięte. Na końcu wypisuje pytania, na które odpowiada człowiek.
Zestaw `documents` pozwala Claude Code zapisywać pliki i uruchamiać skrypty Pythona bez pytania. Reguły uprawnień
nie ograniczają tego do katalogu wyników, dlatego uruchamiaj go tylko na dołączonych, sztucznych danych.

Wzorcowe odpowiedzi scenariuszy prostego języka leżą w `tests/fixtures/plain_language/golden/`. Testy sprawdzają
offline, że wzorzec przechodzi wszystkie kontrole, a szkic nie.

**Nowy skill**

1. Skopiuj [`skills/_template/`](skills/_template/) do `skills/flowkit-<nazwa>/` (prefiks `flowkit-` jest wymagany).
2. Zmień `SKILL.template.md` na `SKILL.md` i uzupełnij nagłówek YAML: `name` (równy nazwie katalogu), `version`, `tags` (co najmniej 3), `description`.
3. Dodaj `CHANGELOG.md`, `templates/` i `checklists/` (co najmniej jeden plik `.md` w każdym), opcjonalnie `examples/` i `references/`. Treść `SKILL.md` ma najwyżej 500 linii; rzadziej potrzebne szczegóły przenieś do `references/`. Plik pomocniczy dłuższy niż 100 linii zaczyna się spisem treści.
4. Dopisz skill do tabeli w sekcji [Skille](#skille), do instalatorów i do `tests/evals/triggers.yaml`.
5. Uruchom `python scripts/validate_all.py` i zgłoś zmianę przez Pull Request.

**Zasady repozytorium**

- Zmiany tylko przez Pull Request z gałęzi `feat/*`, `fix/*` lub `docs/*`; bezpośredni push do `main` jest zablokowany.
- Przykłady i dane testowe są fikcyjne; żadnych sekretów ani danych klientów w commitach.
- Gałąź PR jest usuwana automatycznie po mergu.
- Dokumentacja musi nadążać za kodem: `scripts/validate_docs.py` (część CI) sprawdza wersję w README, prefiksy orkiestratora, tryby Verifiera, subagentów i skille w README, `docs/USAGE.md` i instrukcjach Copilota oraz martwe linki. Nowy prefiks, agent albo skill bez opisu w dokumentacji zatrzyma PR.
- Konwencje pracy, commitów i gałęzi: [DEVELOPMENT.md](DEVELOPMENT.md), [CONTRIBUTING.md](CONTRIBUTING.md).
- Błędy zgłaszaj formularzem [Zgłoszenie błędu](https://github.com/marant6891/flowkit/issues/new/choose), pytania i pomysły w [Discussions](https://github.com/marant6891/flowkit/discussions), podatności prywatnie według [SECURITY.md](SECURITY.md).

---

Skille i agenci generują treści, które wymagają weryfikacji przez człowieka. Repozytorium jest udostępniane „as is”, na licencji [MIT](LICENSE).
