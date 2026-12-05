# Historia zmian skilla flowkit-pii-guard

## 1.0 (28.11.2026)

- Pierwsza wersja: lokalna anonimizacja materiałów (`pii-anonymize`) z silnikiem Presidio (NER, polski model
  spaCy) albo regułami (PESEL, NIP, REGON, dowód, paszport, IBAN, karta, e-mail, telefon, IP, adres, kod
  pocztowy, kolumny CSV/XLSX, słownik `_slownik.txt`).
- Spójne pseudonimy `PII_TYP_NNN` w całym projekcie, sejf poza projektem niedostępny dla agentów.
- `pii-restore` podstawia prawdziwe wartości w SQL, Markdown, CSV, HTML i DOCX, z wynikiem w strefie danych
  wrażliwych; `pii-scan` pokazuje ryzyko resztkowe bez wartości; `pii-status` pokazuje tryb i stan.
- Tryby `FLOWKIT_PII=strict` (domyślny), `off` i `disabled` (ochrona wyłączona, bez poleceń `pii-*`), ustawiane
  tylko przez użytkownika.
