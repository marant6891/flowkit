"""Kontrakt: przegląd PT/PRD ma warunek zatrzymania, a diagram procesu jeden stan."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "flowkit-client-pt-prd-writer"


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class TestReviewLoopRules(unittest.TestCase):
    def test_skill_requires_model_first_and_stops_after_two_rounds(self):
        text = flat(SKILL / "SKILL.md")
        self.assertIn("# Przegląd dokumentu bez pętli poprawek", text)
        self.assertIn("Najpierw model, potem poprawki", text)
        self.assertIn("Najwyżej 2 rundy", text)
        self.assertIn("także w trybach `AUTO` i `FAST`", text)

    def test_diagram_rules_separate_current_and_target_state(self):
        text = flat(SKILL / "references" / "diagram-selection.md")
        for phrase in ("„Stan obecny:”", "„Stan docelowy:”", "Tabela ścieżek przed rysowaniem",
                       "Nigdy nie trafia do stanu obecnego"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertIn("Stan obecny:", flat(SKILL / "checklists" / "diagram-quality-checklist.md"))

    def test_skill_link_to_diagram_rules_resolves(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("diagram-selection.md#proces-stan-obecny-i-docelowy-wszystkie-ścieżki", text)
        self.assertIn("## Proces: stan obecny i docelowy, wszystkie ścieżki",
                      (SKILL / "references" / "diagram-selection.md").read_text(encoding="utf-8"))

    def test_orchestrator_doc_audit_has_narrow_recheck_and_stop(self):
        for path in (ROOT / "agents" / "flowkit-orchestrator_agent.md",
                     ROOT / "agents" / "adapters" / "claude-code" / "flowkit-orchestrator.md"):
            with self.subTest(path=path.name):
                text = flat(path)
                self.assertIn("Each re-audit is a `RE-CHECK:`", text)
                self.assertIn("do not start a third round, in any mode including `AUTO` and `FAST`", text)


if __name__ == "__main__":
    unittest.main()
