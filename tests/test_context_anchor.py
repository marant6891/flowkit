"""Testy kotwicy kontekstu po kompaktacji rozmowy (runtime/context_anchor.py)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))

import context_anchor as ca  # noqa: E402

SCRIPT = ROOT / "runtime" / "context_anchor.py"
CONTEXT = """---
title: "Walidacja NIP w formularzu"
date: 2026-12-17
tags: [agent-context, flowkit-orchestrator]
task: "Walidacja NIP"
ticket: "ZW-201"
mode: DEV
status: in-progress
related: []
---

```
CHANGE: ZW-201
Open: OPEN-1 czy NIP z prefiksem PL → OPEN · OPEN-2 test w przeglądarce → OPEN
Status: phase P5 · round 1/3
```

## Verifier — 10:15
Key facts: OPEN-2 CLOSED: test ręczny zaliczony
Memory: PDEC-003, PAT-002
"""


class TestContextAnchor(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        (self.root / "agent-context").mkdir()
        self.context = self.root / "agent-context" / "AGENT_CONTEXT_20261217_101500_a93f.md"
        self.context.write_text(CONTEXT, encoding="utf-8")

    def tearDown(self):
        self._dir.cleanup()

    def event(self, path: str, session: str = "sess-1", tool: str = "Write") -> dict:
        return {"session_id": session, "tool_name": tool, "cwd": str(self.root), "tool_input": {"file_path": path}}

    def test_record_and_anchor(self):
        self.assertIsNotNone(ca.record(self.event(str(self.context))))
        text = ca.anchor({"session_id": "sess-1", "cwd": str(self.root)})
        self.assertIn("agent-context/AGENT_CONTEXT_20261217_101500_a93f.md", text)
        self.assertIn("tryb: DEV", text)
        self.assertIn("Status: phase P5 · round 1/3", text)
        self.assertIn("OPEN-1", text)
        self.assertNotIn("OPEN-2", text)  # późniejszy wpis zamknął OPEN-2
        self.assertIn("Memory: PDEC-003, PAT-002", text)

    def test_relative_path_and_subdirectory_cwd(self):
        ca.record(self.event("agent-context/AGENT_CONTEXT_20261217_101500_a93f.md", tool="Edit"))
        sub = self.root / "src" / "app"
        sub.mkdir(parents=True)
        self.assertIsNotNone(ca.anchor({"session_id": "sess-1", "cwd": str(sub)}))

    def test_two_sessions_get_their_own_files(self):
        other = self.root / "agent-context" / "AGENT_CONTEXT_20261217_111500_b7c1.md"
        other.write_text(CONTEXT.replace("Walidacja NIP w formularzu", "Raport sprzedaży"), encoding="utf-8")
        ca.record(self.event(str(self.context), session="sess-1"))
        ca.record(self.event(str(other), session="sess-2"))
        self.assertIn("a93f", ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))
        self.assertIn("Raport sprzedaży", ca.anchor({"session_id": "sess-2", "cwd": str(self.root)}))

    def test_session_without_flowkit_gets_nothing(self):
        self.assertIsNone(ca.record(self.event(str(self.root / "src" / "main.py"))))
        self.assertIsNone(ca.record(self.event(str(self.root / "agent-context" / "PROJECT_MEMORY.md"))))
        self.assertIsNone(ca.record(self.event(str(self.context), tool="Read")))
        self.assertIsNone(ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))
        self.assertFalse((self.root / "agent-context" / ".sessions").exists())

    def test_done_task_and_missing_file_give_nothing(self):
        ca.record(self.event(str(self.context)))
        self.context.write_text(CONTEXT.replace("status: in-progress", "status: done"), encoding="utf-8")
        self.assertIsNone(ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))
        self.context.unlink()
        self.assertIsNone(ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))

    def test_unsafe_session_id_and_broken_entry(self):
        self.assertIsNone(ca.record(self.event(str(self.context), session="../x")))
        entry = ca.record(self.event(str(self.context)))
        entry.write_text("{nie json", encoding="utf-8")
        self.assertIsNone(ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))
        entry.write_text(json.dumps({"context": "../../etc/passwd"}), encoding="utf-8")
        self.assertIsNone(ca.anchor({"session_id": "sess-1", "cwd": str(self.root)}))

    def test_old_entries_are_pruned(self):
        directory = self.root / "agent-context" / ".sessions"
        directory.mkdir()
        old = directory / "old.json"
        old.write_text("{}", encoding="utf-8")
        stamp = time.time() - (ca.MAX_AGE_DAYS + 1) * 86400
        os.utime(old, (stamp, stamp))
        ca.record(self.event(str(self.context)))
        self.assertFalse(old.exists())
        self.assertTrue((directory / "sess-1.json").exists())

    def test_hook_process_outputs_context_and_never_fails(self):
        ca.record(self.event(str(self.context)))
        payload = json.dumps({"session_id": "sess-1", "cwd": str(self.root), "source": "compact"})
        res = subprocess.run([sys.executable, str(SCRIPT), "anchor"], input=payload.encode("utf-8"),
                             capture_output=True, check=False)
        self.assertEqual(res.returncode, 0)
        output = json.loads(res.stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertIn("AGENT_CONTEXT_20261217_101500_a93f.md", output["additionalContext"])
        for mode, data in (("anchor", b"nie json"), ("record", b"[]"), ("other", b"{}")):
            res = subprocess.run([sys.executable, str(SCRIPT), mode], input=data, capture_output=True, check=False)
            self.assertEqual((res.returncode, res.stdout), (0, b""), mode)

    def test_hook_is_silent_without_flowkit_and_for_finished_task(self):
        """Sesja bez agent-context/ i zadanie zakończone (status: done): kod 0, puste stdout i stderr."""
        def run(mode: str, payload: dict) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, str(SCRIPT), mode], input=json.dumps(payload).encode("utf-8"),
                                  capture_output=True, check=False)

        with tempfile.TemporaryDirectory() as plain:
            for mode, payload in (("anchor", {"session_id": "s", "cwd": plain, "source": "compact"}),
                                  ("record", {"session_id": "s", "cwd": plain, "tool_name": "Write",
                                              "tool_input": {"file_path": str(Path(plain) / "a.md")}})):
                res = run(mode, payload)
                self.assertEqual((res.returncode, res.stdout, res.stderr), (0, b"", b""), mode)
            self.assertFalse((Path(plain) / "agent-context").exists())
        ca.record(self.event(str(self.context)))
        self.context.write_text(CONTEXT.replace("status: in-progress", "status: done"), encoding="utf-8")
        res = run("anchor", {"session_id": "sess-1", "cwd": str(self.root), "source": "compact"})
        self.assertEqual((res.returncode, res.stdout, res.stderr), (0, b"", b""))

    def test_plugin_registers_both_hooks(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        record = [h for h in hooks["PostToolUse"] if "context_anchor.py\" record" in h["hooks"][0]["command"]]
        self.assertEqual(record[0]["matcher"], "Write|Edit|MultiEdit")
        self.assertEqual(hooks["SessionStart"][0]["matcher"], "compact")
        self.assertIn("context_anchor.py\" anchor", hooks["SessionStart"][0]["hooks"][0]["command"])


if __name__ == "__main__":
    unittest.main()
