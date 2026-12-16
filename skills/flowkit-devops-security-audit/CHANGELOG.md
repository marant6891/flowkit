# Historia zmian skilla flowkit-devops-security-audit

## 1.0 (16.12.2026)

- Szybki audyt bezpieczeństwa repozytorium: zestawienie wersji, środowisko i wsparcie (EOL), podatności
  z lokalnych narzędzi tylko do odczytu, naprawy z priorytetem `P1`/`P2`/`P3` i ryzykiem łamiących zmian.
- Skrypt `scripts/inventory_versions.py` (tylko odczyt, bez sieci): npm, yarn, pnpm, pip, Poetry, uv, NuGet,
  Maven, Gradle, Go, Bundler, Composer, obrazy w `Dockerfile` i compose, GitHub Actions, Terraform i Helm.
- Podatności tylko z narzędzi uruchomionych w sesji (bez CVE z pamięci); brak narzędzia to `NOT_RUN`, bez
  instalowania. Tabela EOL ze stanem na dzień i zasady priorytetów w `references/`.
