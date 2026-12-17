# Szybki audyt bezpieczeństwa: [nazwa repozytorium]

Data: [RRRR-MM-DD] · Repozytorium: `[ścieżka]` · Commit: `[skrót z git rev-parse --short HEAD albo UNKNOWN]`
Narzędzia: [np. osv_check.py (OSV.dev), npm audit 10.8; NOT_RUN: pip-audit, trivy]

## Podsumowanie

[3-5 krótkich zdań. Najpierw najważniejsze: ile podatności krytycznych i wysokich, które środowiska są bez
wsparcia, co naprawić dziś. Na końcu: czego nie sprawdzono.]

| Wynik | Liczba |
|---|---|
| Sprawdzone biblioteki: bezpośrednie / przechodnie | [n] / [n] |
| Podatności krytyczne / wysokie | [n] / [n] |
| Podatności średnie / niskie | [n] / [n] |
| Środowiska bez wsparcia (EOL) | [n] |
| Ustalenia w konfiguracji agentów AI: wysokie / pozostałe | [n] / [n] |
| Naprawy P1 / P2 / P3 | [n] / [n] / [n] |
| Sprawdzenia `NOT_RUN` | [n] |

## Wersje

### Środowiska i narzędzia

| Składnik | W repozytorium | W CI / obrazie | Zainstalowana lokalnie | Wsparcie | Źródło |
|---|---|---|---|---|---|
| [Node.js] | [20.11.1 (.nvmrc)] | [18 (CI)] | [22.12.0] | [EOL / Wspierana / Wkrótce EOL / UNKNOWN] | [`web/.nvmrc`, `.github/workflows/ci.yml:11`] |

### Zależności

| Ekosystem | Bezpośrednie | Przechodnie (z lock) | Plik lock | Uwagi |
|---|---|---|---|---|
| [npm] | [12] | [340] | [`web/package-lock.json`] | [-] |

[Pełną listę zależności pokaż tylko w małym repozytorium. W dużym wymień zależności z ustaleniami.]

### Obrazy, CI i IaC

| Rodzaj | Nazwa | Wersja | Uwagi | Źródło |
|---|---|---|---|---|
| [obraz] | [python] | [3.9-slim] | [EOL Python 3.9] | [`api/Dockerfile:1`] |

## Podatności

[Tylko z wyników narzędzi uruchomionych w tej sesji. Brak wierszy przy `NOT_RUN` nie znaczy „brak podatności”.]

### Wersje z repozytorium

| ID | Ważność | Pakiet | Wersja | Poprawka w | Typ | Narzędzie | Źródło |
|---|---|---|---|---|---|---|---|
| [GHSA-xxxx-xxxx-xxxx / CVE-RRRR-NNNNN] | [Krytyczna] | [lodash] | [4.17.20] | [4.17.21] | [bezpośrednia / przechodnia] | [osv_check.py] | [`web/package-lock.json`] |

### Tylko w lokalnym środowisku

[Pakiety z `.venv` lub `node_modules`, których repozytorium nie przypina. Pomiń sekcję, gdy pusta.]

| Pakiet | Wersja | Podatności (najwyższa ważność) | Poprawka w | Źródło |
|---|---|---|---|---|
| [soupsieve] | [2.5] | [8 (Wysoka)] | [2.8.4] | [`.venv`] |

Ustalenia bez CVE (higiena):

| Ustalenie | Status | Źródło |
|---|---|---|
| [Akcja `some-org/deploy-action@main` bez przypiętego SHA] | [FAIL] | [`.github/workflows/ci.yml:12`] |
| [Lokalne `.venv` ma inne wersje niż `requirements.txt` (25 pakietów)] | [FAIL] | [`osv_check.py`] |

## Konfiguracja agentów AI (Claude Code, MCP)

[Z wyniku `agent_config_check.py`. Status `PASS`, gdy brak plików albo ustaleń. Sekret tylko jako plik i linia.]

| Ważność | Plik:linia | Ustalenie | Naprawa |
|---|---|---|---|
| [Wysoka] | [`.claude/settings.json:4`] | [zgoda Bash(*) pozwala na dowolne polecenia] | [wpisz konkretne polecenia] |

## Naprawy

| Priorytet | Co zrobić | Z wersji | Na wersję | Ryzyko łamiących zmian | Plik |
|---|---|---|---|---|---|
| [P1] | [Zaktualizuj lodash] | [4.17.20] | [4.17.21] | [Niskie (poprawka)] | [`web/package.json`] |

[Pod tabelą najwyżej 3 krótkie uwagi do napraw z ryzykiem `Wysokie`: co przetestować po zmianie.]

## Co nie zostało sprawdzone

| Sprawdzenie | Status | Powód | Jak uruchomić |
|---|---|---|---|
| [pip-audit] | [NOT_RUN] | [narzędzie niezainstalowane] | [`pipx install pip-audit`, potem `pip-audit -r api/requirements.txt --disable-pip --no-deps`] |

Narzędzia audytu wysyłają do publicznych baz podatności nazwy i wersje pakietów, bez kodu źródłowego.
Raport nie obejmuje testów działającej aplikacji, konfiguracji chmury ani sekretów w historii git.
