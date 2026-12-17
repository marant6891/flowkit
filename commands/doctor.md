---
description: Diagnoza FlowKit — instalacja i wersje, plik zgód ~/.flowkit/allow.json, dziennik audytu, konfiguracja, biblioteki FlowKit i środowiska projektu oraz narzędzia (tylko odczyt).
argument-hint: "[--role orchestrator|analyst|...]"
allowed-tools: Bash(python:*), Glob
---

Uruchom diagnozę FlowKit i przedstaw wynik użytkownikowi.

1. Uruchom poleceniem Bash (przekaż argumenty użytkownika, jeśli są: $ARGUMENTS):
   `python "${CLAUDE_PLUGIN_ROOT}/runtime/flowkit_doctor.py" $ARGUMENTS`
   Jeśli ścieżka nie istnieje, znajdź `runtime/flowkit_doctor.py` narzędziem Glob w `~/.claude/plugins/`,
   potem w `~/.claude/flowkit/runtime/`, i uruchom znaleziony plik.
2. Pokaż podsumowanie: najpierw wiersze `BŁĄD`, potem `UWAGA`, każdy z podpowiedzią „→”. Wiersze `OK` i `INFO`
   streść jednym zdaniem. Nie zmieniaj żadnych plików. Brakujące biblioteki projektu podaj z podpowiedzią
   `env-setup --project`. Nie instaluj ich bez zgody użytkownika. Sekrety w `agent-context/` podaj tak jak
   w wyniku (plik, linia, typ): nie otwieraj tych plików i nie przepisuj wartości.
3. Gdy brakuje pliku zgód, podaj polecenie `init` z wyniku do uruchomienia przez użytkownika. Nie uruchamiaj go sam
   i nie dopisuj zgód: plik zgód zmienia wyłącznie użytkownik.
