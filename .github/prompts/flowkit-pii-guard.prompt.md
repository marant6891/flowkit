---
description: Anonimizuje dane osobowe lokalnie, pracuje na pseudonimach i podstawia prawdziwe dane w gotowym pliku.
agent: agent
tools: ['vscode/askQuestions', 'read', 'edit', 'search', 'execute', 'todo']
---

Pracuj z danymi osobowymi zgodnie z wytycznymi z pliku `skills/flowkit-pii-guard/SKILL.md`.

Zasady nadrzędne:
1. Nie otwieraj plików z `dane-wrazliwe/`. W VS Code nie ma hooka, który by to zablokował: to Twoja odpowiedzialność.
2. Najpierw `python .github/flowkit/runtime/pii_guard.py anonymize dane-wrazliwe`, potem pracuj tylko na `dane-anon/`.
3. Pseudonimy `PII_TYP_NNN` przepisuj dokładnie, bez odmiany i zgadywania wartości.
4. Wynik z prawdziwymi danymi tworzy `pii_guard.py restore <plik>` w `dane-wrazliwe/_przywrocone/`. Tego pliku nie czytaj.
5. Każdy wynik sprawdź `pii_guard.py scan <plik>`. Bez Presidio napisz w raporcie `NER: NOT_RUN`.
6. Prosty język (PL i EN) według `runtime/procedures/plain-language.md` (po instalacji: `.github/flowkit/runtime/procedures/`).

Pytania do użytkownika zadawaj przez okno pytań (`#tool:vscode/askQuestions`) zgodnie z sekcją „Pytania do użytkownika” w SKILL.md i kończ je wierszem `Ask: window | text — <powód> | auto`.
