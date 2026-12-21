"""Regresja starszych rejestrów i recenzji PT przed akceptacją."""
import copy
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "skills/flowkit-client-pt-prd-writer/scripts/review_client.py"
sys.path.insert(0, str((ROOT / SCRIPT).parent))
sys.path.insert(0, str(ROOT / "runtime"))

import review_client as rc  # noqa: E402
import source_check as sources  # noqa: E402
import flowkit_exec as fx  # noqa: E402


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.doc = self.root / "pt.md"
        self.doc.write_text(
            "| Nr | Założenie | Jak sprawdzimy |\n|---|---|---|\n"
            "| Z-07 | Lista odświeża się po odpowiedzi | US-001/S2 |\n\n"
            "## US-001: Start (FR-001)\n\n"
            "| Scenariusz | Mając | Gdy | Wtedy |\n|---|---|---|---|\n"
            "| S2 | Brak sieci | Start | Lista z pamięci |\n", encoding="utf-8")
        self.base = rc.inventory(self.doc)
        self.review = copy.deepcopy(self.base)
        self.row = self.review["reviews"]["Z-07"]
        self.row.update(result="GAP", reason="Brak sieci nie sprawdza opóźnionej odpowiedzi.")
        self.output = self.root / "wynik"

    def test_registered_source_takes_priority(self):
        path = self.root / "register.md"
        path.write_text("| Klient | Wewnętrzne | Podstawa |\n|---|---|---|\n"
                        "| Z-07 | ASSUMPTION-007 | SRC-001 |\n\n"
                        "| Element | Źródło |\n|---|---|\n| Z-07 | - |\n", encoding="utf-8")
        errors, _, _ = rc.quality.check_document(self.doc, "client", path)
        self.assertIn("Z-07: brak źródła", str(errors))

    def test_ambiguous_comment_anchor(self):
        if not importlib.util.find_spec("docx"):
            self.skipTest("wymaga python-docx")
        import docx
        original = docx.Document()
        if not hasattr(original, "add_comment"):
            self.skipTest("wymaga python-docx 1.2")
        original.add_paragraph("Dwa razy")
        original.add_paragraph("Dwa razy")
        path = self.root / "powtórzenie.docx"
        original.save(path)
        with self.assertRaisesRegex(ValueError, "kotwica"):
            rc.annotate(path, [{"anchor": "Dwa razy", "comment": "Kontrola"}])

    def test_inventory(self):
        self.assertEqual(self.row["links"], ["US-001/S2"])
        self.assertIn("Brak sieci", self.review["evidence"]["US-001/S2"])

    def assumption(self, check):
        self.doc.write_text("| Nr | Założenie | Czego dotyczy | Jak sprawdzimy przy odbiorze |\n|---|---|---|---|\n"
                            f"| Z-01 | Rozliczenie jest miesięczne. | K-01 | {check} |\n", encoding="utf-8")
        base = rc.inventory(self.doc)
        review = copy.deepcopy(base)
        review["reviews"]["Z-01"].update(result="OK", reason="Opis podaje datę i wynik.")
        return base, review

    def test_acceptance_check_is_evidence_for_assumption(self):
        base, review = self.assumption("Faktura powstaje 1. dnia miesiąca")
        self.assertEqual(review["reviews"]["Z-01"]["links"], ["Z-01/ODBIÓR"])
        rc.validate(base, review)
        review["evidence"]["Z-01/ODBIÓR"] = "inna treść"
        with self.assertRaises(ValueError):
            rc.validate(base, review)

    def test_reference_or_empty_acceptance_check_is_not_evidence(self):
        for check in ("", "-", "Do ustalenia", "US-009/S1, TEST-009"):
            base, review = self.assumption(check)
            self.assertNotIn("Z-01/ODBIÓR", base["evidence"], check)
            with self.assertRaises(ValueError, msg=check):
                rc.validate(base, review)

    def test_missing_row(self):
        self.review["reviews"].clear()
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_wrong_version(self):
        self.review["sha256"] = "inna wersja"
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_no_reason(self):
        self.row["reason"] = " "
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_changed_evidence(self):
        self.review["evidence"].clear()
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_no_silent_removal(self):
        self.row["links"].clear()
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_unknown_test(self):
        self.row.update(result="OK", links=["US-001/S2", "TEST-987"])
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_internal_markers(self):
        self.review["questions"] = ["Kto zatwierdza OPEN-001?"]
        with self.assertRaises(ValueError):
            rc.validate(self.base, self.review)

    def test_report_and_questions_separate(self):
        self.review["questions"] = ["Która lista ma być widoczna?"]
        self.assertEqual(rc.publish(self.doc, None, self.review, self.output), 4)
        self.assertIn("GAP", (self.output / "raport.md").read_text("utf-8"))
        self.assertNotIn("GAP", (self.output / "pytania.md").read_text("utf-8"))

    def test_review_uses_custom_heading_and_exclusion(self):
        fixture = ROOT / "tests" / "fixtures" / "pt-client" / "zalozenia-realizacji.md"
        text = fixture.read_text(encoding="utf-8").replace("Kwestie do wyjaśnienia", "Decyzje klienta")
        text = "\n".join(line for line in text.splitlines() if not line.startswith("| Z-03 |"))
        self.doc.write_text(text + "\nAkceptacja nie obejmuje kwestii K-01.\n", encoding="utf-8")
        self.assertTrue(rc.find_issues(self.doc, "client"))
        self.assertFalse(rc.find_issues(self.doc, "client", "Decyzje klienta", False))
        review = rc.inventory(self.doc)
        for row in review["reviews"].values():
            row.update(result="OPEN", reason="Wymaga decyzji")
        rc.publish(self.doc, None, review, self.output, questions_heading="Decyzje klienta", no_assumptions=True)
        report = (self.output / "raport.md").read_text("utf-8")
        self.assertNotIn("bez założenia realizacji", report)
        self.assertNotIn("bez punktu w sekcji", report)

    def test_no_overwrite(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            rc.publish(self.doc, None, self.review, self.output)

    def test_roles(self):
        args = ["python", SCRIPT, "pt.md", "--output", "wynik"]
        self.assertIsNone(fx.check("analyst", args))
        self.assertIsNotNone(fx.check("verifier", args))

    @unittest.skipUnless(importlib.util.find_spec("docx"), "wymaga python-docx")
    def test_word_copy(self):
        import docx
        original = docx.Document()
        if not hasattr(original, "add_comment"):
            self.skipTest("wymaga python-docx 1.2")
        original.add_paragraph("Oryginalny akapit")
        path = self.root / "pt.docx"
        original.save(path)
        before = path.read_bytes()
        review = rc.inventory(path)
        review["findings"].append(dict(anchor="Oryginalny akapit", severity="NOTE", comment="Sprawdź zakres."))
        self.assertEqual(rc.publish(path, None, review, self.output), 4)
        result = docx.Document(self.output / "recenzja.docx")
        self.assertEqual(len(result.comments), 1)
        self.assertEqual(result.paragraphs[0].text, "Oryginalny akapit")
        self.assertEqual(path.read_bytes(), before)

    def legacy(self, text):
        path = self.root / "register.md"
        path.write_text(text, encoding="utf-8")
        return list(sources.legacy_sources(rc.quality.read_elements(path)[0]))

    def test_group_not_proof(self):
        mapped = self.legacy("## Sekcje rozdziałów -> źródła\n- 5 FR-001..003: SRC-001")
        self.assertEqual([x[0] for x in mapped], ["FR-001", "FR-002", "FR-003"])
        self.assertTrue(all(x[3] for x in mapped))

    def test_no_implicit_section(self):
        self.assertFalse(self.legacy("## Sekcje rozdziałów -> źródła\n- 8 Integracje: SRC-001"))

    def test_range_limits(self):
        self.assertEqual(sources.expand_ranges("SRC-002..004"), "SRC-002 SRC-003 SRC-004")
        self.assertFalse(sources.expand_ranges("FR-004..001"))
        self.assertFalse(sources.expand_ranges("FR-001..999"))

    def test_share_legacy_basis(self):
        rows = self.legacy("| Klient | Wewnętrzne | Podstawa |\n|---|---|---|\n"
                           "| K-02 / Z-04, Z-08 | OPEN-002 | SRC-006 (FR-009) |")
        self.assertEqual([x[0] for x in rows], ["Z-04", "Z-08"])

    def test_assumption_table(self):
        rows = self.legacy("| Założenie | Pozycja robocza | Podstawa wyboru |\n|---|---|---|\n"
                           "| Z-02 | ASSUMPTION-002 | Wzorzec z projektu |\n")
        self.assertIn("ASSUMPTION-002", rows[0][2])
