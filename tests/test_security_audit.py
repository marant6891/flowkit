"""Testy skilla flowkit-devops-security-audit: zestawienie wersji i polecenia audytu w executorze.
Uruchom: python -m unittest tests/test_security_audit.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "flowkit-devops-security-audit"
FIXTURE = ROOT / "tests" / "fixtures" / "security-audit-repo"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "runtime"))

import flowkit_exec as fx  # noqa: E402
import inventory_versions as iv  # noqa: E402


def by_name(deps, name):
    return next(d for d in deps if d.name == name)


class TestInventory(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.inv = iv.collect(FIXTURE)

    def test_finds_all_manifest_types(self):
        for path in ("web/package.json", "web/package-lock.json", "api/requirements.txt", "api/pyproject.toml",
                     "api/poetry.lock", "api/Dockerfile", "svc/Svc.csproj", "svc/go.mod",
                     ".github/workflows/ci.yml", "infra/main.tf", "charts/app/Chart.yaml", "web/.nvmrc"):
            self.assertIn(path, self.inv.manifests)
        self.assertEqual(self.inv.warnings, [])

    def test_npm_direct_and_locked_versions(self):
        express = by_name(self.inv.deps, "express")
        self.assertEqual((express.spec, express.locked, express.scope), ("^4.18.2", "4.18.2", "prod"))
        self.assertEqual(by_name(self.inv.deps, "jest").scope, "dev")
        self.assertEqual(by_name(self.inv.deps, "jest").locked, "29.7.0")

    def test_python_requirements_pyproject_and_poetry_lock(self):
        self.assertEqual(by_name(self.inv.deps, "django").locked, "3.2.10")
        self.assertEqual(by_name(self.inv.deps, "pyyaml").spec, "==5.3.1")  # extras i marker pominięte
        self.assertEqual(by_name(self.inv.deps, "requests").locked, "")  # zakres bez pliku lock
        self.assertEqual(by_name(self.inv.deps, "flask").locked, "2.0.1")  # z poetry.lock
        self.assertEqual(by_name(self.inv.deps, "pytest").scope, "group:dev")

    def test_dotnet_go_and_runtimes(self):
        self.assertEqual(by_name(self.inv.deps, "Serilog").spec, "2.10.0")  # wersja w elemencie potomnym
        self.assertEqual(by_name(self.inv.deps, "golang.org/x/net").scope, "indirect")
        runtimes = {(r.name, r.version) for r in self.inv.runtimes}
        for expected in (("dotnet", "net6.0"), ("go", "1.20"), ("node", "20.11.1"), ("node", ">=18"),
                         ("python", ">=3.9")):
            self.assertIn(expected, runtimes)

    def test_images_skip_stages_and_flag_missing_tags(self):
        images = {i.name: i for i in self.inv.images}
        self.assertNotIn("base", images)  # etap wieloetapowego Dockerfile
        self.assertEqual(images["python:3.9-slim"].version, "3.9-slim")
        self.assertEqual(images["node"].note, "bez tagu (latest)")
        self.assertTrue(any(i.note == "przypięty digest" for i in self.inv.images))

    def test_ci_actions_pinning_and_runtime(self):
        actions = {i.name: i for i in self.inv.ci if i.kind == "akcja"}
        self.assertEqual(actions["some-org/deploy-action"].note, "tag lub gałąź: zalecany SHA")
        self.assertEqual(actions["other/scan"].note, "przypięty SHA")
        self.assertIn(("node", "18"), {(i.name, i.version) for i in self.inv.ci if i.kind == "runtime CI"})
        self.assertTrue(all(":" in i.source for i in self.inv.ci))  # źródło z numerem wiersza

    def test_terraform_and_helm(self):
        iac = {(i.kind, i.name): i.version for i in self.inv.iac}
        self.assertEqual(iac[("provider", "hashicorp/aws")], "~> 4.0")
        self.assertEqual(iac[("moduł", "terraform-aws-modules/vpc/aws")], "3.14.0")
        self.assertEqual(iac[("terraform", "terraform")], ">= 1.3")
        self.assertEqual(iac[("helm dependency", "redis")], "17.0.0")

    def test_summary_counts_transitive_from_lock(self):
        rows = {r[0]: r for r in iv.ecosystem_rows(self.inv)}
        self.assertEqual(rows["npm"][3], "2")  # body-parser i qs
        self.assertEqual(rows["nuget"][3], "brak pliku lock")
        self.assertEqual(rows["go"][3], "1")

    def test_cli_sections_paging_and_json(self):
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(iv.main([str(FIXTURE), "--section", "deps", "--limit", "2"]), 0)
        self.assertIn("Dalej: --offset 2", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            iv.main([str(FIXTURE), "--format", "json"])
        self.assertIn("deps", json.loads(out.getvalue()))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(iv.main([str(FIXTURE / "brak")]), 2)

    def test_skips_dependency_dirs_secrets_and_sensitive_zone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("node_modules/x", "dane-wrazliwe", ".venv/lib"):
                (root / folder).mkdir(parents=True)
                (root / folder / "package.json").write_text('{"dependencies": {"ukryty": "1.0.0"}}', encoding="utf-8")
            (root / ".env").write_text("TOKEN=abc", encoding="utf-8")
            (root / "package.json").write_text('{"dependencies": {"jawny": "1.0.0"}}', encoding="utf-8")
            inv = iv.collect(root)
        self.assertEqual([d.name for d in inv.deps], ["jawny"])
        self.assertEqual(inv.manifests, ["package.json"])

    def test_broken_manifest_becomes_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "package.json").write_text("{zepsuty", encoding="utf-8")
            inv = iv.collect(Path(tmp))
        self.assertTrue(inv.warnings and "package.json" in inv.warnings[0])


class TestExecutorAuditCommands(unittest.TestCase):

    def test_tool_versions_only_in_exact_form(self):
        for cmd in (["python", "--version"], ["node", "--version"], ["dotnet", "--list-sdks"], ["java", "-version"],
                    ["kubectl", "version", "--client"]):
            self.assertIsNone(fx.check("orchestrator", cmd), cmd)
        for cmd in (["python", "--version", "skrypt.py"], ["node", "--version", "-e", "1"],
                    ["java", "-version", "-jar", "x.jar"]):
            self.assertIsNotNone(fx.check("orchestrator", cmd), cmd)
        self.assertIsNone(fx.check("diagnostics", ["docker", "version", "--format", "json"]))  # jak dotąd

    def test_dependency_audit_is_read_only(self):
        allowed = (["npm", "audit", "--json"], ["npm", "outdated"], ["pip-audit", "-f", "json"],
                   ["pip-audit", "-r", "requirements.txt", "--disable-pip", "--no-deps"],
                   ["dotnet", "list", "package", "--vulnerable", "--include-transitive"],
                   ["osv-scanner", "scan", "source", "-r", "."], ["trivy", "fs", "--scanners", "vuln", "."],
                   ["govulncheck", "./..."], ["composer", "audit"])
        for cmd in allowed:
            self.assertIsNone(fx.check("orchestrator", cmd), cmd)
        rejected = (["npm", "audit", "fix"], ["pnpm", "audit", "--fix"], ["osv-scanner", "fix"],
                    ["trivy", "fs", "-o", "raport.json", "."], ["osv-scanner", "--output=x.json", "."],
                    ["pip-audit", "-r", "requirements.txt"], ["pip-audit", "--fix"], ["pip-audit", "."],
                    ["dotnet", "list", "package"], ["trivy", "image", "nginx"], ["npm", "install"])
        for cmd in rejected:
            self.assertIsNotNone(fx.check("orchestrator", cmd), cmd)

    def test_dotnet_list_with_project_path(self):
        project = "tests/fixtures/security-audit-repo/svc/Svc.csproj"
        self.assertIsNone(fx.check("analyzer", ["dotnet", "list", project, "package", "--vulnerable"]))

    def test_roles_with_audit_commands(self):
        for role in ("orchestrator", "analyzer", "verifier"):
            self.assertIsNone(fx.check(role, ["npm", "audit", "--json"]), role)
        for role in ("implementer", "analyst", "validator"):
            self.assertIsNotNone(fx.check(role, ["npm", "audit", "--json"]), role)

    def test_inventory_script_is_whitelisted_read_only(self):
        script = "skills/flowkit-devops-security-audit/scripts/inventory_versions.py"
        self.assertIn("inventory_versions.py", fx.READONLY_SKILL_SCRIPTS["flowkit-devops-security-audit"])
        for role in ("orchestrator", "verifier"):
            self.assertIsNone(fx.check(role, ["python", script, "tests/fixtures/security-audit-repo"]), role)


class TestSkillWiring(unittest.TestCase):

    def test_orchestrator_routes_quick_security_audit(self):
        text = (ROOT / "agents" / "flowkit-orchestrator_agent.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(text.count("flowkit-devops-security-audit"), 2)

    def test_skill_forbids_guessing_cves_and_installing(self):
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for phrase in ("NOT_RUN", "z pamięci", "inventory_versions.py", "plain-language.md", "FLOWKIT_EXTRA_PATHS"):
            self.assertIn(phrase, body)


if __name__ == "__main__":
    unittest.main()
