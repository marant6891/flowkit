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
        errors, warnings, summary = quality.check_document(FIXTURES / "pt-good-client.md")
        self.assertEqual((errors, warnings), ([], []))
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

    def test_client_template_with_id_in_second_column_and_own_numbering(self):
        errors, warnings, summary = quality.check_document(FIXTURES / "pt-client-template.md")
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

    def test_script_is_allowed_for_analyst_and_readonly_verifier(self):
        script = "skills/flowkit-client-pt-prd-writer/scripts/check_pt_quality.py"
        for role in ("analyst", "verifier", "orchestrator"):
            self.assertIsNone(fx.check(role, ["python", script, "d.md"]), role)


if __name__ == "__main__":
    unittest.main()
