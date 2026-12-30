# Historia zmian skilla flowkit-devops-security-audit

## 1.3 (30.12.2026)

- Pakiety NuGet z wersją podaną wprost (`12.0.1`, `[12.0.1]`) są sprawdzane w OSV także bez `packages.lock.json`.
  Wcześniej trafiały do „nie sprawdzono”.
- Instrukcja wskazuje rolę `orchestrator`. Rola `analyzer` nie ma skryptów tego skilla.

## 1.2 (22.12.2026)

- Opis skilla skrócony poniżej 1024 znaków. Dłuższy opis powodował, że GitHub Copilot odrzucał skill i nie było go na liście.

## 1.1 (17.12.2026)

- Etap 3a: przegląd konfiguracji agentów AI w audytowanym repozytorium (`scripts/agent_config_check.py`, tylko
  odczyt, bez sieci): `.claude/settings*.json`, `.mcp.json`, `CLAUDE.md`, `AGENTS.md`, agenci i polecenia
  z `.claude/`. Wykrywa tryb `bypassPermissions`, zbyt szerokie zgody, automatyczne włączanie serwerów MCP,
  hooki wysyłające dane, serwery `npx`/`uvx` bez przypiętej wersji, sekrety wpisane wprost (bez wartości),
  ukryte znaki Unicode i instrukcje pomijania zgód. Nowa sekcja raportu i punkty checklisty.
- Etap 3: `osv_check.py --dry-run` pokazuje listę pakietów do wysłania bez połączenia z siecią.

## 1.0 (16.12.2026)

- Szybki audyt bezpieczeństwa repozytorium: zestawienie wersji, środowisko i wsparcie (EOL), podatności
  z lokalnych narzędzi tylko do odczytu, naprawy z priorytetem `P1`/`P2`/`P3` i ryzykiem łamiących zmian.
- Skrypt `scripts/inventory_versions.py` (tylko odczyt, bez sieci): npm, yarn, pnpm, pip, Poetry, uv, NuGet,
  Maven, Gradle, Go, Bundler, Composer, obrazy w `Dockerfile` i compose, GitHub Actions, Terraform i Helm.
- Skrypt `scripts/osv_check.py`: podatności bibliotek bezpośrednich i przechodnich (pliki lock, `.venv`,
  `node_modules`) według OSV.dev, bez instalowania narzędzi; pakiety tylko z lokalnego środowiska i rozjazdy
  wersji względem repozytorium są oznaczone osobno.
- Skrypt `scripts/render_report.py`: czytelna wersja HTML raportu (jeden plik, tabele z filtrem i sortowaniem,
  kolorowe oznaczenia ważności i priorytetów).
- Wywołanie `<ścieżka repozytorium> [katalog raportu]`: bez katalogu raportu skill pyta raz, gdzie go zapisać,
  a potem pracuje bez pytań.
- Podatności tylko z narzędzi uruchomionych w sesji (bez CVE z pamięci); brak narzędzia to `NOT_RUN`, bez
  instalowania. Tabela EOL ze stanem na dzień i zasady priorytetów w `references/`.
