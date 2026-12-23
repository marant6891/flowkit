"""Testy check_client_version.py: założenia realizacji i klauzula akceptacji."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "flowkit-client-pt-prd-writer" / "scripts"))

import check_client_version as ccv  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "pt-client" / "zalozenia-realizacji.md"
CLAUSE = "Akceptacja tego dokumentu w całości oznacza zatwierdzenie poniższych założeń."


class TestAssumptionsSection(unittest.TestCase):
    def check(self, text: str, mode: str = "client") -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dokument.md"
            path.write_text(text, encoding="utf-8")
            return ccv.find_issues(path, mode)

    def test_proposed_in_body(self):
        self.assertTrue(self.check("Z-01: PROPOSED"))

    def test_conflict_in_questions(self):
        self.assertIn("wewnętrzny status", str(self.check("## Kwestie do wyjaśnienia\nK-01: CONFLICT")))

    def test_approved_in_final(self):
        self.assertIn("wewnętrzny status", str(self.check("Z-01: APPROVED", "final")))

    def test_domain_status_allowed(self):
        self.assertEqual(self.check("Status zamówienia to APPROVED."), [])

    def test_natural_proposal_allowed(self):
        self.assertEqual(self.check("Propozycja do akceptacji. Rozliczenia miesięczne."), [])

    def test_fixture_with_clause_passes(self):
        self.assertEqual(ccv.find_issues(FIXTURE, "client"), [])

    def test_assumptions_without_clause_fail(self):
        text = FIXTURE.read_text(encoding="utf-8").replace(CLAUSE, "Poniżej założenia.")
        issues = self.check(text)
        self.assertTrue(any("klauzuli" in issue for issue in issues), issues)

    def test_clause_wrapped_over_lines_is_found(self):
        text = FIXTURE.read_text(encoding="utf-8").replace(
            CLAUSE, "Akceptacja tego dokumentu\nw całości oznacza zatwierdzenie poniższych założeń.")
        self.assertEqual(self.check(text), [])

    def test_assumption_written_as_question_fails(self):
        text = FIXTURE.read_text(encoding="utf-8").replace(
            "Rozliczenia obsługują wyłącznie okres miesięczny.", "Czy rozliczenia są miesięczne?")
        issues = self.check(text)
        self.assertTrue(any("Z-01 jest pytaniem" in issue for issue in issues), issues)

    def test_reference_to_missing_assumption_fails(self):
        text = FIXTURE.read_text(encoding="utf-8").replace("(założenie Z-01)", "(założenie Z-07)")
        issues = self.check(text)
        self.assertTrue(any("Z-07 bez punktu" in issue for issue in issues), issues)

    def test_document_without_assumptions_needs_no_clause(self):
        text = "# Dokument\n\n## 1. Cel\n\nSystem nalicza opłatę abonamentową.\n"
        self.assertEqual(self.check(text), [])

    def test_no_assumptions_requires_exclusion_sentence(self):
        text = FIXTURE.read_text(encoding="utf-8").replace("| Z-03 | Raport grupuje przychód według produktu. | K-01 |\n", "")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dokument.md"
            path.write_text(text, encoding="utf-8")
            issues = ccv.find_issues(path, "client", assumptions=False)
            self.assertTrue(any("Akceptacja nie obejmuje" in issue and "K-01" in issue for issue in issues), issues)
            path.write_text(text + "\nAkceptacja nie obejmuje kwestii z rozdziału 3: elementy, których dotyczą, "
                            "wymagają decyzji przed ich realizacją.\n", encoding="utf-8")
            self.assertEqual(ccv.find_issues(path, "client", assumptions=False), [])

    def test_client_decision_assumption_covers_question(self):
        """Kwestia bez bezpiecznego wariantu ma założenie, więc klient akceptuje dokument w całości."""
        text = ("# PT\n\nWdrożenie: do ustalenia (K-01).\n\n## Założenia realizacji\n\n"
                "Akceptacja tego dokumentu w całości oznacza zatwierdzenie poniższych założeń.\n\n"
                "| Nr | Założenie | Czego dotyczy | Jak sprawdzimy przy odbiorze |\n|---|---|---|---|\n"
                "| Z-01 | Zamawiający wskaże termin wdrożenia przed startem prac. | K-01 | Decyzja zapisana w dokumencie |\n\n"
                "## Kwestie do wyjaśnienia\n\n| Nr | Kwestia |\n|---|---|\n| K-01 | Termin wdrożenia |\n")
        self.assertEqual(self.check(text), [])
        without = "\n".join(line for line in text.splitlines() if not line.startswith("| Z-01"))
        self.assertIn("K-01 bez założenia", str(self.check(without)))

    def test_every_question_keeps_assumption_rule(self):
        skill = Path(ccv.__file__).resolve().parents[1]
        for name in ("references/acceptance-assumptions.md", "references/decision-policy.md",
                     "checklists/final-review-checklist.md"):
            text = (skill / name).read_text(encoding="utf-8")
            self.assertIn("Zamawiający wskaże <co> przed startem prac", text, name)
            self.assertNotIn("bez Z i zastosuj", text, name)

    def test_exclusion_must_match(self):
        blocks = [ccv.Block("1", "Akceptacja nie obejmuje kwestii K-02.")]
        self.assertTrue(ccv.exclusion_issues(blocks, {"K-01"}))
        self.assertFalse(ccv.exclusion_issues(blocks, {"K-02"}))

    def test_exclusion_requires_actual_section(self):
        for label in ("999", "Inne", "3.1", "3", "Kwestie do wyjaśnienia"):
            with self.subTest(label=label):
                blocks = [ccv.Block("1", f"Akceptacja nie obejmuje kwestii z rozdziału {label}.")]
                errors = ccv.exclusion_issues(blocks, {"K-01"}, "3. Kwestie do wyjaśnienia")
                self.assertEqual(bool(errors), label in {"999", "Inne", "3.1"})

    def test_final_mode_checks_assumptions_too(self):
        text = FIXTURE.read_text(encoding="utf-8")
        text = text.split("## 3. Kwestie")[0].replace(" Do ustalenia (K-01).", "")
        text = text.replace("| Z-03 | Raport grupuje przychód według produktu. | K-01 |\n", "")
        text = text.replace("Akceptacja nie obejmuje kwestii z rozdziału 3: elementy, których dotyczą, "
                            "wymagają decyzji przed ich realizacją.\n", "")
        self.assertEqual(self.check(text, "final"), [])
        self.assertTrue(self.check(text.replace(CLAUSE, "Założenia:"), "final"))

    def test_summary_and_header_stay_clean(self):
        base = FIXTURE.read_text(encoding="utf-8")
        title = base.splitlines()[0]
        summary = title + "\n\n| Pole | Wartość |\n|---|---|\n| Klient | {meta} |\n\n## Streszczenie zarządcze\n\nZmiana dotyczy rozliczeń.{extra}\n"
        self.assertEqual(self.check(base.replace(title, summary.format(meta="Do wskazania", extra=""), 1)), [])
        cases = [("Do wskazania", " Kwestie wymagające decyzji opisano w rozdziale 3."),
                 ("Do wskazania", " Okres rozliczeń: do ustalenia (K-01)."),
                 ("Do wskazania", " Rozliczenia są miesięczne (założenie Z-01)."),
                 ("Zamawiający (K-01)", "")]
        for meta, extra in cases:
            with self.subTest(meta=meta, extra=extra):
                issues = self.check(base.replace(title, summary.format(meta=meta, extra=extra), 1))
                self.assertTrue(any("streszczeniu" in issue for issue in issues), issues)

    def test_skill_templates_carry_the_clause(self):
        skill = ROOT / "skills" / "flowkit-client-pt-prd-writer"
        for name in ("references/acceptance-assumptions.md", "templates/client-pt-prd-template.md",
                     "templates/client-pt-prd-compact-template.md"):
            with self.subTest(name=name):
                text = " ".join((skill / name).read_text(encoding="utf-8").split())
                self.assertIn("Akceptacja tego dokumentu w całości oznacza zatwierdzenie", text)


if __name__ == "__main__":
    unittest.main()
