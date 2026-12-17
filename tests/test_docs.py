"""Testy sprawdzenia aktualności dokumentacji (scripts/validate_docs.py)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate_docs as vd  # noqa: E402


class TestDocsUpToDate(unittest.TestCase):

    def test_repository_docs_are_current(self):
        self.assertEqual(vd.check(), [])

    def test_prefixes_come_from_orchestrator_table(self):
        prefixes = vd.orchestrator_prefixes()
        for prefix in ("TEST:", "UAT:", "GRILL:", "PRZEPYTAJ:", "SQL:", "AUTO:"):
            self.assertIn(prefix, prefixes)

    def broken(self, name: str, old: str, new: str) -> list[str]:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        copy = tmp / Path(name).name
        text = vd.DOCS[name].read_text(encoding="utf-8")
        self.assertIn(old, text)
        copy.write_text(text.replace(old, new), encoding="utf-8")
        with mock.patch.dict(vd.DOCS, {name: copy}):
            return vd.check()

    def test_missing_prefix_is_reported(self):
        errors = self.broken(".github/copilot-instructions.md", "`GRILL:`", "`X`")
        self.assertTrue(any("GRILL:" in e for e in errors), errors)

    def test_missing_subagent_is_reported(self):
        errors = self.broken("README.md", "**flowkit-validator**", "**validator**")
        self.assertTrue(any("flowkit-validator" in e for e in errors), errors)

    def test_wrong_version_is_reported(self):
        errors = self.broken("README.md", "Wersja: **", "Wersja: **0.0.")
        self.assertTrue(any("wersja" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()


class TestProceduresMatchOrchestrator(unittest.TestCase):
    """Każda reguła orkiestratora ma pełną procedurę, a każda procedura ma regułę, która ją wywołuje."""

    PROCEDURES = ROOT / "runtime" / "procedures"
    OWNERS = {"runbook-template.md": "flowkit-diagnostics_agent.md"}

    def referenced(self, path: Path) -> set[str]:
        import re
        return set(re.findall(r"`(?:[^`\s]*/)?([a-z-]+\.md)`", path.read_text(encoding="utf-8")))

    def test_every_procedure_is_used_and_every_reference_exists(self):
        procedures = {p.name for p in self.PROCEDURES.glob("*.md")}
        for agent in ("flowkit-orchestrator_agent.md", "core/orchestrator.md"):
            refs = self.referenced(ROOT / "agents" / agent)
            missing = sorted(procedures - set(self.OWNERS) - refs)
            self.assertEqual(missing, [], f"{agent}: procedury bez reguły")
        for name, owner in self.OWNERS.items():
            self.assertIn(name, self.referenced(ROOT / "agents" / owner))
        text = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        import re
        for ref in set(re.findall(r"procedures/([a-z-]+\.md)", text)):
            self.assertIn(ref, procedures, f"odwołanie do brakującej procedury {ref}")
        for path in self.PROCEDURES.glob("*.md"):
            self.assertGreater(len(path.read_text(encoding="utf-8").strip().splitlines()), 5, path.name)
