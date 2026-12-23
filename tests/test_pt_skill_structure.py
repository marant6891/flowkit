"""Układ skilla PT/PRD: krótki SKILL.md z wyborem ścieżki, działające odsyłacze i szablon skrócony gotowy dla klienta."""
from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "flowkit-client-pt-prd-writer"
sys.path[:0] = [str(SKILL / "scripts"), str(ROOT / "runtime")]

import check_client_version as client  # noqa: E402
import check_pt_quality as quality  # noqa: E402
import md_to_docx  # noqa: E402

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
MAX_SKILL_BYTES = 20_000  # SKILL.md wczytuje się przy każdym uruchomieniu, także przy zmianie jednej etykiety


def read(name: str) -> str:
    return (SKILL / name).read_text(encoding="utf-8")


def anchors(path: Path) -> set[str]:
    """Kotwice nagłówków tak, jak tworzy je GitHub."""
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
            for h in re.findall(r"^#{1,6}\s+(.+?)\s*$", text, re.M)}


class TestStructure(unittest.TestCase):
    def test_skill_is_short_and_routes_to_one_path(self):
        text = read("SKILL.md")
        self.assertLess(len(text.encode("utf-8")), MAX_SKILL_BYTES)
        table = text.split("# Wybierz ścieżkę")[1].split("\n# ")[0]
        for path in ("Nowy dokument", "Aktualizacja (UPDATE)", "Odpowiedzi na komentarze",
                     "Poprawka makiety lub diagramu", "REVIEW CLIENT"):
            self.assertIn(f"**{path}**", table)

    def test_every_link_and_anchor_resolves(self):
        for source in sorted(SKILL.rglob("*.md")):
            if source.name == "CHANGELOG.md":
                continue
            text = re.sub(r"```.*?```", "", source.read_text(encoding="utf-8"), flags=re.S)
            for link in LINK.findall(text):
                if link.startswith(("http", "mailto:")) or "NNN" in link:
                    continue
                target, _, anchor = link.partition("#")
                path = (source.parent / target).resolve() if target else source
                with self.subTest(source=source.name, link=link):
                    self.assertTrue(path.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(path))

    def test_every_reference_is_reachable_from_skill(self):
        texts = {p: p.read_text(encoding="utf-8") for p in SKILL.rglob("*.md") if p.name != "CHANGELOG.md"}
        for path in [*(SKILL / "references").glob("*.md"), *(SKILL / "templates").glob("*.md"),
                     *(SKILL / "checklists").glob("*.md")]:
            self.assertTrue(any(path.name in text for p, text in texts.items() if p != path), path.name)

    def test_contradictions_do_not_return(self):
        self.assertNotIn("wypisz je w dokumencie", read("references/final-and-auto-modes.md"))
        self.assertIn("Zawsze tabelą, także przy 1-2 wierszach", read("references/writing-rules.md"))
        self.assertIn("Braki sprzed zmiany", read("SKILL.md"))
        self.assertIn("zdecyduje klient", read("references/acceptance-assumptions.md"))
        self.assertIn("zastrzega dla klienta", read("references/decision-policy.md"))


class TestCompactClientTemplate(unittest.TestCase):
    REGISTER = ("## Materiały źródłowe\n\n| ID | Źródło |\n|---|---|\n| SRC-001 | Zgłoszenie |\n\n## Pochodzenie treści\n\n"
                "| Element | Co opisuje | Źródło |\n|---|---|---|\n| FR-001 | Wymaganie | SRC-001 |\n"
                "| Z-01 | Założenie | ASSUMPTION-001 |\n")

    def filled(self) -> str:
        text = re.sub(r"<!--.*?-->\n*", "", read("templates/client-pt-prd-compact-template.md"), flags=re.S)
        return re.sub(r"\[([^\]\n]+)\]", r"\1", text)

    def test_filled_template_passes_client_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            document, register = Path(tmp) / "pt.md", Path(tmp) / "rejestr.md"
            document.write_text(self.filled(), encoding="utf-8")
            register.write_text(self.REGISTER, encoding="utf-8")
            self.assertEqual(client.find_issues(document, "client"), [])
            errors, warnings, _ = quality.check_document(document, "client", register)
            self.assertEqual(errors, [])
            self.assertFalse([w for w in warnings if "INCOMPLETE" in w or "tabela ma" in w], warnings)

    def test_metadata_table_becomes_title_page(self):
        title, rows, _ = md_to_docx.split_title_block(self.filled())
        self.assertEqual(title, "Nazwa zmiany")
        fields = {row[0] for row in rows}
        self.assertTrue(set(md_to_docx.TITLE_SUMMARY) <= fields, fields)
        self.assertTrue(set(md_to_docx.TITLE_FIELDS) & fields)


if __name__ == "__main__":
    unittest.main()
