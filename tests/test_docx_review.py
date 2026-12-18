"""Recenzja DOCX: odczyt komentarzy, poprawki jako śledzone zmiany i odpowiedzi w wątkach."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
import flowkit_exec as fx  # noqa: E402

HAS_DOCX = importlib.util.find_spec("docx") is not None
if HAS_DOCX:
    import docx
    import docx_review as dr
    HAS_DOCX = hasattr(docx.document.Document, "add_comment")


@unittest.skipUnless(HAS_DOCX, "wymaga python-docx 1.2+")
class TestDocxReview(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.source, self.output = self.dir / "recenzja.docx", self.dir / "wynik.docx"
        doc = docx.Document()
        doc.add_heading("1. Zwroty", 1)
        first = doc.add_paragraph("Klient zwraca towar ")
        bold = first.add_run("w ciągu 7 dni")
        bold.bold = True
        first.add_run(" od zakupu.")
        doc.add_heading("2. Eksport", 1)
        second = doc.add_paragraph("System zapisuje plik CSV.")
        doc.add_paragraph("Powtórzenie. Powtórzenie.")
        doc.add_comment(second.runs, "A co z XLSX?", author="Ewa", initials="E")
        doc.add_comment([bold], "Regulamin mówi o 14 dniach.", author="Jan Kowalski", initials="JK")
        doc.save(self.source)

    def command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = dr.main([str(a) for a in args])
        return code, output.getvalue()

    def answer(self, *answers, source=None):
        path = self.dir / "odpowiedzi.json"
        path.write_text(json.dumps({"autor": "Anna Nowak", "odpowiedzi": list(answers)}), encoding="utf-8")
        return self.command("answer-comments", source or self.source, path, self.output)

    FIX = {"id": "KOM-01", "decyzja": "poprawiono", "odpowiedz": "Poprawiono na 14 dni.",
           "zmiany": [{"znajdz": "towar w ciągu 7 dni od", "zamien": "towar w ciągu 14 dni od"}]}
    EXPLAIN = {"id": "KOM-02", "decyzja": "wyjasnienie", "odpowiedz": "Zakres obejmuje tylko CSV."}

    def xml(self, part="word/document.xml", path=None):
        with zipfile.ZipFile(path or self.output) as archive:
            return dr.parse(archive.read(part))

    def test_read_comments_in_document_order_with_place(self):
        code, text = self.command("read-comments", self.source)
        self.assertEqual(code, 0)
        self.assertIn("Komentarze: 2", text)
        first, second = text.split("KOM-02")
        for expected in ("KOM-01 | Jan Kowalski", "Rozdział: 1. Zwroty", "Zaznaczono: „w ciągu 7 dni”",
                         "Akapit: Klient zwraca towar w ciągu 7 dni od zakupu.", "Regulamin mówi o 14 dniach."):
            self.assertIn(expected, first)
        self.assertIn("Rozdział: 2. Eksport", second)

    def test_correction_is_tracked_and_reply_goes_to_thread(self):
        code, text = self.answer(self.FIX, self.EXPLAIN)
        self.assertEqual(code, 0, text)
        root = self.xml()
        deleted = [t.text for t in root.iter(f"{dr.W}delText")]
        inserted = ["".join(t.text for t in i.iter(f"{dr.W}t")) for i in root.iter(f"{dr.W}ins")]
        self.assertEqual((deleted, inserted), (["7"], ["14"]))  # tylko różnica, nie cały fragment
        added = next(root.iter(f"{dr.W}ins"))
        self.assertIsNotNone(added.find(f"{dr.W}r/{dr.W}rPr/{dr.W}b"))
        review = dr.Review(self.output)
        self.assertEqual([[r["text"] for r in t["replies"]] for t in review.threads],
                         [["Poprawiono na 14 dni."], ["Zakres obejmuje tylko CSV."]])
        self.assertEqual(review.threads[0]["replies"][0]["author"], "Anna Nowak")
        self.assertIn("Klient zwraca towar w ciągu 14 dni od zakupu.", [dr.text_of(p) for p in review.paragraphs])
        docx.Document(str(self.output))  # plik otwiera się w python-docx
        self.assertIn("commentsExtended", (self.xml("[Content_Types].xml").xpath("string(//@PartName[contains(.,'Ext')])")))

    def test_second_round_keeps_previous_thread_and_edits_inserted_text(self):
        self.assertEqual(self.answer(self.FIX, self.EXPLAIN)[0], 0)
        again = self.dir / "runda2.docx"
        self.output.replace(again)
        fix = {**self.FIX, "zmiany": [{"znajdz": "14 dni", "zamien": "14 pełnych dni"},
                                      {"znajdz": "ciągu 14 pełnych", "zamien": "ciągu 30 pełnych"}]}
        code, text = self.answer(fix, self.EXPLAIN, source=again)
        self.assertEqual(code, 0, text)
        review = dr.Review(self.output)
        self.assertEqual([len(t["replies"]) for t in review.threads], [2, 2])
        self.assertIn("Klient zwraca towar w ciągu 30 pełnych dni od zakupu.", [dr.text_of(p) for p in review.paragraphs])
        for element in review.document.iter(f"{dr.W}ins"):
            self.assertFalse(list(element.iterancestors(f"{dr.W}ins")), "w:ins w w:ins")

    def test_new_paragraphs_keep_order_and_style(self):
        changes = [{"znajdz": "System zapisuje plik CSV.", "dopisz_akapit": text} for text in ("Pierwszy.", "Drugi.")]
        code, text = self.answer(self.FIX, {**self.EXPLAIN, "decyzja": "poprawiono", "zmiany": changes})
        self.assertEqual(code, 0, text)
        texts = [dr.text_of(p) for p in dr.Review(self.output).paragraphs]
        index = texts.index("System zapisuje plik CSV.")
        self.assertEqual(texts[index + 1:index + 3], ["Pierwszy.", "Drugi."])

    def test_every_open_comment_needs_valid_answer(self):
        cases = [
            ((self.FIX,), "brak odpowiedzi na: KOM-02"),
            ((self.FIX, self.EXPLAIN, {**self.EXPLAIN, "id": "KOM-09"}), "KOM-09: nie ma takiego komentarza"),
            (({**self.FIX, "zmiany": []}, self.EXPLAIN), "wymaga listy 'zmiany'"),
            (({**self.FIX, "odpowiedz": " "}, self.EXPLAIN), "brak tekstu"),
            (({**self.FIX, "zmiany": [{"znajdz": "nie ma tego", "zamien": "x"}]}, self.EXPLAIN), "nie znaleziono"),
            (({**self.FIX, "zmiany": [{"znajdz": "Powtórzenie.", "zamien": "x"}]}, self.EXPLAIN), "2 razy"),
            (({**self.FIX, "zmiany": [{"znajdz": "7 dni"}]}, self.EXPLAIN), "'zamien' albo 'dopisz_akapit'"),
        ]
        for answers, expected in cases:
            with self.subTest(expected=expected):
                code, text = self.answer(*answers)
                self.assertEqual(code, 1)
                self.assertIn(expected, text)
                self.assertFalse(self.output.exists())

    def test_manual_correction_and_working_marker_are_reported(self):
        code, text = self.answer({"id": "KOM-01", "decyzja": "poprawiono-recznie", "odpowiedz": "Patrz SRC-001."}, self.EXPLAIN)
        self.assertEqual(code, 0)
        self.assertIn("DO ZROBIENIA: KOM-01", text)
        self.assertIn("oznaczenie robocze", text)

    def test_reviewer_changes_are_listed_and_survive(self):
        self.assertEqual(self.answer(self.FIX, self.EXPLAIN)[0], 0)
        _code, text = self.command("read-comments", self.output)
        self.assertIn("ZM-01 | Anna Nowak | usunięto: „7”", text)
        self.assertIn("ZM-02 | Anna Nowak | dopisano: „14”", text)
        _code, page = self.command("read-comments", self.output, "--from", "ZM-02")
        self.assertNotIn("ZM-01 |", page)

    def test_source_is_never_overwritten(self):
        path = self.dir / "o.json"
        path.write_text("{}", encoding="utf-8")
        code, text = self.command("answer-comments", self.source, path, self.source)
        self.assertEqual(code, 1)
        self.assertIn("nie może nadpisać", text)

    def test_read_document_mentions_review(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            fx.read_document([str(self.source)])
        self.assertIn("komentarzy: 2", output.getvalue())
        self.assertIn("read-comments", output.getvalue())


class TestReviewPolicy(unittest.TestCase):

    def test_roles(self):
        write = ["answer-comments", "a.docx", "b.json", "c.docx"]
        for role in ("orchestrator", "analyst", "implementer"):
            self.assertIsNone(fx.check(role, write), role)
        for role in ("verifier", "diagnostics"):
            self.assertIsNone(fx.check(role, ["read-comments", "a.docx"]), role)
            self.assertIsNotNone(fx.check(role, write), role)
        self.assertIsNotNone(fx.check("analyst", ["answer-comments", "a.docx", "b.json", "a.docx"]))
        self.assertIsNotNone(fx.check("analyst", ["answer-comments", "a.docx", "b.json", ".git/c.docx"]))


if __name__ == "__main__":
    unittest.main()
