# Przykłady: SQL i mail z pseudonimami

Dane w przykładach są fikcyjne.

## SQL poprawy danych

Kopia zanonimizowana `dane-anon/zgloszenie.txt`:

```text
Klient PII_OSOBA_001 (PESEL PII_PESEL_001) prosi o zmianę adresu e-mail na PII_EMAIL_002.
```

Dobrze: SQL z pseudonimami, potem `pii-restore poprawki/SD-1234.sql`.

```sql
UPDATE klienci
SET email = 'PII_EMAIL_002'
WHERE pesel = 'PII_PESEL_001';
```

Źle: zgadnięta wartość albo zmieniony pseudonim.

```sql
UPDATE klienci SET email = 'jan.k@example.com' WHERE pesel = 'PII_PESEL_1';
```

## Mail do klienta

Dobrze: pseudonim przepisany dokładnie, odmienione słowo obok.

```text
Szanowny Panie,
potwierdzamy zmianę adresu e-mail klienta PII_OSOBA_001 na PII_EMAIL_002.
```

Źle: odmieniony pseudonim (`PII_OSOBY_001`) albo „Panie Janie” odgadnięte z kontekstu.

## Kolejność dla dokumentu Word

1. Treść w Markdown z pseudonimami.
2. `md-to-docx pismo.md pismo.docx --template szablon.dotx`.
3. `pii-restore pismo.docx` zapisze `dane-wrazliwe/_przywrocone/pismo.docx` z prawdziwymi danymi.
