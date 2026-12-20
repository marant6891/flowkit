"""Regresja kontroli zmian dokumentów PT/PRD."""
import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "skills/flowkit-client-pt-prd-writer/scripts/check_document_changes.py"
sys.path.insert(0, str((ROOT / SCRIPT).parent))
sys.path.insert(0, str(ROOT / "runtime"))

import check_document_changes as changes  # noqa: E402
import flowkit_exec as fx  # noqa: E402


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "base.md"
        self.copy = Path(tmp.name) / "copy.md"
        self.base.write_bytes(b"# PT\nFR-01 A\nFR-02 B\n")
        shutil.copyfile(self.base, self.copy)
        self.plan = changes.compare(self.base, self.copy)

    def report(self):
        return changes.compare(self.base, self.copy)

    def test_noop(self):
        changes.verify(self.report(), self.plan)
        self.assertEqual(self.report()["changes"], [])

    def test_renumber(self):
        self.copy.write_bytes(self.base.read_bytes().replace(b"FR-02", b"FR-03"))
        with self.assertRaises(ValueError):
            changes.verify(self.report(), self.plan)

    def test_reorder(self):
        self.copy.write_bytes(b"# PT\nFR-02 B\nFR-01 A\n")
        with self.assertRaises(ValueError):
            changes.verify(self.report(), self.plan)

    def test_duplicate(self):
        self.copy.write_bytes(self.base.read_bytes() + b"FR-02 B\n")
        self.assertEqual(self.report()["changes"][0]["op"], "ADD")

    def test_remove(self):
        self.copy.write_bytes(b"# PT\nFR-01 A\n")
        self.assertEqual(self.report()["changes"][0]["op"], "REMOVE")

    def test_missing_source(self):
        self.copy.write_bytes(b"# PT\n")
        with self.assertRaisesRegex(ValueError, "SRC"):
            changes.verify(self.report(), self.report())

    def test_missing_reason(self):
        self.copy.write_bytes(b"# PT\nFR-01 A\n")
        plan = self.report()
        plan["changes"][0]["source"] = "SRC-001"
        with self.assertRaisesRegex(ValueError, "uzasadnienie"):
            changes.verify(self.report(), plan)

    def test_exact_change_only(self):
        self.copy.write_bytes(b"# PT\nFR-01 C\nFR-02 B\n")
        plan = self.report()
        plan["changes"][0].update(source="SRC-002", reason="Nowy wariant FR-01")
        changes.verify(self.report(), plan)
        self.copy.write_bytes(b"# PT\nFR-01 D\nFR-02 B\n")
        with self.assertRaises(ValueError):
            changes.verify(self.report(), plan)

    def test_wrong_version(self):
        self.base.write_bytes(b"v2")
        with self.assertRaisesRegex(ValueError, "bazowa"):
            changes.verify(self.report(), self.plan)

    def test_same_path(self):
        with self.assertRaises(ValueError):
            changes.compare(self.base, self.base)

    def test_executor(self):
        for role in ("analyst", "verifier", "orchestrator"):
            self.assertIsNone(fx.check(role, ["python", SCRIPT, "a.md", "b.md", "--plan", "p.json"]))


@unittest.skipUnless(importlib.util.find_spec("docx"), "wymaga python-docx")
class Word(unittest.TestCase):
    def setUp(self):
        import docx
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "base.docx"
        self.copy = Path(tmp.name) / "copy.docx"
        self.doc = docx.Document()
        self.doc.add_heading("PT", level=1)
        self.doc.add_paragraph("Zakres")
        table = self.doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "FR-01"
        table.cell(1, 0).text = "FR-02"
        self.doc.save(self.base)

    def kinds(self):
        self.doc.save(self.copy)
        return [c["before"][1] for c in changes.compare(self.base, self.copy)["changes"] if c["before"]]

    def test_empty_word(self):
        import docx
        docx.Document().save(self.copy)
        with self.assertRaises(ValueError):
            changes.compare(self.base, self.copy)

    def test_row(self):
        self.doc.tables[0].cell(1, 1).text = "Nowa reguła"
        self.assertEqual(self.kinds(), ["tr"])

    def test_style(self):
        self.doc.paragraphs[1].style = "Heading 2"
        self.assertIn("p", self.kinds())

    def test_table_shape(self):
        self.doc.tables[0].autofit = False
        self.assertIn("tbl", self.kinds())

    def test_comment_part(self):
        shutil.copyfile(self.base, self.copy)
        with ZipFile(self.copy, "a") as archive:
            archive.writestr("word/comments.xml", "<comments/>")
        self.assertEqual(changes.compare(self.base, self.copy)["changes"][0]["after"][1], "word/comments.xml")

    def test_header(self):
        self.doc.sections[0].header.paragraphs[0].text = "Nagłówek"
        self.kinds()
        self.assertIn("word/header1.xml", str(changes.compare(self.base, self.copy)))

    def test_approved_edit_then_regression(self):
        self.doc.tables[0].cell(0, 1).text = "Kwartał"
        self.doc.save(self.copy)
        plan = changes.compare(self.base, self.copy)
        for item in plan["changes"]:
            item.update(source="SRC-007", reason="Zmieniono okres FR-01")
        changes.verify(changes.compare(self.base, self.copy), plan)
        self.doc.tables[0].cell(1, 0).text = "FR-99"
        self.doc.save(self.copy)
        with self.assertRaises(ValueError):
            changes.verify(changes.compare(self.base, self.copy), plan)
