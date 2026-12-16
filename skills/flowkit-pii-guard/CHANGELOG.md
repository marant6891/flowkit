# Historia zmian skilla flowkit-pii-guard

## 1.1 (16.12.2026)

- Anonimizacja na żądanie: skill działa tylko, gdy użytkownik o nią prosi (`PII:`, „zanonimizuj”, „RODO”) albo
  materiał leży w `dane-wrazliwe/`. Przy zwykłych zapytaniach SQL, sprawdzaniu danych i zestawieniach agent
  pracuje na oryginale i nie prosi o przenoszenie plików do strefy. Nowa sekcja „Kiedy używać”.
- Tryb na stałe w pliku zgód: klucz `"pii"` w `~/.flowkit/allow.json`.

## 1.0 (28.11.2026)

- Pierwsza wersja: lokalna anonimizacja materiałów (`pii-anonymize`) z silnikiem Presidio (NER, polski model
  spaCy) albo regułami (PESEL, NIP, REGON, dowód, paszport, IBAN, karta, e-mail, telefon, IP, adres, kod
  pocztowy, kolumny CSV/XLSX, słownik `_slownik.txt`).
- Spójne pseudonimy `PII_TYP_NNN` w całym projekcie, sejf poza projektem niedostępny dla agentów.
- `pii-restore` podstawia prawdziwe wartości w SQL, Markdown, CSV, HTML i DOCX, z wynikiem w strefie danych
  wrażliwych; `pii-scan` pokazuje ryzyko resztkowe bez wartości; `pii-status` pokazuje tryb i stan.
- Tryby `FLOWKIT_PII=strict` (domyślny), `off` i `disabled` (ochrona wyłączona, bez poleceń `pii-*`), ustawiane
  tylko przez użytkownika.
