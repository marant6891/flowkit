# Wkład w rozwój FlowKit (Contributing Guide)

Dziękujemy za zainteresowanie rozwojem biblioteki FlowKit! Poniżej znajdziesz wszystko, czego potrzebujesz, aby przygotować nowego skilla i zgłosić go przez Pull Request.

> [!IMPORTANT]
> Przed rozpoczęciem pracy zapoznaj się z dokumentem [**`DEVELOPMENT.md`**](DEVELOPMENT.md), który definiuje zasady inżynierskie, konwencję commitów oraz bezwzględną regułę wprowadzania zmian wyłącznie przez Pull Request (brak bezpośrednich pushy do `main` i `develop`; Pull Requesty kieruj do `develop`).

---

## 1. Wymagania dla nowego skilla

Każdy nowy skill musi spełniać poniższe wymagania, aby przejść walidację CI.

### Obowiązkowa struktura katalogów

```text
skills/<nazwa-skilla>/
├── SKILL.md             ← wymagany
├── CHANGELOG.md         ← wymagany
├── checklists/          ← wymagany (min. 1 plik .md)
├── templates/           ← wymagany (min. 1 plik .md)
├── examples/            ← zalecany
└── references/          ← zalecany
```

### Wymagany frontmatter SKILL.md

```yaml
---
name: nazwa-katalogu-skilla
version: "1.0"
tags: [tag1, tag2, tag3]
description: >
  Zwięzły opis (1–3 zdania): co robi skill, kiedy model AI powinien go aktywować
  i jaki jest format wyniku.
---
```

**Zasady:**
- `name` **musi być identyczne** z nazwą katalogu (`skills/<name>/`).
- Nazwa w formacie `kebab-case`, małe litery, bez polskich znaków.
- `tags` - co najmniej 3 słowa kluczowe po angielsku.
- `version` - format `"X.Y"` (np. `"1.0"`).

### Wymagana zawartość SKILL.md

Skill musi zawierać:
1. **Cel** - 2-4 zdania opisujące przeznaczenie.
2. **Zasady nadrzędne** - minimum 3, zawsze obowiązujące reguły (sprawdzalne obiektywnie).
3. **Etapy pracy** - minimum 3 etapy, ostatni musi być etapem weryfikacji z odesłaniem do checklisty.

Przed uruchomieniem CI sprawdź też reguły z [walidatora skilli](scripts/validate_skills.py).

- Treść po frontmatter ma najwyżej 500 wierszy. Pliki Markdown dłuższe niż 100 wierszy w `references/`,
  `examples/` i `checklists/` mają spis treści w pierwszych 15 wierszach.
- Dodaj sekcję `# Pytania do użytkownika` z zasadą `Ask: window` i odwołanie do `procedures/plain-language.md`.
  Połącz instrukcję z checklistą, która obejmuje prosty język.
- Pierwszy wpis w historii zmian skilla i wersja w tabeli README muszą odpowiadać wersji w `SKILL.md`.

### Zasada rzetelności (obowiązkowa we wszystkich skillach)

Każdy skill w FlowKit działa na zasadzie **„brak źródła = brak treści"**. Skill nigdy nie może zmyślać faktów, terminów, właścicieli ani wymagań. Brak danych oznacza się jako `DO POTWIERDZENIA` (w skillach z rejestrem tematów także `OPEN-NNN`) lub `Brak danych`.

---

## 2. Jak dodać nowego skilla krok po kroku

```bash
# 1. Zacznij od aktualnego develop
git clone --branch develop https://github.com/marant6891/flowkit.git
cd flowkit
git switch -c feat/moj-nowy-skill

# 2. Skopiuj szablon i dopasuj pole name do katalogu
cp -r skills/_template skills/flowkit-moj-nowy-skill
mv skills/flowkit-moj-nowy-skill/SKILL.template.md skills/flowkit-moj-nowy-skill/SKILL.md

# 3. Uzupełnij instrukcje, historię zmian, szablony i checklisty.
# 4. Opisz skill w README, docs/USAGE.md i .github/copilot-instructions.md.
# 5. Dodaj 10 przypadków w tests/evals/triggers.yaml, w tym co najmniej 3 negatywne.
git add skills/flowkit-moj-nowy-skill README.md docs/USAGE.md .github/copilot-instructions.md tests/evals/triggers.yaml
python scripts/validate_all.py

# 6. Po udanej walidacji otwórz PR do develop
git commit -m "feat: add flowkit-moj-nowy-skill"
git push -u origin feat/moj-nowy-skill
gh pr create --draft --base develop
```

---

## 3. Standardy jakości (Code Review)

Pull Request zostanie odrzucony, jeśli:
- Skill zawiera zmyślone przykłady danych klientów, produktów lub dat.
- Frontmatter SKILL.md nie zawiera wymaganych pól lub `name` ≠ nazwa katalogu.
- Brak katalogu `templates/` z co najmniej jednym plikiem.
- Wewnętrzne linki w SKILL.md prowadzą do nieistniejących plików.
- Treść SKILL.md przekracza 500 linii albo plik pomocniczy dłuższy niż 100 linii nie ma spisu treści.
- W commicie znajdują się dane wrażliwe (tokeny, klucze API, hasła, nazwy klientów produkcyjnych).

---

## 4. Zgłaszanie pomysłów bez implementacji

Otwórz Issue używając szablonu **„Propozycja nowego skilla"** dostępnego w zakładce [Issues](https://github.com/marant6891/flowkit/issues/new/choose). Opisz scenariusz biznesowy, grupę docelową i oczekiwany format wyjścia.

Błąd zgłoś formularzem **„Zgłoszenie błędu”** w tej samej zakładce. Pytania i luźne pomysły na rozwój zostaw w [Discussions](https://github.com/marant6891/flowkit/discussions).

---

## 5. Licencja

Wnosząc wkład, zgadzasz się, że Twój kod jest udostępniany na licencji [MIT](LICENSE).

