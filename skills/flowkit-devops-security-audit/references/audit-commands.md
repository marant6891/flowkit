# Polecenia audytu

Spis treści: 1. Zasady · 2. Wersje narzędzi · 3. Podatności według ekosystemu · 4. Gdy narzędzia brak

## 1. Zasady

- Każde polecenie uruchamiaj przez executor: `python "<runtime>/flowkit_exec.py" --role <rola> -- <polecenie>`.
  Executor przyjmuje tylko ścieżki z katalogu roboczego i `FLOWKIT_EXTRA_PATHS`.
- Executor odrzuca: naprawy (`fix`, `--fix`), zapis raportu do pliku (`-o`, `--output`), `pip-audit` dla pliku
  wymagań bez `--disable-pip`, `dotnet list package` bez `--vulnerable`/`--outdated`/`--deprecated`/
  `--include-transitive` i polecenia wersji z dodatkowymi argumentami. Nie obchodź odrzucenia.
- Wynik executora ma limit 200 wierszy. Przy dużym wyniku zawęź polecenie (jeden projekt, jeden plik lock)
  albo użyj formatu tabelarycznego zamiast JSON.
- `BRAK NARZĘDZIA: … (status: NOT_RUN)` i kod 127 oznaczają brak narzędzia. Kod 2 oznacza odrzucenie.
  Kod różny od 0 przy `npm audit` lub `osv-scanner` zwykle oznacza znalezione podatności: przeczytaj wynik.

## 2. Wersje narzędzi

Tylko dokładnie te postacie (bez dodatkowych argumentów):

| Ekosystem | Polecenia |
|---|---|
| Python | `python --version`, `pip --version`, `poetry --version`, `uv --version` |
| Node.js | `node --version`, `npm --version`, `pnpm --version`, `yarn --version` |
| .NET | `dotnet --version`, `dotnet --list-sdks`, `dotnet --list-runtimes` |
| Java | `java -version`, `javac -version`, `mvn -v`, `gradle --version` |
| Go, Ruby, PHP | `go version`, `ruby --version`, `bundle --version`, `php --version`, `composer --version` |
| Kontenery i IaC | `docker --version`, `terraform version`, `helm version`, `kubectl version --client` |
| Git | `git --version` |

`python --version` pokazuje interpreter środowiska projektu (`.venv`), a bez niego Python, którym działa FlowKit.

## 3. Podatności według ekosystemu

Zawsze najpierw: `python <skill>/scripts/osv_check.py <repo>` (OSV.dev, bez instalowania). Sprawdza npm, PyPI,
NuGet, Maven, Go, RubyGems i Packagist: zależności bezpośrednie z przypiętą wersją, wszystkie pakiety z plików
lock (przechodnie) i pakiety zainstalowane w `.venv` lub `node_modules`. Zakresy bez lock trafiają do listy
„nie sprawdzono”. NuGet bez `packages.lock.json`: skrypt bierze wersję z manifestu (`12.0.1` lub `[12.0.1]`);
zależność przechodnia może ją podnieść, co pokaże `dotnet list package`. Narzędzia z tabeli poniżej uruchamiaj dodatkowo, gdy są zainstalowane.

| Ekosystem | Polecenie (pierwszy wybór) | Zapasowe |
|---|---|---|
| npm | `npm audit --json --prefix <katalog>` (wymaga `package-lock.json`) | `osv-scanner scan source -r <katalog>` |
| pnpm, yarn | `pnpm audit --json --dir <katalog>`, `yarn npm audit --json` (yarn 2+), `yarn audit --json` (yarn 1) | `osv-scanner` na pliku lock |
| Python | `pip-audit -r <requirements.txt> --disable-pip --no-deps -f json` (tylko przypięte wersje `==`) | `osv-scanner scan source -L <poetry.lock\|uv.lock\|requirements.txt>` |
| .NET | `dotnet list <projekt.csproj> package --vulnerable --include-transitive` | `osv-scanner` na `packages.lock.json` |
| Java | `osv-scanner scan source -L <pom.xml\|gradle.lockfile>` | `trivy fs --scanners vuln <katalog>` |
| Go | `govulncheck -C <katalog> ./...` | `osv-scanner` na `go.mod` |
| Ruby, PHP, Rust | `bundle-audit check`, `composer audit --working-dir=<katalog>`, `cargo audit` | `osv-scanner` na pliku lock |
| Całe repozytorium | `osv-scanner scan source -r <repo>` | `trivy fs --scanners vuln <repo>` |
| Konfiguracja (Dockerfile, Terraform, Helm) | `trivy config <repo>` | ustalenia z zestawienia wersji |
| Wersje nowsze | `npm outdated --json`, `pip list --outdated`, `dotnet list package --outdated` | wersja z poprawką z narzędzia podatności |

Uwagi:

- `dotnet list package` czyta `obj/project.assets.json`. Bez wcześniejszego `dotnet restore` kończy się błędem:
  zapisz `NOT_RUN` („brak restore”) i nie uruchamiaj `restore` samodzielnie.
- `pip-audit -r` bez `--disable-pip` instalowałby pakiety w środowisku tymczasowym, dlatego executor go odrzuca.
  Dla zakresów (`>=`, `^`) użyj `osv-scanner` na pliku lock albo zapisz `NOT_RUN`.
- `trivy` przy pierwszym uruchomieniu pobiera bazę podatności (sieć, kilkaset MB w pamięci podręcznej).

## 4. Gdy narzędzia brak

Nie instaluj. W „Co nie zostało sprawdzone” podaj polecenie instalacji dla użytkownika:

| Narzędzie | Instalacja (wykonuje użytkownik) |
|---|---|
| osv-scanner | `winget install Google.OSVScanner`, `brew install osv-scanner` albo `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` |
| trivy | `winget install AquaSecurity.Trivy`, `brew install trivy` |
| pip-audit | `pipx install pip-audit` |
| govulncheck | `go install golang.org/x/vuln/cmd/govulncheck@latest` |
| bundle-audit | `gem install bundler-audit` |
| cargo audit | `cargo install cargo-audit` |
