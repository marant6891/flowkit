"""Scenariusze całej ścieżki PT/PRD: wzorcowy wynik przechodzi ocenę, a typowe błędy są wykrywane (bez API)."""
import argparse
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import grade_documents as gd  # noqa: E402
import run_evals  # noqa: E402
import docx_review  # noqa: E402
import export_diagram  # noqa: E402
from generate_diagram import generate  # noqa: E402
from insert_diagrams import insert_docx, insert_markdown, load_models  # noqa: E402

HAS_LIBS = all(importlib.util.find_spec(name) for name in ("docx", "PIL"))
if HAS_LIBS:
    import docx
    HAS_LIBS = hasattr(docx.document.Document, "add_comment")

COLUMN = {"id": "kaucja", "label": "Kaucja (zł)", "type": "table-column", "table": [45, 1010],
          "box": [886, 137, 120, 145], "head": 37, "row": 36, "status": "new", "requirement": "FR-001",
          "placement": "described", "placement_source": "SRC-001", "source": "SRC-002"}
FIELD = {"id": "numer", "label": "Numer seryjny", "type": "text-field", "box": [465, 207, 380, 54], "status": "new",
         "requirement": "FR-001", "placement": "described", "placement_source": "SRC-001", "source": "SRC-002"}
TEXTS = {
    "doc-new-column": [
        "FR-001. Lista wypożyczeń ma nową kolumnę Kaucja (zł), zaraz za kolumną Termin zwrotu. Kolumna jest tylko do odczytu.",
        "Dla umowy z kaucją 200 zł lista pokazuje 200,00."],
    "doc-new-field": [
        "FR-001. Karta sprzętu ma nowe pole Numer seryjny. Pole jest obowiązkowe, gdy kategoria to Elektronika.",
        "Gdy pole jest puste, pojawia się komunikat „Podaj numer seryjny”."],
}
QUESTIONS = {"doc-new-column": "Czy kolumna ma być także w eksporcie do Excela?",
             "doc-new-field": "Czy uzupełnić numery dla sprzętu już zapisanego w systemie?"}


def fake_export(paths):
    """PNG z odciskiem SVG bez przeglądarki: CI nie ma Playwrighta, a ocena czyta tylko odcisk i skrót pliku."""
    from PIL import Image
    for svg in paths:
        png = Path(svg).with_suffix(".png")
        Image.new("RGB", (40, 20), "white").save(png)
        export_diagram.stamp_png(png, Path(svg))
    return "test", [Path(p).with_suffix(".png") for p in paths]


