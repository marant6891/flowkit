"""Testy skryptu check_pt_quality.py (kompletność i spójność dokumentu PT/PRD)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "flowkit-client-pt-prd-writer" / "scripts"))
sys.path.insert(0, str(ROOT / "runtime"))

import check_pt_quality as quality  # noqa: E402
import flowkit_exec as fx  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "pt-quality"


class TestPtQuality(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_good_working_document_has_no_errors(self):
        errors, warnings, summary = quality.check_document(FIXTURES / "pt-good-working.md")
        self.assertEqual((errors, warnings), ([], []))
        self.assertIn("Tryb: working", summary)
        self.assertIn("Pokrycie: 3/3 FR ma scenariusz lub test", summary)

    def test_good_client_document_passes_without_warnings(self):
        errors, warnings, summary = quality.check_document(
            FIXTURES / "pt-good-client.md", register=FIXTURES / "pt-good-client-register.md")
        self.assertEqual((errors, warnings), ([], []))
        self.assertIn("Źródła: 4/4 elementów ma podane źródło", summary)
        self.assertIn("Tryb: client", summary)

    def test_bad_document_reports_each_problem(self):
        errors, warnings, _ = quality.check_document(FIXTURES / "pt-bad-working.md")
        text = "\n".join(errors)
        for expected in ("komentarz szablonu", "FR-001 zdefiniowano drugi raz",
                         "SRC-009: odwołanie bez definicji", "OPEN-002: odwołanie bez definicji",
                         "FR-003: pusta kolumna „Kryterium akceptacji”", "US-001: brak scenariusza",
                         "US-002: scenariusz z pustym krokiem", "„[Nazwa zmiany]”", "Proponowane / Zaakceptowane",
                         "'High' → 'Wysoki'"):
            self.assertIn(expected, text)
        notes = "\n".join(warnings)
        for expected in ("FR-4: numer ma inną długość", "brak FR-002", "UNCOVERED: FR-003", "ORPHAN: TEST-001", "US-002: user story bez odwołania",
                         "wypełniacz", "bagatelizujące", "streszczenie ma 7 zdań"):
            self.assertIn(expected, notes)

    def check_text(self, text, register=None, mode="auto"):
        path = Path(self.tmp) / "dokument.md"
        path.write_text(text, encoding="utf-8")
        file = None
        if register is not None:
            file = Path(self.tmp) / "rejestr.md"
            file.write_text(register, encoding="utf-8")
        errors, warnings, summary = quality.check_document(path, mode, file)
        return "\n".join(errors), "\n".join(warnings), summary

    REQUIREMENT = ("| ID | Wymaganie | Kryterium akceptacji | Źródło |\n|---|---|---|---|\n"
                   "| FR-001 | Kolumna „Termin płatności” na liście | Widoczna | SRC-001 |\n\n")
    MATERIALS = "| ID | Źródło |\n|---|---|\n| SRC-001 | Zgłoszenie |\n\n"
    ORIGIN = "| Element | Wymaganie | Skąd wartość | Gdy brak wartości |\n|---|---|---|---|\n"

    def test_every_numbered_element_needs_source(self):
        errors, warnings, summary = self.check_text(
            self.MATERIALS + self.REQUIREMENT
            + "| ID | System | Zakres |\n|---|---|---|\n| INT-001 | Bramka SMS | Przypomnienie |\n"
              "| INT-002 | ERP | Termin (SRC-001) |\n\n"
              "| ID | Ryzyko | Źródło |\n|---|---|---|\n| RISK-001 | Brak danych | Do potwierdzenia |\n\n"
              "- **NFR-001** Odpowiedź w 2 sekundy.\n\n### US-001: Lista (FR-001)\n\nJako księgowy (SRC-001).\n")
        for ident in ("INT-001", "RISK-001", "NFR-001"):
            self.assertIn(f"{ident}: brak źródła", errors)
        for ident in ("INT-002", "FR-001", "US-001"):
            self.assertNotIn(f": {ident}: brak źródła", errors)
        self.assertIn("Źródła: 3/6 elementów ma podane źródło", summary)
        self.assertIn("FR-001: wymaganie pokazuje dane", warnings)

    def test_data_origin_is_complete_or_open(self):
        base = self.MATERIALS + self.REQUIREMENT
        errors, warnings, _ = self.check_text(base + self.ORIGIN + "| Termin | FR-001 | ERP, pole DueDate | kreska |\n")
        self.assertNotIn("pochodzenie danych", errors)
        self.assertNotIn("pokazuje dane", warnings)
        errors, _, _ = self.check_text(base + self.ORIGIN + "| Termin | FR-001 | do potwierdzenia | kreska |\n")
        self.assertIn("brak wartości „Skąd wartość”", errors)
        errors, _, _ = self.check_text(base + self.ORIGIN + "| Termin | FR-001 | OPEN-001 |  |\n")
        self.assertNotIn("pochodzenie danych", errors)
        _, warnings, _ = self.check_text(base + "- **Pochodzenie danych:** kolumna (FR-001) z ERP (SRC-001)\n")
        self.assertNotIn("pokazuje dane", warnings)

    def test_client_document_is_compared_with_register(self):
        document = ("| ID | Wymaganie | Kryterium akceptacji |\n|---|---|---|\n"
                    "| FR-001 | Kolumna „Termin” | Widoczna |\n| FR-002 | Filtr listy | Zawęża listę |\n\n"
                    "| ID | System |\n|---|---|\n| INT-001 | Bramka SMS |\n")
        register = ("| ID | Źródło |\n|---|---|\n| SRC-001 | Zgłoszenie |\n| SRC-002 | Opis ERP |\n\n"
                    "| Element | Co opisuje | Źródło |\n|---|---|---|\n| FR-001 | Kolumna | SRC-001 |\n"
                    "| FR-002 | Filtr | - |\n| FR-009 | Usunięte | SRC-007 |\n")
        errors, warnings, summary = self.check_text(document, register)
        self.assertIn("INT-001: element dokumentu bez wpisu w rejestrze", errors)
        self.assertIn("FR-002: brak źródła w rejestrze", errors)
        self.assertIn("źródła spoza listy materiałów: SRC-007", errors)
        self.assertIn("których nie ma w dokumencie: FR-009", warnings)
        self.assertIn("źródła bez odwołania: SRC-002", warnings)
        self.assertIn("Źródła: 1/3 elementów ma podane źródło", summary)
        errors, warnings, _ = self.check_text(document)
        self.assertNotIn("rejestr", errors)
        self.assertIn("podaj rejestr pochodzenia", warnings)

    def test_templates_and_examples_use_polish_gherkin_keywords(self):
        """Szablony i przykłady PT/PRD oraz warsztatu nie wracają do Given/When/Then (nazwa formatu jest dozwolona)."""
        skills = Path(quality.__file__).resolve().parents[2]
        paths = [*(skills / "flowkit-client-pt-prd-writer").glob("templates/*.md"),
                 *(skills / "flowkit-client-pt-prd-writer").glob("examples/*.md"),
                 *(skills / "flowkit-requirements-workshop").glob("templates/*.md")]
        self.assertGreaterEqual(len(paths), 3)
        for path in paths:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                line = line.replace("Given-When-Then", "")
                self.assertIsNone(quality.ENGLISH_GHERKIN.search(line), f"{path.name}:{number}: {line.strip()}")

    def test_client_template_with_id_in_second_column_and_own_numbering(self):
        before = (FIXTURES / "pt-client-template.md").read_bytes()
        errors, warnings, summary = quality.check_document(FIXTURES / "pt-client-template.md")
        self.assertEqual((FIXTURES / "pt-client-template.md").read_bytes(), before)  # kontrola niczego nie zmienia
        self.assertEqual(errors, [])
        notes = "\n".join(warnings)
        self.assertIn("FR-01: numer ma inną długość", notes)
        self.assertIn("zostaw numerację klienta", notes)
        self.assertNotIn("UNCOVERED", notes)
        self.assertIn("Pokrycie: 3/3 FR ma scenariusz lub test", summary)

    def test_screen_requirement_with_screenshot_but_without_mockup_is_noted(self):
        path = Path(self.tmp) / "pt.md"
        path.write_text("# PT\n\n## Źródła\n\n- Zrzut ekranu Faktura, edycja (12.12.2026)\n\n## Wymagania\n\n"
                        "| ID | Wymaganie | Kryterium akceptacji |\n|---|---|---|\n"
                        "| FR-001 | Nowe pole Numer zamówienia na ekranie faktury | Pole jest widoczne |\n",
                        encoding="utf-8")
        _, warnings, _ = quality.check_document(path)
        self.assertIn("FR-001 dotyczą ekranu", "\n".join(warnings))
        path.write_text(path.read_text(encoding="utf-8") + "\nRysunek 1. Makieta ekranu faktury\n", encoding="utf-8")
        _, warnings, _ = quality.check_document(path)
        self.assertNotIn("dotyczą ekranu", "\n".join(warnings))

    def test_english_gherkin_keywords_fail_but_polish_and_column_headers_pass(self):
        path = Path(self.tmp) / "pt.md"
        path.write_text("# PT\n\nUS-001: Przekazanie numeru KSeF (FR-001)\n\n"
                        "Given faktura ma numer KSeF. When Billing synchronizuje fakturę. Then Fakturynka otrzymuje numer.\n\n"
                        "| ID | Wymaganie | Kryterium akceptacji |\n|---|---|---|\n"
                        "| FR-001 | Przekazanie numeru | Mając fakturę z numerem, gdy trwa synchronizacja, wtedy numer trafia dalej. |\n",
                        encoding="utf-8")
        errors, _, _ = quality.check_document(path)
        self.assertIn("angielskie słowo kluczowe scenariusza „Given”", "\n".join(errors))
        errors, _, _ = quality.check_document(FIXTURES / "pt-good-working.md")
        self.assertNotIn("słowo kluczowe", "\n".join(errors))

    MESSAGE = ("## 9. API\n\nPrzykład:\n\n```json\n{\"chart_id\": 1, \"items\": [{\"label\": \"A\", \"value\": 2}]}\n```\n\n")
    FIELDS = ("| Pole | Typ | Wymagane | Opis |\n|---|---|---|---|\n| `chart_id` | liczba | Tak | Numer wykresu |\n"
              "| `items[]` | lista | Tak | Pozycje |\n| `items[].label` | tekst | Tak | Etykieta |\n")

    def message_errors(self, text):
        path = Path(self.tmp) / "api.md"
        path.write_text("# PT\n\n" + text, encoding="utf-8")
        errors, _, _ = quality.check_document(path)
        return "\n".join(e for e in errors if "przykład" in e)

    def test_message_example_needs_field_table(self):
        self.assertIn("bez tabeli opisu pól", self.message_errors(self.MESSAGE))
        self.assertIn("pola przykładu bez opisu w tabeli pól: value", self.message_errors(self.MESSAGE + self.FIELDS))
        complete = self.FIELDS + "| `items[].value` | liczba | Tak | Liczba punktów |\n"
        self.assertEqual(self.message_errors(self.MESSAGE + complete), "")

    def test_xml_example_fields_and_plain_code_block(self):
        xml = "## 9. API\n\n```xml\n<chart id=\"1\"><name>A</name></chart>\n```\n\n"
        self.assertIn("pola przykładu bez opisu w tabeli pól: id", self.message_errors(
            xml + "| Pole | Opis |\n|---|---|\n| `chart` | Wykres |\n| `name` | Nazwa |\n"))
        self.assertEqual(self.message_errors("## 9. API\n\n```\npip install x\n```\n"), "")

    def test_docx_message_example_is_checked(self):
        try:
            import docx
        except ImportError:
            self.skipTest("brak python-docx")
        document = docx.Document()
        document.add_heading("API", 2)
        for line in ("{", '  "chart_id": 1', "}"):
            document.add_paragraph().add_run(line).font.name = "Consolas"
        path = Path(self.tmp) / "api.docx"
        document.save(path)
        errors, _, _ = quality.check_document(path)
        self.assertTrue(any("bez tabeli opisu pól" in e for e in errors), errors)

    def test_docx_adjacent_cells_with_equal_values_are_not_merged(self):
        try:
            import docx
        except ImportError:
            self.skipTest("brak python-docx")
        document = docx.Document()
        document.add_heading("Ryzyka", level=1)
        table = document.add_table(rows=3, cols=4)
        rows = [("ID", "Ryzyko", "Wpływ", "Prawdopodobieństwo"),
                ("RISK-001", "Niejasny zakres", "Wysoki", "Wysoki"),
                ("RISK-002", "Opis", "Średni", "Średni")]
        for row, values in zip(table.rows, rows):
            for cell, value in zip(row.cells, values):
                cell.text = value
        merged = document.add_table(rows=2, cols=3)
        for cell, value in zip(merged.rows[0].cells, ("ID", "Zakres", "Opis")):
            cell.text = value
        merged.rows[1].cells[0].text = "SC-001"
        merged.rows[1].cells[1].merge(merged.rows[1].cells[2]).text = "Element zakresu"
        path = Path(self.tmp) / "pt.docx"
        document.save(path)
        elements, _ = quality.docx_elements(path)
        tables = [e for e in elements if isinstance(e, quality.Table)]
        self.assertEqual(tables[0].rows[0][1], ["RISK-001", "Niejasny zakres", "Wysoki", "Wysoki"])
        self.assertEqual(tables[1].rows[0][1], ["SC-001", "Element zakresu"])
        errors, _, _ = quality.check_document(path)
        self.assertFalse([e for e in errors if "RISK-00" in e and "pusta kolumna" in e], errors)

    def test_closing_section_is_not_counted_in_volume(self):
        path = Path(self.tmp) / "pt.md"
        closing = "\n".join(f"| Z-{n:02d} | " + "słowo " * 60 + f"| K-{n:02d} | Odbiór |" for n in range(1, 30))
        path.write_text("# PT\n\n## Wymagania\n\n| ID | Wymaganie | Kryterium akceptacji |\n|---|---|---|\n"
                        "| FR-001 | Zapis | Mając dane, gdy zapisze, wtedy zapis |\n\n## Kwestie do wyjaśnienia\n\n"
                        "### Założenia do realizacji\n\n| Nr | Założenie | Dotyczy | Odbiór |\n|---|---|---|---|\n"
                        + closing + "\n", encoding="utf-8")
        _, warnings, summary = quality.check_document(path)
        self.assertFalse([w for w in warnings if "objętość" in w], warnings)
        self.assertIn("słów poza limitem", "\n".join(summary))

    def cli(self, document, *args):
        import subprocess
        path = Path(self.tmp) / "pt.md"
        path.write_text(document, encoding="utf-8")
        result = subprocess.run([sys.executable, quality.__file__, str(path), *args],
                                capture_output=True, encoding="utf-8")
        return result.returncode, result.stdout

    def test_empty_fails(self):
        self.assertIn("FAIL", self.cli("")[1])

    def test_headings_only_fail(self):
        self.assertEqual(self.cli("# PT\n## Cel")[0], 1)

    def test_unverified_prose(self):
        code, output = self.cli("# PT\nSystem wysyła faktury co 7 dni.")
        self.assertEqual(code, 4)
        self.assertNotIn("PASS", output)

    def test_missing_register_path(self):
        self.assertEqual(self.cli("Tekst", "--register", str(Path(self.tmp) / "missing.md"))[0], 4)

    def test_no_ids_with_register(self):
        self.assertIn("INCOMPLETE", self.check_text("Tekst", self.MATERIALS)[1])

    def test_empty_register(self):
        self.assertIn("brak opisanych", self.check_text("Tekst", "")[1])

    def test_unrecognized_evidence(self):
        register = self.MATERIALS + "| Element | Źródło |\n|---|---|\n| FR-001 | ??? |\n"
        _, warnings, _ = self.check_text(self.REQUIREMENT, register, "client")
        self.assertIn("nie rozpoznano", warnings)

    def test_invalid_source_references_never_pass(self):
        document = FIXTURES / "pt-good-client.md"
        original = (FIXTURES / "pt-good-client-register.md").read_text(encoding="utf-8")
        register = Path(self.tmp) / "sources.md"
        for value in ("src-999", "SRC-001xyz", "brak decyzji", "decyzja", "analiza", "SRC-999..001",
                      "SRC-123..999", "SRC-001..999", "src-001..002"):
            with self.subTest(value=value):
                register.write_text(original.replace("pliku | SRC-001", "pliku | " + value), encoding="utf-8")
                errors, warnings, _ = quality.check_document(document, "client", register)
                if value == "src-001..002":
                    self.assertFalse(errors or warnings)
                else:
                    self.assertTrue(errors or any("[INCOMPLETE]" in w for w in warnings))

    def test_material_without_description(self):
        register = self.MATERIALS.strip() + "\n| SRC-002 | |\n"
        self.assertIn("pusty opis", self.check_text("Tekst", register)[1])

    def test_final_without_register(self):
        self.assertEqual(self.cli("Tekst", "--mode", "final")[0], 4)

    def test_working_without_sources_or_ids(self):
        self.assertEqual(self.cli("Tekst", "--mode", "working")[0], 4)

    def test_script_is_allowed_for_analyst_and_readonly_verifier(self):
        script = "skills/flowkit-client-pt-prd-writer/scripts/check_pt_quality.py"
        for role in ("analyst", "verifier", "orchestrator"):
            self.assertIsNone(fx.check(role, ["python", script, "d.md"]), role)


if __name__ == "__main__":
    unittest.main()
