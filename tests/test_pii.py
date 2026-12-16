"""Testy ochrony danych osobowych FlowKit (runtime/pii_guard.py, executor i hook).
Uruchom: python -m unittest tests/test_pii.py

Wszystkie dane w testach są fikcyjne: numery mają poprawne sumy kontrolne, ale nie należą do nikogo.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))

import flowkit_exec as fx  # noqa: E402
import guard_bash as guard  # noqa: E402
import pii_guard as pii  # noqa: E402

_AUDIT_DIR = tempfile.TemporaryDirectory()
os.environ[fx.AUDIT_FILE_ENV] = str(Path(_AUDIT_DIR.name) / "audit.log")
for _name in (fx.READONLY_ENV, pii.MODE_ENV, pii.ZONE_ENV):
    os.environ.pop(_name, None)

TEXT = ("Klient Pan Jan Kowalski (PESEL 44051401359, dowód ABA300000) zgłosił reklamację.\n"
        "Kontakt: jan.kowalski@example.com, tel. +48 601 234 567, adres ul. Długa 5/3, 00-950 Warszawa.\n"
        "Konto: PL61 1090 1014 0000 0712 1981 2874, NIP 526-104-08-28, REGON 012100784.\n"
        "Data 2024-01-15, kwota 123456789 zł, zamówienie 12345678901.\n")


class Workspace(unittest.TestCase):
    """Każdy test pracuje w pustym katalogu projektu z własnym sejfem."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "project" / ".git" / "info").mkdir(parents=True)
        self.project = self.root / "project"
        self.zone = self.project / pii.DEFAULT_ZONE
        self.zone.mkdir()
        self.cwd = os.getcwd()
        os.chdir(self.project)
        self.allow = self.root / "allow.json"
        self.env = {pii.VAULT_ENV: str(self.root / "vault"), pii.ALLOW_FILE_ENV: str(self.allow)}
        self.old_env = {key: os.environ.get(key) for key in (*self.env, pii.MODE_ENV, fx.READONLY_ENV)}
        os.environ.update(self.env)

    def tearDown(self):
        os.chdir(self.cwd)
        for key, value in self.old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def pii(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = pii.main(list(args))
        return code, out.getvalue()


class TestValidators(unittest.TestCase):

    def test_checksums(self):
        self.assertTrue(pii.valid_pesel("44051401359"))
        self.assertFalse(pii.valid_pesel("44051401358"))
        self.assertTrue(pii.valid_nip("526-104-08-28"))
        self.assertFalse(pii.valid_nip("526-104-08-29"))
        self.assertTrue(pii.valid_regon("012100784"))
        self.assertFalse(pii.valid_regon("123456789"))
        self.assertTrue(pii.valid_id_card("ABA300000"))
        self.assertFalse(pii.valid_id_card("ABA300001"))
        self.assertTrue(pii.valid_iban("PL61 1090 1014 0000 0712 1981 2874"))
        self.assertTrue(pii.valid_iban("61109010140000071219812874"))
        self.assertFalse(pii.valid_iban("PL62 1090 1014 0000 0712 1981 2874"))
        self.assertTrue(pii.valid_card("4111 1111 1111 1111"))
        self.assertFalse(pii.valid_card("4111 1111 1111 1112"))


class TestAnonymize(Workspace):

    def anonymizer(self):
        return pii.Anonymizer(pii.Vault(pii.vault_file()), set(pii.DEFAULT_ENTITIES), None, 0.5, [])

    def test_text_replaces_identifiers_and_keeps_business_data(self):
        result = self.anonymizer().text(TEXT)
        for secret in ("44051401359", "ABA300000", "jan.kowalski@example.com", "601 234 567", "Długa 5/3", "00-950",
                       "1090 1014", "526-104-08-28", "012100784", "Jan Kowalski"):
            self.assertNotIn(secret, result)
        for kept in ("2024-01-15", "123456789 zł", "12345678901", "reklamację"):
            self.assertIn(kept, result)
        self.assertIn("PII_PESEL_001", result)

    def test_same_value_gets_same_pseudonym_across_runs(self):
        anonymizer = self.anonymizer()
        first = anonymizer.text("PESEL 44051401359, e-mail Anna@Example.com")
        anonymizer.vault.save()
        second = self.anonymizer().text("44051401359 i anna@example.com")
        self.assertEqual(first, "PESEL PII_PESEL_001, e-mail PII_EMAIL_001")
        self.assertEqual(second, "PII_PESEL_001 i PII_EMAIL_001")

    def test_existing_pseudonyms_are_left_alone(self):
        self.assertEqual(self.anonymizer().text("PII_OSOBA_001 i PII_PESEL_002"), "PII_OSOBA_001 i PII_PESEL_002")

    def test_csv_columns_and_terms(self):
        (self.zone / "klienci.csv").write_text("id;imie;nazwisko;email;firma\n1;Anna;Nowak;anna@example.com;ACME\n",
                                               encoding="utf-8")
        (self.zone / pii.TERMS_FILE).write_text("# słownik\nORGANIZACJA: ACME\n", encoding="utf-8")
        code, out = self.pii("anonymize", pii.DEFAULT_ZONE)
        self.assertEqual(code, 0, out)
        result = (self.project / pii.DEFAULT_OUT / "klienci.csv").read_text(encoding="utf-8")
        self.assertEqual(result.splitlines()[0], "id;imie;nazwisko;email;firma")
        self.assertNotIn("Anna", result)
        self.assertNotIn("ACME", result)
        self.assertNotIn("Nowak", out + result)
        self.assertFalse((self.project / pii.DEFAULT_OUT / pii.TERMS_FILE).exists())

    def test_output_hides_values_and_zone_is_ignored(self):
        (self.zone / "zgloszenie.txt").write_text(TEXT, encoding="utf-8")
        code, out = self.pii("anonymize", "dane-wrazliwe/zgloszenie.txt", "--engine", "regex")
        self.assertEqual(code, 0, out)
        for secret in ("44051401359", "Kowalski", "example.com"):
            self.assertNotIn(secret, out)
        self.assertIn("PESEL 1", out)
        self.assertTrue((self.zone / ".ignore").exists())
        self.assertIn("/dane-wrazliwe/", (self.project / ".git" / "info" / "exclude").read_text(encoding="utf-8"))
        vault = pii.vault_file()
        self.assertTrue(vault.exists())
        self.assertFalse(pii._inside(vault, self.project))

    def test_out_dir_in_zone_is_rejected(self):
        (self.zone / "a.txt").write_text("PESEL 44051401359", encoding="utf-8")
        code, _ = self.pii("anonymize", "dane-wrazliwe/a.txt", "--out", "dane-wrazliwe/x")
        self.assertEqual(code, 2)

    def test_docx_becomes_markdown(self):
        import docx

        document = docx.Document()
        document.add_heading("Reklamacja", 1)
        document.add_paragraph("Pani Anna Nowak, e-mail anna@example.com")
        document.save(self.zone / "pismo.docx")
        code, out = self.pii("anonymize", "dane-wrazliwe/pismo.docx")
        self.assertEqual(code, 0, out)
        result = (self.project / pii.DEFAULT_OUT / "pismo.md").read_text(encoding="utf-8")
        self.assertIn("# Reklamacja", result)
        self.assertNotIn("Nowak", result)
        self.assertNotIn("anna@example.com", result)


class TestRestore(Workspace):

    def prepare(self):
        anonymizer = pii.Anonymizer(pii.Vault(pii.vault_file()), set(pii.DEFAULT_ENTITIES), None, 0.5, [])
        tokens = anonymizer.cell("OSOBA", "O'Brien"), anonymizer.text("PESEL 44051401359")
        anonymizer.vault.save()
        return tokens

    def test_sql_values_are_escaped(self):
        self.prepare()
        Path("fix.sql").write_text("UPDATE k SET n = 'PII_OSOBA_001' WHERE pesel = 'PII_PESEL_001'; -- PII_OSOBA_999\n",
                                   encoding="utf-8")
        code, out = self.pii("restore", "fix.sql")
        self.assertEqual(code, 1, out)  # nieznany pseudonim
        self.assertIn("PII_OSOBA_999", out)
        self.assertNotIn("44051401359", out)
        restored = (self.zone / pii.RESTORED_DIR / "fix.sql").read_text(encoding="utf-8")
        self.assertIn("n = 'O''Brien'", restored)
        self.assertIn("pesel = '44051401359'", restored)

    def test_docx_restore(self):
        import docx

        self.prepare()
        document = docx.Document()
        document.add_paragraph("Szanowny Panie PII_OSOBA_001 & co")
        document.save("mail.docx")
        code, out = self.pii("restore", "mail.docx")
        self.assertEqual(code, 0, out)
        text = "\n".join(p.text for p in docx.Document(self.zone / pii.RESTORED_DIR / "mail.docx").paragraphs)
        self.assertIn("Szanowny Panie O'Brien & co", text)

    def test_restore_without_vault_fails(self):
        Path("a.md").write_text("PII_OSOBA_001", encoding="utf-8")
        self.assertEqual(self.pii("restore", "a.md")[0], 2)


class TestScan(Workspace):

    def test_scan_reports_lines_without_values(self):
        Path("mail.md").write_text("Dzień dobry PII_OSOBA_001,\nPESEL 44051401359\n", encoding="utf-8")
        code, out = self.pii("scan", "mail.md")
        self.assertEqual(code, 1)
        self.assertIn("wiersz 2: PESEL", out)
        self.assertNotIn("44051401359", out)
        Path("ok.md").write_text("Dzień dobry PII_OSOBA_001\n", encoding="utf-8")
        self.assertEqual(self.pii("scan", "ok.md")[0], 0)


class TestExecutorPolicy(Workspace):

    def test_zone_is_blocked_for_reading_commands_in_strict_mode(self):
        for command in (["read-document", "dane-wrazliwe/a.docx"], ["git", "add", "dane-wrazliwe/a.csv"],
                        ["git", "show", "HEAD:dane-wrazliwe/a.csv"], ["rg", "PESEL", "dane-wrazliwe"],
                        ["md-to-docx", "dane-wrazliwe/_przywrocone/a.md", "a.docx"],
                        ["pii-scan", "dane-wrazliwe/a.csv"], ["pii-restore", "dane-wrazliwe/a.sql"]):
            self.assertIn("strefa danych wrażliwych", fx.check("orchestrator", command) or "", command)

    def test_anonymize_may_read_zone(self):
        self.assertIsNone(fx.check("analyst", ["pii-anonymize", "dane-wrazliwe", "--add", "LOKALIZACJA"]))
        self.assertIsNotNone(fx.check("analyst", ["pii-anonymize", "dane-wrazliwe", "--out", "dane-wrazliwe/x"]))

    def test_vault_is_always_blocked(self):
        os.environ[pii.MODE_ENV] = "off"
        vault = str(pii.vault_file())
        self.assertIn("sejf", fx.check("orchestrator", ["pii-scan", vault]) or "")
        self.assertIsNone(fx.check("orchestrator", ["read-document", "dane-wrazliwe/a.docx"]))

    def test_role_permissions(self):
        for role in ("orchestrator", "analyst", "implementer"):
            self.assertIsNone(fx.check(role, ["pii-restore", "fix.sql"]), role)
        for role in ("analyzer", "verifier", "diagnostics", "validator"):
            self.assertIsNotNone(fx.check(role, ["pii-anonymize", "a.txt"]), role)
            self.assertIsNotNone(fx.check(role, ["pii-restore", "a.sql"]), role)
            self.assertIsNone(fx.check(role, ["pii-status"]), role)

    def test_readonly_blocks_pii_writes(self):
        os.environ[fx.READONLY_ENV] = "1"
        self.assertIn(fx.READONLY_ENV, fx.check("orchestrator", ["pii-restore", "fix.sql"]) or "")
        self.assertIsNone(fx.check("orchestrator", ["pii-status"]))

    def test_search_excludes_zone(self):
        self.assertEqual(fx.with_limits(["rg", "PESEL"]), ["rg", "--glob=!dane-wrazliwe/**", "PESEL"])
        self.assertEqual(fx.with_limits(["grep", "-r", "x", "."]), ["grep", "--exclude-dir=dane-wrazliwe", "-r", "x", "."])
        os.environ[pii.MODE_ENV] = "off"
        self.assertEqual(fx.with_limits(["rg", "PESEL"]), ["rg", "PESEL"])

    def test_audit_marks_off_mode(self):
        os.environ[pii.MODE_ENV] = "off"
        log = Path(os.environ[fx.AUDIT_FILE_ENV])
        fx.audit("analyst", ["pii-status"], "allowed", exit_code=0)
        self.assertEqual(json.loads(log.read_text(encoding="utf-8").splitlines()[-1])["pii_mode"], "off")

    def test_disabled_mode_turns_protection_off(self):
        os.environ[pii.MODE_ENV] = "disabled"
        self.assertTrue(pii.disabled())
        self.assertIsNone(fx.check("orchestrator", ["read-document", "dane-wrazliwe/a.docx"]))
        self.assertEqual(fx.with_limits(["rg", "PESEL"]), ["rg", "PESEL"])
        for command in (["pii-anonymize", "a.txt"], ["pii-restore", "a.sql"], ["pii-scan", "a.txt"]):
            self.assertIn("wyłączona", fx.check("orchestrator", command) or "", command)
        self.assertIsNone(fx.check("orchestrator", ["pii-status"]))
        self.assertIn("sejf", fx.check("orchestrator", ["read-document", str(pii.vault_file())]) or "")
        self.assertIsNone(guard.pii_read_problem("Read", {"file_path": "dane-wrazliwe/a.csv"}))
        code, out = self.pii("anonymize", "a.txt")
        self.assertEqual(code, 2)
        self.assertIn("WYŁĄCZONE", out)
        code, out = self.pii("status")
        self.assertEqual(code, 0)
        self.assertIn("disabled", out)
        help_out = io.StringIO()
        with contextlib.redirect_stdout(help_out):
            fx.show_help("analyst")
        self.assertNotIn("pii-anonymize <", help_out.getvalue())
        self.assertIn("disabled", help_out.getvalue())
        log = Path(os.environ[fx.AUDIT_FILE_ENV])
        fx.audit("analyst", ["pii-status"], "allowed", exit_code=0)
        self.assertEqual(json.loads(log.read_text(encoding="utf-8").splitlines()[-1])["pii_mode"], "disabled")

    def test_allow_file_sets_mode_and_variable_wins(self):
        self.allow.write_text('{"pii": "disabled"}', encoding="utf-8")
        self.assertEqual(pii.mode(), "disabled")
        self.assertIn("allow.json", pii.mode_source())
        self.assertIn("wyłączona", fx.check("orchestrator", ["pii-scan", "a.txt"]) or "")
        code, out = self.pii("scan", "a.txt")
        self.assertEqual(code, 2)
        self.assertIn('"pii": "strict"', out)
        os.environ[pii.MODE_ENV] = "strict"
        self.assertEqual((pii.mode(), pii.mode_source()), ("strict", pii.MODE_ENV))
        self.assertIn("strefa", fx.check("orchestrator", ["read-document", "dane-wrazliwe/a.docx"]) or "")

    def test_allow_file_unknown_or_broken_means_strict(self):
        for text in ('{"pii": "maybe"}', '{"pii": ', '["disabled"]'):
            self.allow.write_text(text, encoding="utf-8")
            self.assertEqual(pii.mode(), "strict", text)
        self.allow.write_text('{"pii": "off"}', encoding="utf-8")
        self.assertEqual(pii.mode(), "off")

    def test_executor_runs_pii_commands(self):
        (self.zone / "a.txt").write_text("PESEL 44051401359\n", encoding="utf-8")
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        result = subprocess.run([sys.executable, fx.__file__, "--role", "analyst", "--", "pii-anonymize",
                                 "dane-wrazliwe/a.txt"], capture_output=True, text=True, encoding="utf-8", env=env,
                                cwd=self.project, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("44051401359", result.stdout)
        self.assertEqual((self.project / "dane-anon" / "a.txt").read_text(encoding="utf-8"), "PESEL PII_PESEL_001\n")


class TestHook(Workspace):

    def hook(self, tool, tool_input):
        return guard.pii_read_problem(tool, tool_input) if tool in guard.READ_TOOLS else guard.protected_edit(tool_input)

    def run_hook(self, payload):
        result = subprocess.run([sys.executable, guard.__file__], input=json.dumps(payload), capture_output=True,
                                text=True, encoding="utf-8", cwd=self.project, check=False,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return result.returncode, result.stderr

    def test_read_tools_blocked_in_zone(self):
        self.assertIsNotNone(self.hook("Read", {"file_path": str(self.zone / "a.csv")}))
        self.assertIsNotNone(self.hook("Grep", {"pattern": "x", "path": "dane-wrazliwe"}))
        self.assertIsNotNone(self.hook("Glob", {"pattern": "dane-wrazliwe/**/*.csv"}))
        self.assertIsNone(self.hook("Read", {"file_path": str(self.project / "dane-anon" / "a.csv")}))
        self.assertIsNone(self.hook("Glob", {"pattern": "**/*.md"}))

    def test_edit_blocked_in_zone_and_vault(self):
        self.assertIsNotNone(self.hook("Write", {"file_path": str(self.zone / "a.md")}))
        os.environ[pii.MODE_ENV] = "off"
        self.assertIsNone(self.hook("Write", {"file_path": str(self.zone / "a.md")}))
        self.assertIsNotNone(self.hook("Read", {"file_path": str(pii.vault_file())}))

    def test_hook_process_blocks_every_flowkit_agent(self):
        payload = {"tool_name": "Read", "tool_input": {"file_path": str(self.zone / "a.csv")}}
        for agent in ("flowkit:flowkit-orchestrator", "flowkit-planner", "flowkit-devops"):
            code, stderr = self.run_hook({**payload, "agent_type": agent})
            self.assertEqual(code, 2, agent)
            self.assertIn("strefa danych wrażliwych", stderr)
        self.assertEqual(self.run_hook({**payload, "agent_type": "general-purpose"})[0], 0)


class TestDocs(unittest.TestCase):

    def test_hook_matchers_cover_read_tools(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        for tool in ("Read", "Grep", "Glob"):
            self.assertIn(tool, hooks["matcher"].split("|"))

    def test_every_claude_agent_has_guard_hook(self):
        import yaml

        for path in (ROOT / "agents" / "adapters" / "claude-code").glob("*.md"):
            data = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            self.assertIn("Read|Grep|Glob", json.dumps(data["hooks"]), path.name)


if __name__ == "__main__":
    unittest.main()