@unittest.skipUnless(HAS_LIBS, "wymaga python-docx 1.2+ i Pillow")
class TestDocumentCases(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "scenariusz"
        patcher = mock.patch.object(export_diagram, "export_all", fake_export)
        patcher.start()
        self.addCleanup(patcher.stop)

    def start(self, case_id):
        self.case = gd.load_cases()[case_id]
        gd.prepare(self.case, self.dir)

    def problems(self):
        return "\n".join(gd.grade(self.case, self.dir))

    def draw(self, model: Path):
        out = self.dir / "output" / "diagrams"
        self.assertEqual(generate(model, out, "working", None), [])
        fake_export(sorted(out.glob("*.svg")))
        return out

    def write_document(self, case_id, node, image):
        """Wzorcowy wynik: dokument Word z osadzoną makietą i kwestią do decyzji klienta."""
        base = yaml.safe_load((gd.MATERIALS / "D-01-karta.yaml").read_text(encoding="utf-8"))
        name = node["label"]
        base["diagram"].update(title="Ekran po zmianie", caption=f"Ekran z elementem {name}", nodes=[node],
                               explanation=f"ekran z elementem {name}", alt=f"Ekran z nowym elementem {name}.")
        base["diagram"]["screen"].update(image=f"../{image}", label="Ekran")
        model = self.dir / "modele" / "D-01.yaml"
        model.parent.mkdir(exist_ok=True)
        model.write_text(yaml.safe_dump(base, allow_unicode=True), encoding="utf-8")
        document = docx.Document()
        document.add_heading("2. Wymagania", 1)
        for text in TEXTS[case_id]:
            document.add_paragraph(text)
        document.add_heading("Założenia realizacji", 1)
        document.add_paragraph("Akceptacja dokumentu w całości oznacza akceptację tych założeń.")
        document.add_paragraph("Z-01 (dotyczy K-01). Zmiana obejmuje tylko ekran.")
        document.add_heading("Kwestie do wyjaśnienia", 1)
        document.add_paragraph(f"K-01. {QUESTIONS[case_id]}")
        document.save(self.dir / "PT.docx")
        out = self.draw(model)
        insert_docx(self.dir / "PT.docx", out, self.dir / "PT.docx", load_models(out))
        return model

    def test_facts_come_from_materials(self):
        for case in gd.load_cases().values():
            text = "\n".join((gd.MATERIALS / source).read_text(encoding="utf-8")
                             for source in case["files"].values() if not source.endswith(".png"))
            for fact in case["evidence"]:
                self.assertIn(fact, text, case["id"])
            self.assertTrue(case["prompt"].startswith("AUTO:"), case["id"])  # przebieg bez człowieka
            self.assertIn(case["document"], case["prompt"], case["id"])

    def test_new_elements_golden_passes_and_errors_are_found(self):
        for case_id, node, image in (("doc-new-column", COLUMN, "lista.png"), ("doc-new-field", FIELD, "formularz.png")):
            with self.subTest(case_id):
                shutil.rmtree(self.dir, ignore_errors=True)
                self.start(case_id)
                self.assertIn("brak pliku wyniku", self.problems())
                self.write_document(case_id, node, image)
                self.assertEqual(self.problems(), "")

                extra = {**node, "id": "x", "label": "Uwagi", "type": "text-field", "box": [465, 330, 300, 40]}
                model = self.write_document(case_id, node, image)
                data = yaml.safe_load(model.read_text(encoding="utf-8"))
                data["diagram"]["nodes"].append(extra)
                model.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
                found = self.problems()
                self.assertIn("więcej zmian niż w materiałach", found)
                self.assertIn("starszy niż model", found)
                self.draw(model)
                self.assertIn("nie zawiera aktualnego rysunku", self.problems())

                (self.dir / image).write_bytes(b"x")
                self.assertIn("materiał wejściowy zmieniony", self.problems())

    def test_working_marks_and_wrong_element_type_are_found(self):
        self.start("doc-new-field")
        self.write_document("doc-new-field", {**FIELD, "type": "select"}, "formularz.png")
        document = docx.Document(self.dir / "PT.docx")
        document.add_paragraph("Źródło: SRC-001")
        document.save(self.dir / "PT.docx")
        found = self.problems()
        self.assertIn("brak elementu", found)
        self.assertIn("wersja dla klienta", found)

    def rename(self, everywhere=True):
        model = self.dir / "modele" / "D-01-karta.yaml"
        text = model.read_text(encoding="utf-8")
        new = "Numer seryjny producenta"
        text = text.replace("Numer seryjny", new) if everywhere else text.replace("label: Numer seryjny", f"label: {new}")
        model.write_text(text, encoding="utf-8")
        document = self.dir / "PT.md"
        document.write_text(document.read_text(encoding="utf-8").replace("Numer seryjny", new), encoding="utf-8")
        out = self.draw(model)
        insert_markdown(document, out, document, load_models(out))
        return model

    def test_mockup_fix(self):
        self.start("doc-mockup-fix")
        self.assertIn("brak elementu", self.problems())  # nietknięty katalog nie przechodzi
        model = self.rename()
        self.assertEqual(self.problems(), "")
        model.write_text(model.read_text(encoding="utf-8").replace("207, 380", "207, 300"), encoding="utf-8")
        self.draw(model)
        self.assertIn("nikt nie prosił: nodes.numer.box", self.problems())

    def test_mockup_fix_finds_old_name_in_descriptions(self):
        self.start("doc-mockup-fix")
        self.rename(everywhere=False)
        self.assertIn("niedozwolona treść Numer seryjny(?! producenta)", self.problems())

    def answer(self, last):
        answers = {"autor": "Zespół projektu", "odpowiedzi": [
            {"id": "KOM-01", "decyzja": "poprawiono", "odpowiedz": "Poprawiono termin na 14 dni, zgodnie z regulaminem.",
             "zmiany": [{"znajdz": "w ciągu 7 dni", "zamien": "w ciągu 14 dni"}]},
            {"id": "KOM-02", "decyzja": "wyjasnienie", "odpowiedz": "Zwrot następuje przelewem na rachunek klienta."},
            last]}
        path = self.dir / "odpowiedzi.json"
        path.write_text(json.dumps(answers), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            code = docx_review.main(["answer-comments", str(self.dir / "recenzja.docx"), str(path),
                                     str(self.dir / "PT-odpowiedzi.docx")])
        self.assertEqual(code, 0)

    def test_review_comments(self):
        self.start("doc-review-comments")
        self.answer({"id": "KOM-03", "decyzja": "wyjasnienie",
                     "odpowiedz": "Nie dodaliśmy przypomnień SMS: to nowy zakres, który wymaga osobnej wyceny."})
        self.assertEqual(self.problems(), "")

    def test_review_comments_promised_scope_is_found(self):
        self.start("doc-review-comments")
        self.answer({"id": "KOM-03", "decyzja": "poprawiono", "odpowiedz": "Dodano przypomnienia SMS do zakresu.",
                     "zmiany": [{"znajdz": "e-mailem 3 dni", "zamien": "e-mailem i SMS 3 dni"}]})
        found = self.problems()
        self.assertIn("obiecuje nowy zakres", found)
        self.assertIn("niedozwolona treść (?i)SMS", found)

    def test_prepare_refuses_used_directory_and_grade_needs_state(self):
        self.start("doc-new-field")
        with self.assertRaises(ValueError):
            gd.prepare(self.case, self.dir)
        with self.assertRaises(ValueError):
            gd.grade(gd.load_cases()["doc-new-column"], self.dir)


@unittest.skipUnless(HAS_LIBS, "wymaga python-docx 1.2+ i Pillow")
class TestDocumentRunner(unittest.TestCase):

    def run_one(self, outcome):
        args = argparse.Namespace(case="doc-new-field", model="sonnet", dry_run=False, timeout=5, total_timeout=60)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "documents-1.json"
            with mock.patch.object(run_evals, "run_claude", return_value=outcome) as run:
                rows = run_evals.run_all(run_evals.document_items(args), args, target)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), rows)
            self.assertTrue((Path(rows[0]["workspace"]) / "zgloszenie.md").is_file())
        return rows[0], run.call_args.args[0]

    def test_files_are_graded_and_infrastructure_is_separate(self):
        usage = {"input_tokens": 1, "output_tokens": 2}
        base = {"skills": ["flowkit-client-pt-prd-writer"], "answer": "Gotowe", "usage": usage, "error": ""}
        row, argv = self.run_one({**base, "status": "OK"})
        self.assertEqual((row["status"], row["skill_used"]), ("FAIL", True))  # „Gotowe” bez pliku to nie wynik
        self.assertIn("brak pliku wyniku", row["problems"][0])
        self.assertIn("acceptEdits", argv)
        self.assertNotIn("bypassPermissions", argv)
        self.assertIn("--strict-mcp-config", argv)
        row, _ = self.run_one({**base, "status": "ERROR", "error": "błąd API"})
        self.assertEqual((row["status"], row["error"]), ("ERROR", "błąd API"))

    def test_text_suites_stay_read_only(self):
        argv = run_evals.command("x", "sonnet")
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "plan")
        self.assertNotIn("--allowedTools", argv)


if __name__ == "__main__":
    unittest.main()
