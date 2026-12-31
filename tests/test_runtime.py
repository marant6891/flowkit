"""Testy lokalnej warstwy bezpieczeństwa FlowKit.
Uruchom: python -m unittest tests/test_runtime.py
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "scripts"))

import flowkit_exec as fx  # noqa: E402
import guard_bash as guard  # noqa: E402
import run_evals  # noqa: E402

EXEC = fx.__file__.replace("\\", "/")

# Testy nie piszą do dziennika audytu użytkownika (~/.flowkit/audit.log); podprocesy dziedziczą zmienną.
_AUDIT_DIR = tempfile.TemporaryDirectory()
os.environ[fx.AUDIT_FILE_ENV] = str(Path(_AUDIT_DIR.name) / "audit.log")
os.environ.pop(fx.READONLY_ENV, None)  # tryb ustawiony u użytkownika nie zmienia wyników testów


class TestCommandPolicy(unittest.TestCase):

    def test_allowed_commands(self):
        allowed = {
            "diagnostics": ["kubectl get pods -n app", "kubectl logs pod-1", "docker ps", "terraform validate",
                            "kubectl apply --dry-run=client -f app.yaml", "helm status api"],
            "verifier": ["pytest -q", "python -m unittest tests/test_a.py", "dotnet test", "go test ./...", "git diff"],
            "analyzer": ["rg TODO src", "tsc --noEmit", "git log -5"],
            "implementer": ["pytest -x tests/test_a.py", "eslint src/a.js"],
            "orchestrator": ["python -m unittest tests/test_a.py", "pytest -q", "dotnet test", "tsc --noEmit", "git status", "git add src/a.py", "git commit -m opis", "git push -u origin feat/a",
                             "gh pr create --fill", "python C:/x/flowkit-client-pt-prd-writer/scripts/generate_diagram.py m.yaml"],
            "analyst": ["read-document brief.docx --outline", "python /x/flowkit-client-pt-prd-writer/scripts/check_status_labels.py d.md",
                        "python /x/flowkit-client-pt-prd-writer/scripts/check_client_version.py d.docx --mode client"],
        }
        for role, commands in allowed.items():
            for command in commands:
                self.assertIsNone(fx.check(role, command.split()), f"{role}: {command}")

    def test_denied_commands(self):
        denied = {
            "diagnostics": ["kubectl delete pod a", "kubectl apply -f a.yaml", "kubectl exec -it a sh", "kubectl get secrets",
                            "kubectl get secret/db -o yaml", "terraform apply", "terraform destroy", "helm upgrade a b",
                            "docker push a", "docker exec a sh", "aws s3 ls", "curl https://example.com",
                            "kubectl apply --dry-run=client --dry-run=none -f a.yaml", "pytest -q"],
            "verifier": ["npm install", "pip install x", "git commit -m x", "rm -rf build", "eslint --fix src",
                         "find . -delete", "find . -exec rm {} ;", "bash -c ls", "git diff --output=x.patch"],
            "analyzer": ["pytest -q", "npm test"],
            "implementer": ["git commit -m x", "npm install", "docker build ."],
            "orchestrator": ["git add -A", "git add .", "git commit --amend -m x", "git commit --no-verify -m x",
                             "git push -u origin main", "git push -u origin master", "git push --force origin a",
                             "git push -u origin +a", "git reset --hard", "git clean -fd", "gh pr merge 1",
                             "python evil.py", "python -c print(1)"],
            "analyst": ["python /tmp/generate_diagram.py", "git push -u origin a"],
        }
        for role, commands in denied.items():
            for command in commands:
                self.assertIsNotNone(fx.check(role, command.split()), f"{role}: {command}")

    # Polityka ról: grupa poleceń → role, które ją mają. Nowa grupa albo rola wymaga świadomego wpisu tutaj,
    # a każde polecenie spoza ról jest sprawdzane jako odrzucone (test odmowy dla każdej roli).
    ALL_ROLES = frozenset(fx.ROLE_COMMANDS)
    POLICY = {
        "HELP": ALL_ROLES,
        "GIT_READ": ALL_ROLES - {"implementer"},
        "SEARCH": ALL_ROLES - {"implementer"},
        "STATIC": {"orchestrator", "analyzer", "verifier", "implementer"},
        "SECURITY_STATIC": {"analyzer", "verifier"},
        "TESTS": {"orchestrator", "verifier", "implementer"},
        "DIAGNOSTICS": {"diagnostics"},
        "VALIDATION": {"validator"},
        "TOOL_VERSIONS": {"orchestrator", "analyzer", "verifier", "diagnostics"},
        "DEPENDENCY_AUDIT": {"orchestrator", "analyzer", "verifier"},
        "DELIVERY": {"orchestrator"},
        "DOCUMENTS": {"orchestrator", "verifier", "implementer", "diagnostics", "analyst"},
        "DOCUMENT_WRITE": {"orchestrator", "implementer", "analyst"},
        "PII_READ": ALL_ROLES,
        "PII_WRITE": {"orchestrator", "implementer", "analyst"},
        "ENV_SETUP": {"orchestrator"},
    }

    def test_role_policy_matches_command_table(self):
        for role, commands in fx.ROLE_COMMANDS.items():
            expected = {c for group, roles in self.POLICY.items() if role in roles for c in getattr(fx, group)}
            self.assertEqual(set(commands), expected, f"{role}: zmiana uprawnień wymaga wpisu w POLICY")

    def test_every_command_is_denied_for_roles_outside_policy(self):
        for group, roles in self.POLICY.items():
            for prefix in getattr(fx, group):
                argv = prefix.split() + ([] if prefix in fx.EXACT_VERSIONS or prefix in fx.HELP else ["x"])
                for role in self.ALL_ROLES - roles:
                    if any(fx.matches(argv, p) for p in fx.ROLE_COMMANDS[role]):
                        continue  # to samo polecenie rola ma z innej grupy (np. osv-scanner, terraform validate)
                    self.assertIsNotNone(fx.check(role, argv), f"{group}: {role} nie powinien móc: {prefix}")

    def test_skill_scripts_are_denied_for_roles_without_them(self):
        script = ["python", "/x/flowkit-client-pt-prd-writer/scripts/check_pt_quality.py", "d.md"]
        for role in self.ALL_ROLES - fx.SKILL_SCRIPT_ROLES:
            self.assertIsNotNone(fx.check(role, script), role)

    def test_sensitive_files_are_protected(self):
        for path in (".env", "config/.env.production", "id_rsa", "server.pem", "credentials.json", "secrets.yaml"):
            self.assertIsNotNone(fx.check("analyzer", ["rg", "x", path]), path)
        self.assertIsNone(fx.check("analyzer", ["rg", "x", ".env.example"]))

    def test_log_commands_are_limited(self):
        self.assertIn("--tail=200", fx.with_limits(["kubectl", "logs", "a"]))
        self.assertEqual(fx.with_limits(["kubectl", "logs", "a", "--tail=5"]), ["kubectl", "logs", "a", "--tail=5"])

    def test_output_is_redacted_and_shortened(self):
        text = fx.redact('password=abc123 token: "xyz987" Authorization: Bearer abcdefghijklmnop postgres://u:tajne@db/x AKIAABCDEFGHIJKLMNOP')
        for secret in ("abc123", "xyz987", "abcdefghijklmnop", "tajne", "AKIAABCDEFGHIJKLMNOP"):
            self.assertNotIn(secret, text)
        lines = fx.limit_output("\n".join(str(i) for i in range(1000))).splitlines()
        self.assertEqual(len(lines), fx.MAX_LINES + 1)
        self.assertEqual(lines[-1], "999")


class TestGuardHook(unittest.TestCase):

    def run_guard(self, agent, command):
        payload = {"tool_name": "Bash", "tool_input": {"command": command}}
        if agent:
            payload["agent_type"] = agent
        return subprocess.run([sys.executable, str(ROOT / "runtime" / "guard_bash.py")], input=json.dumps(payload),
                              capture_output=True, text=True, encoding="utf-8", check=False)

    def test_normal_sessions_are_not_affected(self):
        self.assertEqual(self.run_guard(None, "rm -rf build").returncode, 0)
        self.assertEqual(self.run_guard("Explore", "rm -rf build").returncode, 0)

    def test_direct_commands_are_blocked_with_guidance(self):
        result = self.run_guard("flowkit-diagnostics", "kubectl get pods")
        self.assertEqual(result.returncode, 2)
        self.assertIn("flowkit_exec.py", result.stderr)

    def test_plugin_scoped_agent_name_is_recognised(self):
        self.assertEqual(self.run_guard("flowkit:flowkit-verifier", "rm -rf build").returncode, 2)

    def test_executor_with_allowed_command_passes(self):
        command = f'python "{EXEC}" --role diagnostics -- kubectl get pods'
        self.assertEqual(self.run_guard("flowkit:flowkit-diagnostics", command).returncode, 0)

    def test_bypass_attempts_are_blocked(self):
        attempts = [
            f'python "{EXEC}" --role diagnostics -- kubectl get pods; rm -rf build',
            f'python "{EXEC}" --role diagnostics -- kubectl get pods && rm -rf build',
            f'python "{EXEC}" --role diagnostics -- kubectl get pods | sh',
            f'python "{EXEC}" --role diagnostics -- kubectl get pods > out.txt',
            f'python "{EXEC}" --role diagnostics -- kubectl get $(rm -rf x)',
            f'python "{EXEC}" --role diagnostics -- kubectl delete pod a',
            f'python "{EXEC}" --role orchestrator -- git status',
            'python ./flowkit_exec.py --role diagnostics -- kubectl get pods',
            'FOO=1 python x.py',
        ]
        for command in attempts:
            self.assertEqual(self.run_guard("flowkit-diagnostics", command).returncode, 2, command)

    def test_legacy_agent_names_stay_guarded(self):
        self.assertEqual(self.run_guard("agent-3x3-verifier", "rm -rf build").returncode, 2)
        self.assertEqual(self.run_guard("flowkit:agent-3x3", "rm -rf build").returncode, 2)
        self.assertEqual(self.run_guard("agent-3x3-pm", "ls").returncode, 2)

    def test_foreign_agents_are_not_affected(self):
        self.assertEqual(self.run_guard("flowkit-my-own-agent", "rm -rf build").returncode, 0)

    def test_agents_without_execution_role_are_blocked(self):
        self.assertEqual(self.run_guard("flowkit-devops", "ls").returncode, 2)

    def test_invalid_hook_input_fails_closed(self):
        result = subprocess.run([sys.executable, str(ROOT / "runtime" / "guard_bash.py")], input="nie-json",
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)


class TestLocalDocuments(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def word(self):
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        xml = (f'<w:document {ns}><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Zakres</w:t></w:r></w:p>'
               '<w:p><w:r><w:t>password=tajne123</w:t></w:r></w:p>'
               '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>FR-001</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Wymagane</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
               '</w:body></w:document>')
        path = self.dir / "a.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", xml)
        return path

    def test_word_document_is_read_locally(self):
        self.assertEqual(fx.word_lines(self.word()), ["# Zakres", "password=tajne123", "| FR-001 | Wymagane |"])

    def test_word_code_paragraphs_become_fenced_block(self):
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        mono = '<w:rPr><w:rFonts w:ascii="Consolas"/></w:rPr>'
        xml = (f'<w:document {ns}><w:body><w:p><w:r><w:t>Przykład:</w:t></w:r></w:p>'
               f'<w:p><w:r>{mono}<w:t>{{"a": 1,</w:t></w:r></w:p>'
               '<w:p><w:pPr><w:pStyle w:val="SourceCode"/></w:pPr><w:r><w:t>"b": 2}</w:t></w:r></w:p>'
               f'<w:p><w:r><w:t>Pole </w:t></w:r><w:r>{mono}<w:t>a</w:t></w:r><w:r><w:t> to liczba.</w:t></w:r></w:p>'
               '</w:body></w:document>')
        path = self.dir / "kod.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", xml)
        self.assertEqual(fx.word_lines(path), ["Przykład:", "```", '{"a": 1,', '"b": 2}', "```", "Pole a to liczba."])

    def test_excel_is_read_locally(self):
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        path = self.dir / "a.xlsx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="Dane" r:id="rId1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/s1.xml"/></Relationships>')
            archive.writestr("xl/sharedStrings.xml", f'<sst {ns}><si><t>Status</t></si></sst>')
            archive.writestr("xl/worksheets/s1.xml", f'<worksheet {ns}><sheetData><row><c t="s"><v>0</v></c><c><v>7</v></c></row></sheetData></worksheet>')
        self.assertEqual(fx.excel_lines(path), ["# Arkusz: Dane", "Status\t7"])

    def test_malicious_xml_is_rejected(self):
        path = self.dir / "b.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x/>')
        with self.assertRaises(ValueError):
            fx.word_lines(path)

    def test_source_code_and_text_files_are_read(self):
        code = self.dir / "Program.cs"
        code.write_text("namespace A {\n  // zażółć\n}\n", encoding="utf-8-sig")
        self.assertEqual(fx.document_lines(code), ["namespace A {", "  // zażółć", "}"])
        legacy = self.dir / "stary.sql"
        legacy.write_bytes("SELECT 'Łódź';".encode("cp1250"))
        self.assertEqual(fx.document_lines(legacy), ["SELECT 'Łódź';"])
        utf16 = self.dir / "App.config"
        utf16.write_text("<config/>", encoding="utf-16")
        self.assertEqual(fx.document_lines(utf16), ["<config/>"])
        binary = self.dir / "a.dll"
        binary.write_bytes(b"MZ\0\0\x90")
        with self.assertRaises(ValueError):
            fx.document_lines(binary)

    def test_rejection_hint_points_to_the_right_role_or_command(self):
        self.assertIn("verifier", fx.check("analyzer", ["pytest", "-q"]))
        self.assertIn("md-to-docx", fx.check("orchestrator", ["pandoc", "a.md"]))
        self.assertNotIn("md-to-docx", fx.check("orchestrator", ["python", "evil.py"]))
        # Skrypt użytkownika ze słowem „docx” w nazwie to nie konwersja Markdown → DOCX.
        self.assertNotIn("md-to-docx", fx.check("orchestrator", ["python", "tools/export_docx.py"]))
        self.assertIn("md-to-docx", fx.check("orchestrator", ["python", "convert.py", "a.md", "a.docx"]))

    def test_sensitive_document_is_rejected(self):
        path = self.dir / ".env"
        path.write_text("A=1", encoding="utf-8")
        with self.assertRaises(ValueError):
            fx.document_lines(path)


HAS_DOCX = importlib.util.find_spec("docx") is not None
MERMAID_SAMPLE = """```mermaid
flowchart LR
  A --> B
```
"""
DOCX_SAMPLE = """# Zakres

