# Checklista ochrony danych osobowych

- [ ] Czy `pii-status` uruchomiono, a tryb i silnik podano w raporcie?
- [ ] Czy agent czytał wyłącznie pliki z `dane-anon/`, a nie surowe pliki ani wynik `_przywrocone/`?
- [ ] Czy każdy plik wynikowy sprawdzono `pii-scan`, a każde ustalenie oceniono (fałszywy alarm albo poprawka)?
- [ ] Czy gdy Presidio nie działa, raport mówi `NER: NOT_RUN` i czego to dotyczy (imiona w wolnym tekście)?
- [ ] Czy pseudonimy w wyniku są przepisane dokładnie (`PII_TYP_NNN`), bez odmiany i zmian?
- [ ] Czy w wyniku nie ma wartości odgadniętych z kontekstu (płeć, wiek, miasto)?
- [ ] Czy `pii-restore` nie zgłosił nieznanych pseudonimów (albo poprawiono plik i uruchomiono ponownie)?
- [ ] Czy raport podaje ścieżkę pliku z prawdziwymi danymi i prosi użytkownika o jego sprawdzenie?
- [ ] Czy plik z prawdziwymi danymi nie trafił do gita, DOCX poza strefą ani do odpowiedzi?
- [ ] Czy tryb `off` był użyty tylko wtedy, gdy zadanie wymagało samych wartości, i raport o tym mówi?
- [ ] Prosty język: czy raport ma najważniejsze na początku, krótkie zdania i czasowniki zamiast rzeczowników
      odczasownikowych (`plain-check`)?