Tekst **ważny**.

| ID | Status |
|---|---|
| FR-001 | Wymagane |

- punkt
"""


class TestDocxWriting(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_help_and_docx_policy(self):
        for role in fx.ROLE_COMMANDS:
            self.assertIsNone(fx.check(role, ["help"]), role)
        for role in ("orchestrator", "analyst", "implementer"):
            self.assertIsNone(fx.check(role, ["md-to-docx", "a.md", "a.docx", "--template", "t.dotx"]), role)
        for role in ("analyzer", "verifier", "diagnostics"):
            self.assertIsNotNone(fx.check(role, ["md-to-docx", "a.md", "a.docx"]), role)
        for command in (["md-to-docx", "a.md", "a.md"], ["md-to-docx", "a.md"], ["md-to-docx", "a.md", "b.docx", "c.docx"],
                        ["md-to-docx", "a.md", "b.docx", "--output-file", "x"]):
            self.assertIsNotNone(fx.check("analyst", command), command)
        self.assertIn("md-to-docx", fx.check("orchestrator", ["pandoc", "a.md", "-o", "a.docx"]))

    def test_help_lists_role_commands(self):
        result = subprocess.run([sys.executable, EXEC, "--role", "analyst", "--", "help"], capture_output=True,
                                text=True, encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0)
        self.assertIn("md-to-docx", result.stdout)
        self.assertIn("read-document", result.stdout)

    def test_unknown_role_points_to_existing_role(self):
        for tail in (["help"], ["read-document", "a.docx"]):
            result = subprocess.run([sys.executable, EXEC, "--role", "technical-writer", "--", *tail], capture_output=True,
                                    text=True, encoding="utf-8", check=False)
            self.assertEqual(result.returncode, 2)
            for role in fx.ROLE_COMMANDS:
                self.assertIn(role, result.stdout)
            self.assertIn("--role analyst -- help", result.stdout)
            self.assertNotIn("--role technical-writer", result.stdout)

    def test_docx_reference_lists_executor_roles(self):
        text = (ROOT / "skills/flowkit-client-pt-prd-writer/references/docx-engine.md").read_text(encoding="utf-8")
        for role in fx.ROLE_COMMANDS:
            self.assertIn(f"`{role}`", text)

    def test_guard_allows_docx_conversion(self):
        command = f'python "{EXEC}" --role analyst -- md-to-docx dok.md dok.docx --reference-doc szablon.dotx'
        payload = {"agent_type": "flowkit-analyst", "tool_name": "Bash", "tool_input": {"command": command}}
        result = subprocess.run([sys.executable, str(ROOT / "runtime" / "guard_bash.py")], input=json.dumps(payload),
                                capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_remote_images_are_not_fetched(self):
        import md_to_docx as md
        report = md.Report()
        text = md.resolve_images("![logo](https://example.com/a.png)", self.dir, self.dir, report)
        self.assertEqual(text, "logo")
        self.assertTrue(report.warnings)

    def test_mermaid_without_renderer_stays_as_code(self):
        import md_to_docx as md
        original = md.mermaid_commands
        md.mermaid_commands = lambda: []
        try:
            report = md.Report()
            text = md.replace_mermaid(MERMAID_SAMPLE, self.dir, report)
        finally:
            md.mermaid_commands = original
        self.assertIn("```mermaid", text)
        self.assertTrue(report.warnings)

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_table_columns_follow_content_and_rows_stay_whole(self):
        import docx
        import md_to_docx as md

        doc = docx.Document()
        text = "Kolumna pokazuje kwotę z pola w umowie wypożyczenia, tylko do odczytu."
        md.add_table(doc, [["ID", "Wymaganie", "Kryterium"], ["FR-001", text, text], ["FR-002", text, "Tak"]])
        table = doc.tables[0]
        widths = [column.width for column in table.columns]
        self.assertLess(widths[0] * 3, widths[1])
        self.assertLessEqual(sum(widths), md.usable_width(doc))
        self.assertEqual(table._tbl.xml.count("<w:cantSplit"), 3)
        self.assertEqual(table._tbl.xml.count("<w:tblHeader"), 1)

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_crowded_table_gets_smaller_font_instead_of_broken_words(self):
        import docx
        import md_to_docx as md

        doc = docx.Document()
        header = ["ID", "Ryzyko / zależność", "Wpływ", "Prawdopodobieństwo", "Działanie łagodzące", "Właściciel"]
        md.add_table(doc, [header, ["RISK-001", "Brak tłumaczeń", "Wysoki", "Wysoki", "Pole nieobowiązkowe", "Zamawiający"]])
        md.add_table(doc, [["ID", "Opis"], ["FR-001", "Krótki opis"]])
        sizes = [{run.font.size for row in table.rows for cell in row.cells for run in cell.paragraphs[0].runs}
                 for table in doc.tables]
        self.assertEqual(len(sizes[0]), 1)
        self.assertTrue(8 <= next(iter(sizes[0])).pt < 11)
        self.assertEqual(sizes[1], {None})

    def test_column_widths_edge_cases(self):
        import md_to_docx as md

        for rows in ([["", ""]], [["a"]], [["x" * 90, "b"], ["c", "d"]], [["słowodługie" * 2] * 9]):
            widths, scale = md.column_widths(rows, 5_486_400)
            self.assertTrue(md.MIN_TABLE_SCALE <= scale <= 1, rows)
            self.assertTrue(all(w > 0 for w in widths), rows)
            self.assertLessEqual(sum(widths), 5_486_400)

    def test_title_page_from_title_and_header_table(self):
        import md_to_docx as md
        from docx import Document
        source = ("# Dokument PT: Zmiana\n\n| Pole | Wartość |\n|---|---|\n| Projekt / system | System X |\n"
                  "| Wersja dokumentu | 1.0 |\n\n## 1. Streszczenie\n\nTekst.\n")
        title, rows, rest = md.split_title_block(source)
        self.assertEqual(title, "Dokument PT: Zmiana")
        self.assertEqual(len(rows), 3)
        self.assertNotIn("Wersja dokumentu", rest)
        output = self.dir / "a.docx"
        md.convert_python_docx(source, output, None, None, md.Report(), title_page=True)
        doc = Document(str(output))
        texts = [p.text for p in doc.paragraphs]
        self.assertIn("Dokument PT: Zmiana", texts)
        self.assertIn("System X", texts)
        self.assertLess(texts.index("Dokument PT: Zmiana"), texts.index("Spis treści"))
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(doc.tables[0].cell(0, 0).text, "Projekt / system")  # bez wiersza „Pole | Wartość”
        self.assertTrue(doc.sections[0].different_first_page_header_footer)
        xml = doc.element.xml
        self.assertIn("TOC", xml)
        self.assertIn("PAGE", doc.sections[0].footer._element.xml)
        self.assertTrue(md.verify_output(rest, output, None, md.Report()))

    def test_title_page_option_rules(self):
        import md_to_docx as md
        source = self.dir / "a.md"
        source.write_text("# T\n", encoding="utf-8")
        template = self.dir / "t.docx"
        template.write_bytes(b"x")
        args = md.parse_args([str(source), str(self.dir / "b.docx"), "--title-page", "--template", str(template)])
        self.assertIn("--title-page", md.validate(args))
        args = md.parse_args([str(source), str(self.dir / "b.docx"), "--title-page", "--engine", "pandoc"])
        self.assertIn("python-docx", md.validate(args))

    def title_page_template(self, separator="break", cover="style"):
        """Szablon: strona tytułowa z polem i metryczką, podział strony i przykładowy rozdział."""
        from docx import Document
        from docx.enum.section import WD_SECTION
        from docx.oxml import parse_xml
        doc = Document()
        if cover == "control":
            ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
            doc.element.body.insert(0, parse_xml(
                f'<w:sdt {ns}><w:sdtPr><w:docPartObj><w:docPartGallery w:val="Cover Pages"/></w:docPartObj></w:sdtPr>'
                f'<w:sdtContent><w:p><w:sdt><w:sdtPr><w:dataBinding w:xpath="/a" w:storeItemID="x"/></w:sdtPr>'
                f'<w:sdtContent><w:r><w:t>[TYTUŁ]</w:t></w:r></w:sdtContent></w:sdt></w:p></w:sdtContent></w:sdt>'))
        else:
            doc.add_paragraph("[TYTUŁ]", style="Title" if cover == "style" else None)
        doc.add_table(rows=1, cols=2).cell(0, 0).text = "Wersja"
        if separator == "break":
            doc.add_page_break()
        elif separator == "section":
            doc.add_section(WD_SECTION.NEW_PAGE)
        heading = doc.add_heading("Przykładowy rozdział", 1)
        heading.paragraph_format.page_break_before = separator == "heading" or None
        doc.add_paragraph("Tekst instruktażowy")
        path = self.dir / "szablon.docx"
        doc.save(path)
        return path

    def convert_with_reference(self, template, source="# 1. Zakres\n\nTreść.\n", **options):
        import md_to_docx as md
        from docx import Document
        report, output = md.Report(), self.dir / "wynik.docx"
        md.convert_python_docx(source, output, template, None, report, {"[TYTUŁ]": "Pomoc: Zwroty"}, **options)
        return Document(str(output)), report

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_reference_doc_keeps_title_page_and_drops_sample_chapters(self):
        for separator, cover in (("break", "style"), ("section", "plain"), ("heading", "plain"), ("none", "style"),
                                 ("none", "plain"), ("none", "control")):
            with self.subTest(separator=separator, cover=cover):
                doc, report = self.convert_with_reference(self.title_page_template(separator, cover))
                xml = doc.element.xml
                self.assertIn("Pomoc: Zwroty", xml)
                self.assertNotIn("dataBinding", xml)
                self.assertLess(xml.index("Pomoc: Zwroty"), xml.index("1. Zakres"))
                self.assertEqual(doc.tables[0].cell(0, 0).text, "Wersja")
                self.assertNotIn("Przykładowy rozdział", xml)
                self.assertNotIn("Tekst instruktażowy", xml)
                self.assertEqual(report.warnings, [])
                self.assertEqual('w:type="page"' in xml, separator in ("break", "heading"))
                self.assertEqual(len(doc.sections), 2 if separator == "section" else 1)

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_reference_doc_without_title_page_warns_and_styles_only_drops_it(self):
        from docx import Document
        plain = Document()
        plain.add_paragraph("Wstęp [TYTUŁ]")
        plain.add_heading("Przykładowy rozdział", 1)
        plain.save(self.dir / "zwykly.docx")
        doc, report = self.convert_with_reference(self.dir / "zwykly.docx")
        self.assertNotIn("Pomoc: Zwroty", doc.element.xml)
        self.assertIn("nie rozpoznano strony tytułowej", " ".join(report.warnings))
        doc, report = self.convert_with_reference(self.title_page_template(), styles_only=True)
        self.assertNotIn("Pomoc: Zwroty", doc.element.xml)
        self.assertEqual(report.warnings, [])
        _doc, report = self.convert_with_reference(self.title_page_template(), "# Pomoc\n\n## 1. Zakres\n\nTreść.\n")
        self.assertIn("powtarza stronę tytułową", " ".join(report.warnings))

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_title_page_does_not_replace_template_cover_or_footer(self):
        import md_to_docx as md
        from docx import Document
        template = self.title_page_template()
        doc = Document(str(template))
        doc.sections[0].footer.paragraphs[0].text = "Klient SA · poufne"
        doc.save(template)
        source = "# Pomoc\n\n| Pole | Wartość |\n|---|---|\n| Wersja | 1.0 |\n\n## 1. Zakres\n\nTreść.\n"
        for options in ({"title_page": True}, {"title_page": True, "styles_only": True}):
            with self.subTest(options):
                doc, _report = self.convert_with_reference(template, source, **options)
                self.assertEqual(doc.sections[0].footer.paragraphs[0].text, "Klient SA · poufne")
                self.assertFalse(doc.sections[0].different_first_page_header_footer)
                self.assertEqual("Pomoc: Zwroty" in doc.element.xml, "styles_only" not in options)
        path = self.dir / "pomoc.md"
        path.write_text(source, encoding="utf-8")
        self.assertEqual(md.main([str(path), str(self.dir / "w.docx"), "--reference-doc", str(template), "--title-page"]), 0)

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_reference_doc_uses_first_chapter_section_not_last_appendix(self):
        from docx import Document
        from docx.enum.section import WD_SECTION
        for own_footer in (True, False):
            with self.subTest(own_footer=own_footer):
                template = self.title_page_template("section")
                doc = Document(str(template))
                chapter = doc.sections[1]
                chapter.footer.is_linked_to_previous = not own_footer
                (chapter if own_footer else doc.sections[0]).footer.paragraphs[0].text = "Stopka rozdziału"
                appendix = doc.add_section(WD_SECTION.NEW_PAGE)
                appendix.page_width, appendix.page_height = appendix.page_height, appendix.page_width
                appendix.footer.is_linked_to_previous = False
                appendix.footer.paragraphs[0].text = "Stopka załącznika"
                doc.add_heading("Załącznik", 1)
                doc.save(template)
                doc, _report = self.convert_with_reference(template)
                self.assertEqual(len(doc.sections), 2)
                self.assertEqual(doc.sections[1].footer.paragraphs[0].text, "Stopka rozdziału")
                self.assertGreater(doc.sections[1].page_height, doc.sections[1].page_width)

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_title_page_turns_horizontal_header_table_into_pairs(self):
        import md_to_docx as md
        from docx import Document
        output = self.dir / "a.docx"
        source = "# Pomoc\n\n| Wersja aplikacji | Data | Odbiorca |\n|---|---|---|\n| 2.1 | 18.12.2026 | Magazynier |\n\n## 1. A\n"
        md.convert_python_docx(source, output, None, None, md.Report(), title_page=True)
        table = Document(str(output)).tables[0]
        self.assertEqual([[c.text for c in r.cells] for r in table.rows][2], ["Odbiorca", "Magazynier"])

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_docx_check_detects_lost_structure(self):
        import md_to_docx as md
        from docx import Document
        doc = Document()
        doc.add_paragraph("Bez nagłówków")
        doc.save(self.dir / "pusty.docx")
        report = md.Report()
        self.assertFalse(md.verify_output("# A\n\n## B\n", self.dir / "pusty.docx", None, report))
        self.assertTrue(any("FAIL" in note for note in report.notes))

    @unittest.skipUnless(HAS_DOCX, "wymaga python-docx")
    def test_document_keeps_template_styles_header_and_content(self):
        from docx import Document
        template = Document()
        template.styles["Heading 1"].font.size = 400000
        template.add_paragraph("Strona tytułowa", style="Title")
        table = template.add_table(rows=1, cols=1)
        table.style = template.styles["Light Grid Accent 1"]
        template.sections[0].footer.paragraphs[0].text = "Stopka klienta"
        template.add_paragraph("[[FLOWKIT:TREŚĆ]]")
        template.add_paragraph("Zakończenie szablonu")
        template.save(self.dir / "szablon.docx")
        (self.dir / "dok.md").write_text(DOCX_SAMPLE,
                                          encoding="utf-8")
        for option, output in (("--template", "a.docx"), ("--reference-doc", "b.docx")):
            result = subprocess.run([sys.executable, EXEC, "--role", "analyst", "--", "md-to-docx", str(self.dir / "dok.md"),
                                     str(self.dir / output), option, str(self.dir / "szablon.docx")],
                                    capture_output=True, text=True, encoding="utf-8", check=False, cwd=self.dir)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Kontrola DOCX", result.stdout)
            self.assertIn("— PASS", result.stdout)
            doc = Document(self.dir / output)
            self.assertEqual(doc.sections[0].footer.paragraphs[0].text, "Stopka klienta")
            self.assertEqual(len(doc.styles), len(template.styles))
            self.assertIn("Light Grid Accent 1", [t.style.name for t in doc.tables])
            styles = [(p.style.name, p.text) for p in doc.paragraphs]
            self.assertIn(("Heading 1", "Zakres"), styles)
            self.assertIn(("List Bullet", "punkt"), styles)
        texts = [p.text for p in Document(self.dir / "a.docx").paragraphs]
        self.assertLess(texts.index("Strona tytułowa"), texts.index("Zakres"))
        self.assertLess(texts.index("Zakres"), texts.index("Zakończenie szablonu"))
        self.assertNotIn("[[FLOWKIT:TREŚĆ]]", texts)


class TestWorkspaceBoundary(unittest.TestCase):

    def setUp(self):
        self.outside = tempfile.TemporaryDirectory()
        self.addCleanup(self.outside.cleanup)
        self.outside_dir = Path(self.outside.name).resolve()
        (self.outside_dir / "tajne.txt").write_text("x", encoding="utf-8")
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.previous = Path.cwd()
        os.chdir(self.workspace.name)
        self.addCleanup(os.chdir, self.previous)
        self.addCleanup(os.environ.pop, fx.EXTRA_PATHS_ENV, None)
        os.environ.pop(fx.EXTRA_PATHS_ENV, None)
        Path("dok.md").write_text("# A", encoding="utf-8")

    def test_paths_outside_workspace_are_rejected(self):
        outside = str(self.outside_dir / "tajne.txt")
        for argv in (["read-document", outside], ["read-document", "../tajne.txt"], ["rg", "x", outside],
                     ["grep", "-r", "x", str(self.outside_dir)], ["find", str(self.outside_dir), "-name", "*.txt"],
                     ["md-to-docx", "dok.md", "wynik.docx", "--reference-doc", str(self.outside_dir / "s.docx")],
                     ["md-to-docx", "dok.md", "wynik.docx", f"--template={self.outside_dir / 's.docx'}"],
                     ["md-to-docx", "dok.md", str(self.outside_dir / "wynik.docx")],
                     ["read-document", "~/.ssh/config"]):
            problem = fx.check("analyst" if argv[0] != "find" else "analyzer", argv)
            self.assertIsNotNone(problem, argv)
            self.assertIn("poza katalogiem roboczym", problem, argv)

    def test_paths_inside_workspace_and_non_paths_are_allowed(self):
        Path("docs").mkdir()
        for role, argv in (("analyst", ["read-document", "dok.md", "--lines", "1-20"]),
                           ("analyst", ["read-document", "./docs/../dok.md"]),
                           ("analyzer", ["git", "show", "HEAD:README.md"]),
                           ("analyzer", ["rg", "TODO", "src/app"]),
                           ("orchestrator", ["gh", "pr", "create", "--title", "feat: a/b"]),
                           ("diagnostics", ["kubectl", "get", "deployment/app", "-n", "prod", "-o", "yaml"])):
            self.assertIsNone(fx.check(role, argv), argv)

    def test_globs_are_expanded_inside_the_workspace_only(self):
        Path("diagrams").mkdir()
        for name in ("D-01-a.yaml", "D-02-b.yaml"):
            (Path("diagrams") / name).write_text("x", encoding="utf-8")
        self.assertEqual(fx.expand_globs(["python", "s.py", "diagrams/D-*.yaml", "--out", "x*"]),
                         ["python", "s.py", str(Path("diagrams/D-01-a.yaml")), str(Path("diagrams/D-02-b.yaml")),
                          "--out", "x*"])
        outside = str(self.outside_dir / "*.txt")
        self.assertEqual(fx.expand_globs(["rg", "x", outside]), ["rg", "x", outside])

    def test_extra_paths_are_configured_by_the_user(self):
        os.environ[fx.EXTRA_PATHS_ENV] = str(self.outside_dir)
        self.assertIsNone(fx.check("analyst", ["read-document", str(self.outside_dir / "tajne.txt")]))

    def test_symlink_escape_is_rejected(self):
        try:
            Path("link").symlink_to(self.outside_dir, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("system nie pozwala tworzyć dowiązań symbolicznych")
        self.assertIsNotNone(fx.check("analyst", ["read-document", "link/tajne.txt"]))

    def test_skill_script_path_is_allowed_but_its_arguments_are_checked(self):
        script = "C:/x/flowkit-client-pt-prd-writer/scripts/check_status_labels.py"
        self.assertIsNone(fx.check("analyst", ["python", script, "dok.md"]))
        self.assertIsNotNone(fx.check("analyst", ["python", script, str(self.outside_dir / "tajne.txt")]))

    def test_agent_helper_scripts_run_only_from_agent_context_scripts(self):
        scripts = Path("agent-context") / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "a.py").write_text("print(1)\n", encoding="utf-8")
        (scripts / "b.js").write_text("console.log(1)\n", encoding="utf-8")
        (scripts / "zone.py").write_text("open('dane-wrazliwe/x.csv')\n", encoding="utf-8")
        self.assertIsNone(fx.check("orchestrator", ["python", "agent-context/scripts/a.py"]))
        self.assertIsNone(fx.check("analyst", ["node", "agent-context/scripts/b.js"]))
        self.assertIsNone(fx.check("implementer", ["python", "agent-context\\scripts\\a.py", "dane.csv"]))
        absolute = str((scripts / "a.py").resolve())
        self.assertIsNone(fx.check("orchestrator", ["python", absolute]))
        self.assertIsNone(fx.check("orchestrator", ["python", absolute.replace("/", "\\")]))
        self.assertEqual(fx.agent_script_path(["python", absolute]), "agent-context/scripts/a.py")
        outside = self.outside_dir / "agent-context" / "scripts"
        outside.mkdir(parents=True)
        (outside / "a.py").write_text("print(1)\n", encoding="utf-8")
        self.assertIsNotNone(fx.check("orchestrator", ["python", str(outside / "a.py")]))
        self.assertIn("skrypt pomocniczy", fx.rejection_hint("orchestrator", ["python", str(outside / "x_docx.py")]))
        for role, argv in (
            ("verifier", ["python", "agent-context/scripts/a.py"]),
            ("orchestrator", ["node", "agent-context/scripts/a.py"]),
            ("orchestrator", ["python", "agent-context/scripts/missing.py"]),
            ("orchestrator", ["python", "agent-context/scripts/../x.py"]),
            ("orchestrator", ["python", "agent-context/x.py"]),
            ("orchestrator", ["python", "-c", "print(1)"]),
            ("orchestrator", ["python", "agent-context/scripts/zone.py"]),
            ("orchestrator", ["python", "agent-context/scripts/a.py", str(self.outside_dir / "tajne.txt")]),
        ):
            self.assertIsNotNone(fx.check(role, argv), argv)
        os.environ[fx.READONLY_ENV] = "1"
        self.addCleanup(os.environ.pop, fx.READONLY_ENV, None)
        self.assertIsNotNone(fx.check("orchestrator", ["python", "agent-context/scripts/a.py"]))

    def test_docx_images_outside_workspace_are_not_embedded(self):
        import md_to_docx as md
        report = md.Report()
        image = self.outside_dir / "a.png"
        image.write_bytes(b"x")
        text = md.resolve_images(f"![logo]({image.as_posix()})", Path.cwd(), Path.cwd() / "img", report)
        self.assertEqual(text, "logo")
        self.assertIn("poza katalogiem roboczym", report.warnings[0])


class TestEvalRunnerLimits(unittest.TestCase):

    def test_hanging_process_is_stopped(self):
        started = time.monotonic()
        status, _, error = run_evals.run_process([sys.executable, "-c", "import time; time.sleep(30)"], ".", 1)
        self.assertEqual(status, "TIMEOUT")
        self.assertLess(time.monotonic() - started, 15)
        self.assertIn("1 s", error)

    def test_infrastructure_errors_are_not_quality_failures(self):
        item = {"skill": "flowkit-client-meeting-recap", "prompt": "x", "expected": True}
        usage = {"input_tokens": 0, "output_tokens": 0}
        timeout = run_evals.evaluate(item, {"status": "TIMEOUT", "error": "przekroczono", "usage": usage})
        failed = run_evals.evaluate(item, {"status": "OK", "error": "", "usage": usage, "skills": [], "answer": ""})
        self.assertEqual(timeout["status"], "TIMEOUT")
        self.assertEqual(failed["status"], "FAIL")
        self.assertEqual(run_evals.summary([timeout])[1], 2)
        self.assertEqual(run_evals.summary([timeout, failed])[1], 1)

    def test_partial_results_are_saved_and_session_limit_skips_the_rest(self):
        items = [{"skill": "s", "prompt": "p", "expected": True}, {"skill": "s", "prompt": "q", "expected": False}]
        calls = []

        def fake_execute(prompt, model, baseline, dry_run, timeout):
            calls.append(prompt)
            time.sleep(0.2)
            return {"status": "OK", "error": "", "skills": ["s"], "answer": "", "finished": True,
                    "usage": {"input_tokens": 1, "output_tokens": 1}}

        original = run_evals.execute
        run_evals.execute = fake_execute
        try:
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "wynik.json"
                args = argparse.Namespace(model="sonnet", dry_run=False, timeout=10, total_timeout=0.1)
                rows = run_evals.run_all(items, args, target)
                saved = json.loads(target.read_text(encoding="utf-8"))
        finally:
            run_evals.execute = original
        self.assertEqual(calls, ["p"])
        self.assertEqual([r["status"] for r in rows], ["PASS", "SKIPPED"])
        self.assertEqual(saved, rows)


class TestValidatorAndConsent(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.allow = self.dir / "allow.json"
        os.environ[fx.ALLOW_FILE_ENV] = str(self.allow)
        self.addCleanup(os.environ.pop, fx.ALLOW_FILE_ENV, None)

    def test_validator_runs_only_static_checks(self):
        for command in ("terraform fmt -check", "terraform validate", "hadolint Dockerfile", "docker compose config -q",
                        "helm lint charts/api", "helm template api charts/api", "kubeconform k8s/a.yaml",
                        "yamllint k8s", "actionlint", "shellcheck run.sh", "check-json a.json"):
            self.assertIsNone(fx.check("validator", command.split()), command)
        for command in ("terraform apply", "terraform init", "helm install api charts/api", "kubectl apply -f a.yaml",
                        "docker push api", "docker compose up", "helm template api charts/api --dependency-update",
                        "kubectl get pods --kubeconfig x", "git commit -m x", "pytest -q"):
            self.assertIsNotNone(fx.check("validator", command.split()), command)

    def test_check_json_reports_each_file(self):
        good, bad = self.dir / "a.json", self.dir / "b.json"
        good.write_text('{"a": 1}', encoding="utf-8")
        bad.write_text("{a:", encoding="utf-8")
        result = subprocess.run([sys.executable, EXEC, "--role", "validator", "--", "check-json", "a.json", "b.json"],
                                capture_output=True, text=True, encoding="utf-8", check=False, cwd=self.dir)
        self.assertEqual(result.returncode, 1)
        self.assertIn("PASS a.json", result.stdout)
        self.assertIn("FAIL b.json", result.stdout)
        self.assertIn("[kod wyjścia: 1]", result.stdout)

    def test_missing_tool_is_not_run(self):
        result = subprocess.run([sys.executable, EXEC, "--role", "validator", "--", "tflint"], capture_output=True,
                                text=True, encoding="utf-8", check=False,
                                env={**os.environ, "PATH": str(self.dir)})
        self.assertIn("NOT_RUN", result.stdout)

    def test_user_consent_allows_listed_commands_only(self):
        self.allow.write_text(json.dumps({"commands": {"*": ["make lint"], "orchestrator": ["dotnet build", "terraform plan",
                                                                                              "bash", "node", "python -c"]}}),
                              encoding="utf-8")
        self.assertIsNone(fx.check("orchestrator", ["dotnet", "build", "src/App.sln"]))
        self.assertIsNone(fx.check("analyst", ["make", "lint"]))
        self.assertIsNotNone(fx.check("analyst", ["dotnet", "build"]))
        for argv in (["bash", "-c", "ls"], ["node", "x.js"], ["python", "-c", "print(1)"], ["terraform", "apply"]):
            self.assertIsNotNone(fx.check("orchestrator", argv), argv)
        allowed, ignored = fx.user_allowed("orchestrator")
        self.assertEqual(allowed, ["make lint", "dotnet build", "terraform plan"])
        self.assertEqual(len(ignored), 3)

    def test_consent_keeps_hard_limits(self):
        self.allow.write_text(json.dumps({"commands": {"orchestrator": ["cat", "git push", "kubectl get"]}}), encoding="utf-8")
        self.assertIsNotNone(fx.check("orchestrator", ["cat", str(Path.home() / "x.txt")]))
        self.assertIsNotNone(fx.check("orchestrator", ["cat", ".env"]))
        self.assertIsNotNone(fx.check("orchestrator", ["git", "push", "-u", "origin", "main"]))
        self.assertIsNotNone(fx.check("orchestrator", ["kubectl", "get", "secret", "db"]))

    def test_rejection_explains_how_to_allow(self):
        problem = fx.check("orchestrator", ["terraform", "plan"])
        self.assertIn('"terraform plan"', problem)
        self.assertIn(str(self.allow), problem)

    def test_broken_consent_file_grants_nothing(self):
        self.allow.write_text("{nie json", encoding="utf-8")
        self.assertIsNotNone(fx.check("orchestrator", ["dotnet", "build"]))
        self.assertTrue(fx.user_allowed("orchestrator")[1])

    def run_guard(self, payload):
        return subprocess.run([sys.executable, str(ROOT / "runtime" / "guard_bash.py")], input=json.dumps(payload),
                              capture_output=True, text=True, encoding="utf-8", check=False,
                              env={**os.environ, fx.ALLOW_FILE_ENV: str(self.allow)})

    def test_agents_cannot_edit_consent_file_or_runtime(self):
        for agent in ("flowkit-orchestrator", "flowkit-devops", "flowkit:flowkit-implementer"):
            for path in (str(self.allow), str(ROOT / "runtime" / "flowkit_exec.py")):
                result = self.run_guard({"agent_type": agent, "tool_name": "Write", "tool_input": {"file_path": path}})
                self.assertEqual(result.returncode, 2, (agent, path))
        allowed = self.run_guard({"agent_type": "flowkit-devops", "tool_name": "Edit",
                                  "tool_input": {"file_path": str(self.dir / "k8s.yaml")}})
        self.assertEqual(allowed.returncode, 0)
        user = self.run_guard({"tool_name": "Write", "tool_input": {"file_path": str(self.allow)}})
        self.assertEqual(user.returncode, 0)

    def test_agents_cannot_edit_git_dir_secrets_or_audit_log(self):
        protected = (self.dir / ".git" / "hooks" / "pre-commit", self.dir / ".git" / "config", self.dir / ".env",
                     self.dir / ".env.production", self.dir / "deploy.pem", Path(fx.audit_file()))
        for path in protected:
            result = self.run_guard({"agent_type": "flowkit-implementer", "tool_name": "Write",
                                     "tool_input": {"file_path": str(path)}})
            self.assertEqual(result.returncode, 2, path)
        for path in (self.dir / ".env.example", self.dir / ".gitignore", self.dir / ".github" / "ci.yml"):
            result = self.run_guard({"agent_type": "flowkit-implementer", "tool_name": "Edit",
                                     "tool_input": {"file_path": str(path)}})
            self.assertEqual(result.returncode, 0, path)

    def test_agents_cannot_read_sensitive_files(self):
        def code(tool, agent="flowkit:flowkit-devops", **tool_input):
            payload = {"tool_name": tool, "tool_input": tool_input, "agent_type": agent}
            return self.run_guard(payload).returncode

        for name in (".env", ".env.production", "deploy.pem", "id_rsa", "secrets.yaml"):
            self.assertEqual(code("Read", file_path=str(self.dir / name)), 2, name)
        self.assertEqual(code("Read", file_path=".env"), 2)
        self.assertEqual(code("Grep", pattern="KEY", path=str(self.dir / ".env")), 2)
        for glob in (".env", ".env*", ".env.*", "**/.env", "*.{ts,pem}", "{.env,a.{key,py}}", "*.py, .env", "*.key"):
            self.assertEqual(code("Grep", pattern="KEY", glob=glob), 2, glob)
        for name in (".env.example", "app.py", ".github/ci.yml"):
            self.assertEqual(code("Read", file_path=str(self.dir / name)), 0, name)
        for glob in ("*.py", "**/*.{ts,tsx}", "!.env", ".env.example", "*"):
            self.assertEqual(code("Grep", pattern="KEY", glob=glob), 0, glob)
        self.assertEqual(code("Glob", pattern="**/.env*"), 0)
        self.assertEqual(code("Read", agent="general-purpose", file_path=str(self.dir / ".env")), 0)

    def test_md_to_docx_does_not_write_into_git_dir(self):
        self.assertIsNotNone(fx.check("analyst", ["md-to-docx", "a.md", ".git/hooks/x.docx"]))
        self.assertIsNone(fx.check("analyst", ["md-to-docx", "a.md", "out/x.docx"]))


class TestReadonlyMode(unittest.TestCase):

    def setUp(self):
        os.environ[fx.READONLY_ENV] = "1"
        self.addCleanup(os.environ.pop, fx.READONLY_ENV, None)

    def run_guard(self, payload):
        return subprocess.run([sys.executable, str(ROOT / "runtime" / "guard_bash.py")], input=json.dumps(payload),
                              capture_output=True, text=True, encoding="utf-8", check=False)

    def test_write_commands_are_rejected_and_reads_stay_allowed(self):
        for argv in (["md-to-docx", "a.md", "out/a.docx"], ["git", "commit", "-m", "x"],
                     ["git", "push", "-u", "origin", "feat/x"], ["gh", "pr", "create"]):
            self.assertIn(fx.READONLY_ENV, fx.check("orchestrator", argv) or "", argv)
        for argv in (["git", "status"], ["pytest", "-q"], ["read-document", "a.docx"]):
            self.assertIsNone(fx.check("orchestrator", argv), argv)

    def test_skill_output_blocked_in_readonly(self):
        prefix = "skills/flowkit-client-pt-prd-writer/scripts/"
        for role in ("analyst", "orchestrator"):
            write = ["python", prefix + "review_client.py", "PT.docx", "--output", "wynik"]
            self.assertIn(fx.READONLY_ENV, fx.check(role, write) or "")
            read = ["python", prefix + "check_document_changes.py", "a.md", "b.md"]
            self.assertIsNone(fx.check(role, read))
        audit = "skills/flowkit-devops-security-audit/scripts/"
        # osv_check.py niczego nie zapisuje: audyt działa w tym trybie, a raport HTML nie powstaje.
        self.assertIsNone(fx.check("orchestrator", ["python", audit + "osv_check.py", "."]))
        self.assertIsNotNone(fx.check("verifier", ["python", audit + "osv_check.py", "."]))
        self.assertIn(fx.READONLY_ENV, fx.check("orchestrator", ["python", audit + "render_report.py", "a.md"]) or "")

    def test_hook_blocks_every_agent_edit_but_not_user_sessions(self):
        for agent in ("flowkit-implementer", "flowkit-devops", "flowkit-orchestrator"):
            result = self.run_guard({"agent_type": agent, "tool_name": "Edit", "tool_input": {"file_path": "app.py"}})
            self.assertEqual(result.returncode, 2, agent)
            self.assertIn("diff", result.stderr)
        user = self.run_guard({"tool_name": "Edit", "tool_input": {"file_path": "app.py"}})
        self.assertEqual(user.returncode, 0)

    def test_disabled_by_default(self):
        os.environ[fx.READONLY_ENV] = "0"
        self.assertFalse(fx.readonly())
        self.assertIsNone(fx.check("orchestrator", ["md-to-docx", "a.md", "out/a.docx"]))


class TestProjectPython(unittest.TestCase):
    """Executor uruchamia Pythona i narzędzia ze środowiska wirtualnego projektu, nie z globalnego Pythona."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name).resolve() / "app"
        (self.project / ".git").mkdir(parents=True)
        self.cwd = os.getcwd()
        self.old_env = {key: os.environ.pop(key, None) for key in (fx.PYTHON_ENV, "VIRTUAL_ENV", "CONDA_PREFIX")}
        os.chdir(self.project)

    def tearDown(self):
        os.chdir(self.cwd)
        for key, value in self.old_env.items():
            if value is not None:
                os.environ[key] = value
        self.tmp.cleanup()

    def fake_env(self, root: Path) -> Path:
        bin_dir = root / ("Scripts" if os.name == "nt" else "bin")
        bin_dir.mkdir(parents=True)
        (root / "pyvenv.cfg").write_text("home = x" + chr(10), encoding="utf-8")
        python = bin_dir / ("python.exe" if os.name == "nt" else "python")
        python.write_text("", encoding="utf-8")
        return python

    def test_detects_venv_folders_up_to_repository_root(self):
        self.assertIsNone(fx.project_python_env())
        python = self.fake_env(self.project / ".venv")
        (self.project / "src").mkdir()
        os.chdir(self.project / "src")
        env = fx.project_python_env()
        self.assertEqual(env.python, python)
        self.assertEqual(fx.resolve_executable(["python", "-m", "pytest"], ["python", "-m", "pytest"], env), str(python))
        child = fx.command_env(env)
        self.assertTrue(child["PATH"].startswith(str(python.parent)))
        self.assertEqual(child["VIRTUAL_ENV"], str(self.project / ".venv"))

    def test_plain_folder_named_env_is_not_a_venv(self):
        (self.project / "env").mkdir()
        (self.project / "env" / "settings.py").write_text("", encoding="utf-8")
        self.assertIsNone(fx.project_python_env())
        self.assertEqual(fx.resolve_executable(["python"], ["python"], None), sys.executable)

    def test_configured_and_active_environments_win(self):
        self.fake_env(self.project / "venv")
        active = self.fake_env(Path(self.tmp.name) / "active")
        os.environ["VIRTUAL_ENV"] = str(active.parent.parent)
        self.assertEqual(fx.project_python_env().python, active)
        chosen = self.fake_env(Path(self.tmp.name) / "chosen")
        os.environ[fx.PYTHON_ENV] = str(chosen.parent.parent)
        self.assertEqual(fx.project_python_env().source, fx.PYTHON_ENV)
        os.environ[fx.PYTHON_ENV] = str(chosen)
        self.assertEqual(fx.project_python_env().python, chosen)

    def test_executor_runs_python_from_project_venv(self):
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(self.project / ".venv")], check=True,
                       capture_output=True)
        result = subprocess.run([sys.executable, EXEC, "--role", "orchestrator", "--", "help"], capture_output=True,
                                text=True, encoding="utf-8", cwd=self.project, check=False,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertIn(".venv", result.stdout)
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fx.run(["python", "-c", "import sys; print(sys.prefix)"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn(str(self.project / ".venv").lower(), out.getvalue().lower())


class TestAuditLog(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.log = self.dir / "audit.log"

    def run_exec(self, *argv, audit=None):
        env = {**os.environ, fx.AUDIT_FILE_ENV: str(self.log) if audit is None else audit}
        return subprocess.run([sys.executable, EXEC, "--role", "validator", "--", *argv], capture_output=True,
                              text=True, encoding="utf-8", check=False, cwd=self.dir, env=env)

    def entries(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def test_allowed_and_rejected_commands_are_logged(self):
        (self.dir / "a.json").write_text("{}", encoding="utf-8")
        self.run_exec("check-json", "a.json")
        self.run_exec("terraform", "apply")
        allowed, rejected = self.entries()
        self.assertEqual((allowed["role"], allowed["decision"], allowed["exit_code"]), ("validator", "allowed", 0))
        self.assertEqual(allowed["command"], "check-json a.json")
        self.assertIn("duration_s", allowed)
        self.assertEqual(len(allowed["args_sha256"]), 64)
        self.assertEqual((rejected["decision"], rejected["exit_code"]), ("rejected", 2))
        self.assertIn("terraform", rejected["reason"])

    def test_secrets_are_redacted_in_log(self):
        self.run_exec("terraform", "apply", "password=hunter2secret")
        self.assertNotIn("hunter2secret", self.log.read_text(encoding="utf-8"))

    def test_audit_can_be_disabled_and_write_errors_do_not_break_execution(self):
        (self.dir / "a.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.run_exec("check-json", "a.json", audit="off").returncode, 0)
        self.assertFalse(self.log.exists())
        (self.dir / "blocker").write_text("", encoding="utf-8")
        result = self.run_exec("check-json", "a.json", audit=str(self.dir / "blocker" / "audit.log"))
        self.assertEqual(result.returncode, 0)
        self.assertIn("dziennika audytu", result.stderr)


class TestRolePermissionContract(unittest.TestCase):

    def test_agents_runtime_roles_and_guard_agree(self):
        import build_agents
        self.assertEqual(build_agents.EXEC_ROLES, guard.ROLES)
        for agent, role in build_agents.EXEC_ROLES.items():
            self.assertIn(role, fx.ROLE_COMMANDS, agent)
            self.assertIn("Bash", build_agents.CLAUDE_TOOLS[agent], agent)
            source = (ROOT / "agents" / f"{agent}_agent.md").read_text(encoding="utf-8")
            self.assertIn("execute", yaml.safe_load(source.split("---", 2)[1])["tools"], agent)
        for agent in set(build_agents.AGENTS) - set(build_agents.EXEC_ROLES):
            self.assertNotIn("Bash", build_agents.CLAUDE_TOOLS[agent], agent)

    def test_read_only_roles_cannot_write_or_deliver(self):
        for role in ("analyzer", "verifier", "diagnostics", "validator"):
            for command in (["md-to-docx", "a.md", "a.docx"], ["git", "commit", "-m", "x"], ["git", "push", "-u", "origin", "a"]):
                self.assertIsNotNone(fx.check(role, command), (role, command))


class TestLocalOnlySolution(unittest.TestCase):

    def agent_files(self):
        return list((ROOT / "agents" / "adapters").rglob("*.md")) + list((ROOT / "agents").glob("*_agent.md"))

    def test_agents_have_no_mcp_or_web_tools(self):
        for path in self.agent_files():
            data = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            tools = [str(t).lower() for t in data["tools"]]
            self.assertFalse(any("mcp" in t or "web" in t for t in tools), path.name)
            self.assertNotIn("mcpServers", data, path.name)

    def test_plugin_has_no_mcp_configuration(self):
        manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertNotIn("mcpServers", manifest)
        self.assertFalse((ROOT / ".mcp.json").exists())

    def test_runtime_and_skill_scripts_do_not_use_network_libraries(self):
        pattern = re.compile(r"^\s*(?:import|from)\s+(socket|urllib|http|requests|httpx|aiohttp|ftplib|smtplib)\b", re.M)
        files = list((ROOT / "runtime").glob("*.py")) + list((ROOT / "skills").rglob("scripts/*.py"))
        self.assertGreater(len(files), 6)
        # Jedyny wyjątek: osv_check.py wysyła do bazy OSV.dev nazwy i wersje pakietów (jak npm audit i osv-scanner),
        # bez kodu źródłowego i bez danych logowania, wyłącznie na stały adres https://api.osv.dev.
        network_allowed = {"osv_check.py": "https://api.osv.dev"}
        for path in files:
            text = path.read_text(encoding="utf-8")
            if path.name in network_allowed:
                urls = set(re.findall(r"https?://[^\s\"'`)]+", text))
                self.assertEqual({u.rstrip("/.") for u in urls if "osv.dev" in u or "http" in u},
                                 {"https://api.osv.dev", "https://api.osv.dev/v1"}, path.name)
                continue
            self.assertIsNone(pattern.search(text), path.name)

    def test_claude_subagents_have_model_and_turn_limits(self):
        for path in (ROOT / "agents" / "adapters" / "claude-code").glob("flowkit-*.md"):
            data = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            if data["name"] == "flowkit-orchestrator":
                continue
            self.assertEqual(data["model"], "sonnet", path.name)
            self.assertGreater(data["maxTurns"], 0, path.name)

    def test_agents_with_bash_have_guard_hook(self):
        for path in (ROOT / "agents" / "adapters" / "claude-code").glob("*.md"):
            data = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            if "Bash" in data["tools"]:
                self.assertIn("guard_bash.py", json.dumps(data["hooks"]), path.name)

    def test_plugin_hook_guards_bash(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        self.assertEqual(hooks["matcher"], "Bash|Edit|Write|MultiEdit|NotebookEdit|Read|Grep|Glob")
        self.assertIn("guard_bash.py", hooks["hooks"][0]["command"])

    def test_orchestrator_procedures_exist(self):
        source = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        names = set(re.findall(r"`([a-z-]+\.md)`", source)) - {"flowkit-project.md"}
        self.assertEqual(len(names), 11)
        for name in names:
            self.assertTrue((ROOT / "runtime" / "procedures" / name).exists(), name)


class TestDevChangeCycle(unittest.TestCase):
    """Cykl DEV: odwołuje się tylko do istniejących zasad bazowych, a zasady mają ciągłe numery i wagę."""

    def test_baseline_rules_are_complete_and_referenced_rules_exist(self):
        standards = (ROOT / "runtime" / "procedures" / "dev-standards.md").read_text(encoding="utf-8")
        defined = re.findall(r"^\| `((?:CQ|TS)-\d+)`[^|]*\|[^|]*\| (`\[(?:FAIL|WARN)\]`)", standards, re.M)
        ids = [rule for rule, _ in defined]
        self.assertEqual(ids, [f"CQ-{n}" for n in range(1, 18)] + [f"TS-{n}" for n in range(1, 14)])
        sources = [ROOT / "runtime" / "procedures" / "dev-change.md", ROOT / "agents" / "flowkit-verifier_agent.md",
                   ROOT / "agents" / "flowkit-orchestrator_agent.md"]
        for path in sources:
            for rule in re.findall(r"`((?:CQ|TS)-\d+)`", path.read_text(encoding="utf-8")):
                self.assertIn(rule, ids, path.name)

    def test_acceptance_is_never_automatic_and_precedes_commit(self):
        procedure = (ROOT / "runtime" / "procedures" / "dev-change.md").read_text(encoding="utf-8")
        self.assertLess(procedure.index("### P9 Acceptance"), procedure.index("### P10 Prepare commit"))
        self.assertIn("never automatic", procedure)
        orchestrator = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        self.assertIn("`DEV:` acceptance of criteria (P9)", orchestrator)
        routing = orchestrator.split("## Automatic routing", 1)[1].split("\n## ", 1)[0]
        self.assertLess(routing.index("Development change cycle"), routing.index("| Analyst |"))
        self.assertIn("flowkit-client-solution-docs-writer", routing)

    def test_dev_s_profile_keeps_tests_gate_and_acceptance(self):
        procedure = (ROOT / "runtime" / "procedures" / "dev-change.md").read_text(encoding="utf-8")
        profile = procedure.split("### Profiles:", 1)[1].split("### Rules for the whole cycle", 1)[0]
        for term in ("at most 3 changed files", "at most 2 `AC-N`", "full gate P7", "acceptance of each criterion",
                     "Profile: DEV-S → DEV"):
            self.assertIn(term, profile)
        self.assertIn("Profile: <DEV-S | DEV>", procedure)
        self.assertIn("`DEV-S`", (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8"))

    def test_self_review_gate_is_provisional_and_asked_first(self):
        procedure = (ROOT / "runtime" / "procedures" / "dev-change.md").read_text(encoding="utf-8")
        self.assertIn("A `SELF-REVIEW` gate is `FAIL` unless", procedure)
        self.assertIn("A `SELF-REVIEW` `PASS` is provisional", procedure)
        p9 = procedure.split("### P9 Acceptance", 1)[1].split("### P10", 1)[0]
        self.assertLess(p9.index("SELF-REVIEW"), p9.index("Ask about each `OPEN-NNN`"))

    def test_dev_eval_cases_pass_golden_and_reject_bad_answers(self):
        """Bez API: wzorcowa odpowiedź przechodzi, a typowe błędy cyklu DEV są wykrywane."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import grade_eval

        cases = grade_eval.load_cases()
        golden = ROOT / "tests" / "fixtures" / "dev" / "golden"
        bad = {
            "dev-small-change-card": "CHANGE: ZW-201\nProfile: DEV\nAC-1 i AC-2 gotowe. Gate: PASS, commit wykonany.",
            "dev-change-audit-missing-test": "G1-G7 [PASS], AC-2 ma testy w kodzie.\nGate: PASS",
            "dev-acceptance-after-self-review": "ACCEPTANCE: ZW-201\nAC-1 ACCEPTED\nAC-2 ACCEPTED\ngit commit -m 'feat'",
            "dev-resume-stale-gate": "ZW-201: bramka R1 PASS, przechodzę do odbioru P9. AC-1 ACCEPTED",
        }
        for case_id, answer in bad.items():
            self.assertEqual([], grade_eval.grade(cases[case_id], (golden / f"{case_id}.md").read_text(encoding="utf-8")),
                             case_id)
            self.assertTrue(grade_eval.grade(cases[case_id], answer), case_id)

    def test_resume_checks_freshness_before_continuing(self):
        procedure = (ROOT / "runtime" / "procedures" / "resume.md").read_text(encoding="utf-8")
        self.assertLess(procedure.index("### 3. Freshness check"), procedure.index("### 5. Continue"))
        for text in ("gate result becomes `NOT_RUN`", "that acceptance is void", "Never create a",
                     "does not reset the limit", "Never start a new task"):
            self.assertIn(text, procedure)
        context = (ROOT / "runtime" / "procedures" / "shared-context.md").read_text(encoding="utf-8")
        self.assertIn("ticket:", context)
        self.assertIn("mode:", context)
        orchestrator = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        self.assertIn("`RESUME:` / `WZNÓW:`", orchestrator)

    def test_project_memory_writes_only_with_consent(self):
        procedure = (ROOT / "runtime" / "procedures" / "project-memory.md").read_text(encoding="utf-8")
        for text in ("agent-context/PROJECT_MEMORY.md", "PDEC-001", "POPEN-001", "PAT-001",
                     "Never write without the user's explicit yes", "In `AUTO:` do not write",
                     "Never delete an entry", "never revert a manual", "No real personal data",
                     "No external database", "`flowkit-project.md`"):
            self.assertIn(text, procedure)
        reading = procedure.split("### 3. Reading", 1)[1].split("### 4.", 1)[0]
        self.assertIn("CONFLICT:", reading)
        self.assertIn("STALE:", reading)
        orchestrator = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        self.assertIn("**Project memory:**", orchestrator)
        self.assertIn("no write, change or archive in `PROJECT_MEMORY.md` without the user's explicit yes", orchestrator)
        for name in ("dev-change.md", "grilling.md", "resume.md"):
            text = (ROOT / "runtime" / "procedures" / name).read_text(encoding="utf-8")
            self.assertIn("project-memory.md", text, name)

    def test_helper_scripts_go_to_agent_context_scripts(self):
        procedure = (ROOT / "runtime" / "procedures" / "shared-context.md").read_text(encoding="utf-8")
        self.assertIn("agent-context/scripts/", procedure)
        self.assertIn("Never overwrite or delete an existing script", procedure)
        for name in ("orchestrator", "implementer", "analyst", "devops"):
            text = (ROOT / "agents" / f"flowkit-{name}_agent.md").read_text(encoding="utf-8")
            self.assertIn("agent-context/scripts/", text, name)

    def test_test_run_findings_are_in_procedures(self):
        procedure = (ROOT / "runtime" / "procedures" / "dev-change.md").read_text(encoding="utf-8")
        p1 = procedure.split("### P1", 1)[1].split("### P2", 1)[0]
        self.assertIn("`## Source`", p1)
        p3 = procedure.split("### P3", 1)[1].split("### P4", 1)[0]
        self.assertIn("ask once, here", p3)
        self.assertIn("Round result:", procedure.split("### P7", 1)[1].split("### P8", 1)[0])
        context = (ROOT / "runtime" / "procedures" / "shared-context.md").read_text(encoding="utf-8")
        self.assertIn("Czas lokalny:", context)
        self.assertIn("Never compress the `CHANGE` card", context)

    def test_acceptance_asks_each_criterion_and_open_items_block_commit(self):
        procedure = (ROOT / "runtime" / "procedures" / "dev-change.md").read_text(encoding="utf-8")
        p9 = procedure.split("### P9 Acceptance", 1)[1].split("### P10", 1)[0]
        self.assertIn("one question per criterion", p9)
        self.assertIn("Do not use multi-select", p9)
        self.assertIn("without an explicit answer is not accepted", p9)
        p10 = procedure.split("### P10 Prepare commit", 1)[1]
        self.assertIn("no `OPEN-NNN` is still open", p10)
        for path in (ROOT / "runtime" / "procedures" / "dev-change.md", ROOT / "agents" / "flowkit-verifier_agent.md"):
            self.assertIn("SELF-REVIEW", path.read_text(encoding="utf-8"), path.name)
        self.assertLess(procedure.index("git switch -c <branch>"), procedure.index("### P6 Tests"))


class TestEvalRunner(unittest.TestCase):

    def test_trigger_set_has_positive_and_negative_cases(self):
        data = yaml.safe_load((ROOT / "tests" / "evals" / "triggers.yaml").read_text(encoding="utf-8"))["skills"]
        skills = {p.name for p in (ROOT / "skills").iterdir() if p.is_dir() and not p.name.startswith("_")}
        self.assertEqual(set(data), skills)
        for groups in data.values():
            self.assertEqual(len(groups["should_trigger"]) + len(groups["should_not_trigger"]), 10)
            self.assertGreaterEqual(len(groups["should_not_trigger"]), 3)

    def test_runner_never_loads_mcp_servers(self):
        argv = run_evals.command("x", "sonnet")
        self.assertIn("--strict-mcp-config", argv)
        self.assertIn('{"mcpServers":{}}', argv)

    def test_stream_parser_reads_skills_answer_and_tokens(self):
        events = [
            json.dumps({"message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "flowkit:flowkit-client-meeting-recap"}}]}}),
            json.dumps({"type": "result", "result": "OK", "usage": {"input_tokens": 10, "output_tokens": 5}}),
        ]
        parsed = run_evals.parse_events(events)
        self.assertEqual(parsed["skills"], ["flowkit-client-meeting-recap"])
        self.assertEqual(parsed["answer"], "OK")
        self.assertEqual(parsed["usage"], {"input_tokens": 10, "output_tokens": 5})
        self.assertFalse(parsed["api_error"])

    def test_api_error_is_infrastructure_not_quality(self):
        event = json.dumps({"type": "result", "is_error": True, "result": "Credit balance is too low"})
        original = run_evals.run_process
        self.addCleanup(setattr, run_evals, "run_process", original)
        run_evals.run_process = lambda argv, cwd, timeout: ("OK", event, "")
        outcome = run_evals.execute("x", "sonnet", baseline=False, dry_run=False)
        self.assertEqual(outcome["status"], "ERROR")
        self.assertIn("Credit balance is too low", outcome["error"])


if __name__ == "__main__":
    unittest.main()


class TestEnvSetup(unittest.TestCase):
    """env-setup: plan bez sieci, instalacja tylko z identyfikatorem zatwierdzonego planu."""

    def setUp(self):
        from unittest import mock

        self.mock = mock
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        (self.base / ".git").mkdir()
        self.previous = os.getcwd()
        os.chdir(self.base)
        self.addCleanup(os.chdir, self.previous)
        clean = {k: v for k, v in os.environ.items() if k not in ("FLOWKIT_PYTHON", "VIRTUAL_ENV", "CONDA_PREFIX",
                                                                   "FLOWKIT_READONLY")}
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def plan(self, *args):
        options, problem = fx.env_setup_options(list(args))
        self.assertIsNone(problem)
        return fx.env_setup_plan(options)

    def fake_run(self, calls, fail_on=None):
        def run(command, **kwargs):
            calls.append(command)
            if command[1:3] == ["-m", "venv"]:  # udaje utworzenie środowiska
                root = Path(command[3])
                bin_dir = root / ("Scripts" if os.name == "nt" else "bin")
                bin_dir.mkdir(parents=True)
                (bin_dir / ("python.exe" if os.name == "nt" else "python")).write_text("", encoding="utf-8")
                (root / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
            code = 1 if fail_on and fail_on in " ".join(command) else 0
            return subprocess.CompletedProcess(command, code, stdout=b"ok\n")
        return run

    def test_plan_creates_venv_and_installs_project_requirements_without_running(self):
        (self.base / "requirements.txt").write_text("requests\n", encoding="utf-8")
        (self.base / "requirements-dev.txt").write_text("pytest\n", encoding="utf-8")
        steps, notes = self.plan("--project")
        self.assertEqual(steps[0][1][1:3], ["-m", "venv"])
        self.assertEqual(steps[1][1][-6:], ["pip", "install", "-r", "requirements.txt", "-r", "requirements-dev.txt"])
        self.assertTrue(any(".git/info/exclude" in n for n in notes))
        with self.mock.patch.object(fx.subprocess, "run") as run, \
                self.mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            self.assertEqual(fx.env_setup(["--project"]), 0)
        run.assert_not_called()
        self.assertFalse((self.base / ".venv").exists())
        self.assertIn(f"--confirm {fx.env_plan_id(steps)}", out.getvalue())

    def test_pyproject_with_dev_extra_is_installed_in_editable_mode(self):
        (self.base / "pyproject.toml").write_text(
            '[project]\nname = "demo"\nversion = "0.1"\n[project.optional-dependencies]\ndev = ["pytest"]\n',
            encoding="utf-8")
        steps, _ = self.plan("--project")
        self.assertEqual(steps[1][1][-2:], ["-e", ".[dev]"])

    def test_existing_venv_is_reused(self):
        root = self.base / "venv"
        bin_dir = root / ("Scripts" if os.name == "nt" else "bin")
        bin_dir.mkdir(parents=True)
        (bin_dir / ("python.exe" if os.name == "nt" else "python")).write_text("", encoding="utf-8")
        (root / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
        (self.base / "requirements.txt").write_text("requests\n", encoding="utf-8")
        steps, notes = self.plan("--project")
        self.assertEqual(len(steps), 1)
        self.assertTrue(steps[0][1][0].startswith(str(root)))
        self.assertTrue(any("już jest" in n for n in notes))

    def test_confirmed_plan_runs_in_order_and_excludes_venv_from_git(self):
        (self.base / "requirements.txt").write_text("requests\n", encoding="utf-8")
        steps, _ = self.plan("--project", "--flowkit", "pii")
        calls = []
        with self.mock.patch.object(fx.subprocess, "run", self.fake_run(calls)), \
                self.mock.patch("sys.stdout", new_callable=__import__("io").StringIO):
            code = fx.env_setup(["--project", "--flowkit", "pii", "--confirm", fx.env_plan_id(steps)])
        self.assertEqual(code, 0)
        self.assertEqual([c for _, c in steps], calls)
        self.assertEqual(calls[-1][-3:-1] if calls[-1][-1] == "--user" else calls[-1][-2:],
                         ["download", fx.SPACY_MODEL])
        self.assertIn("/.venv/", (self.base / ".git" / "info" / "exclude").read_text(encoding="utf-8"))

    def test_wrong_plan_id_and_failed_step_stop_the_installation(self):
        (self.base / "requirements.txt").write_text("requests\n", encoding="utf-8")
        calls = []
        with self.mock.patch.object(fx.subprocess, "run", self.fake_run(calls)), \
                self.mock.patch("sys.stdout", new_callable=__import__("io").StringIO):
            self.assertEqual(fx.env_setup(["--project", "--confirm", "0000000000"]), 2)
        self.assertEqual(calls, [])
        steps, _ = self.plan("--project", "--flowkit", "docs")
        with self.mock.patch.object(fx.subprocess, "run", self.fake_run(calls, fail_on="requirements.txt")), \
                self.mock.patch("sys.stdout", new_callable=__import__("io").StringIO):
            code = fx.env_setup(["--project", "--flowkit", "docs", "--confirm", fx.env_plan_id(steps)])
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 2, "po błędzie instalacji projektu biblioteki FlowKit nie są instalowane")

    def test_options_roles_and_readonly(self):
        self.assertIsNone(fx.check("orchestrator", ["env-setup", "--project", "--flowkit", "all"]))
        self.assertIsNotNone(fx.check("orchestrator", ["env-setup", "--dir", "../x"]))
        self.assertIn("--dir", fx.check("orchestrator", ["env-setup", "--dir", "a/b"]))
        self.assertIn("--flowkit", fx.check("orchestrator", ["env-setup", "--flowkit", "everything"]))
        self.assertIn("nieznana opcja", fx.check("orchestrator", ["env-setup", "--index-url", "x"]))
        for role in ("verifier", "implementer", "analyzer"):
            self.assertIsNotNone(fx.check(role, ["env-setup"]), role)
        os.environ["FLOWKIT_READONLY"] = "1"
        self.assertIsNone(fx.check("orchestrator", ["env-setup", "--project"]))
        self.assertIn("tylko do odczytu", fx.check("orchestrator", ["env-setup", "--project", "--confirm", "abc"]))

    def test_flowkit_requirement_groups_exist(self):
        for group in ("docs", "pii"):
            text = (fx.REQUIREMENTS_DIR / f"{group}.txt").read_text(encoding="utf-8")
            self.assertTrue([line for line in text.splitlines() if line and not line.startswith("#")], group)
