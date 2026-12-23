"""Testy diagnozy FlowKit (doctor) i pliku zgód.
Uruchom: python -m unittest tests/test_doctor.py
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
sys.path.insert(0, str(RUNTIME))
sys.path.insert(0, str(ROOT / "scripts"))

import build_agents  # noqa: E402
import flowkit_doctor as doctor  # noqa: E402
import flowkit_exec as fx  # noqa: E402
import guard_bash as guard  # noqa: E402

DOCTOR = str(RUNTIME / "flowkit_doctor.py")


class TempHome(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.allow = self.dir / ".flowkit" / "allow.json"
        patcher = mock.patch.dict(os.environ, {fx.ALLOW_FILE_ENV: str(self.allow),
                                               fx.AUDIT_FILE_ENV: str(self.dir / ".flowkit" / "audit.log")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_allow(self, text):
        self.allow.parent.mkdir(parents=True, exist_ok=True)
        self.allow.write_text(text, encoding="utf-8")

    def statuses(self, checks):
        return [(c.status, c.detail) for c in checks]


class TestAllowFile(TempHome):

    def test_missing_file_is_optional_and_points_to_init(self):
        (check,) = doctor.inspect_allow_file(self.allow)
        self.assertEqual(check.status, doctor.INFO)
        self.assertIn("init", check.fix)

    def test_broken_json_reports_line_and_disables_all_rules(self):
        self.write_allow('{\n  "commands": {\n    "*": ["make lint",]\n  }\n}\n')
        (check,) = doctor.inspect_allow_file(self.allow)
        self.assertEqual(check.status, doctor.ERROR)
        self.assertIn("linii 3", check.detail)
        allowed, ignored = fx.user_allowed("orchestrator")
        self.assertEqual((allowed, len(ignored)), ([], 1))

    def test_roles_outside_commands_object_are_an_error(self):
        self.write_allow('{"orchestrator": ["dotnet build"]}')
        errors = [c for c in doctor.inspect_allow_file(self.allow) if c.status == doctor.ERROR]
        self.assertEqual(len(errors), 1)
        self.assertIn("commands", errors[0].detail)
        self.assertEqual(fx.user_allowed("orchestrator"), ([], []))

    def test_pii_key_alone_is_valid_and_shown(self):
        self.write_allow('{"pii": "disabled"}')
        checks = doctor.inspect_allow_file(self.allow)
        self.assertEqual([c.status for c in checks if c.status in (doctor.ERROR, doctor.WARN)], [])
        self.assertIn("pii: disabled", checks[0].detail)
        self.assertEqual(fx.user_allowed("orchestrator"), ([], []))

    def test_unknown_pii_value_warns_and_falls_back_to_strict(self):
        self.write_allow('{"commands": {}, "pii": "maybe"}')
        warnings = [c for c in doctor.inspect_allow_file(self.allow) if c.status == doctor.WARN]
        self.assertEqual(len(warnings), 1)
        self.assertIn("strict", warnings[0].detail)
        self.assertEqual(doctor.pii_guard.mode(), "strict")

    def test_pii_mode_from_allow_file_is_reported_with_source(self):
        self.write_allow('{"pii": "disabled"}')
        with mock.patch.dict(os.environ, {doctor.pii_guard.MODE_ENV: ""}):
            (check,) = doctor.check_pii(self.dir)
        self.assertIn("disabled", check.detail)
        self.assertIn("allow.json", check.detail)
        self.assertIn('"pii": "strict"', check.fix)

    def test_unknown_role_ignored_entries_and_active_rules(self):
        self.write_allow(json.dumps({"commands": {
            "*": ["make lint"], "orchestator": ["dotnet build"], "validator": ["bash", "checkov -d"],
            "analyst": "pytest"}}))
        checks = doctor.inspect_allow_file(self.allow)
        first = checks[0]
        self.assertEqual(first.status, doctor.OK)
        self.assertIn("*: make lint", first.detail)
        self.assertIn("validator: checkov -d", first.detail)
        details = " | ".join(c.detail for c in checks)
        self.assertIn('nieznana rola "orchestator"', details)
        self.assertIn('chodziło o "orchestrator"', details)
        self.assertIn('pominięto wpis "bash"', details)
        self.assertIn('"analyst" musi być listą', details)

    @unittest.skipIf(os.name == "nt", "uprawnienia POSIX")
    def test_group_writable_file_is_an_error(self):
        self.write_allow('{"commands": {}}')
        self.allow.chmod(0o664)
        self.assertIn(doctor.ERROR, [c.status for c in doctor.inspect_allow_file(self.allow)])


class TestAgentContext(TempHome):
    TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"

    def make(self, name: str, text: str) -> Path:
        path = self.dir / "agent-context" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_directory_is_info(self):
        (check,) = doctor.check_agent_context(self.dir)
        self.assertEqual(check.status, doctor.INFO)

    def test_secret_reported_by_file_and_line_without_value(self):
        self.make("AGENT_CONTEXT_20261217_101500_a93f.md", f"# Zadanie\nlog: token {self.TOKEN}\n")
        self.make("scripts/check.py", 'API_KEY = "abc123def456"\nprint(1)\n')
        self.make("PROJECT_MEMORY.md", "- PAT-001 · konfiguracja w env, password: [UKRYTO]\n")
        checks = doctor.check_agent_context(self.dir)
        (secret,) = [c for c in checks if c.name == "Sekrety w agent-context"]
        self.assertEqual(secret.status, doctor.WARN)
        self.assertIn("agent-context/AGENT_CONTEXT_20261217_101500_a93f.md: linie 2 (token GitHub/OpenAI/Slack)",
                      secret.detail)
        self.assertIn("agent-context/scripts/check.py: linie 1 (hasło lub klucz w przypisaniu)", secret.detail)
        self.assertNotIn("PROJECT_MEMORY", secret.detail)
        rendered = json.dumps([doctor.asdict(c) for c in checks])
        self.assertNotIn(self.TOKEN, rendered)
        self.assertNotIn("abc123def456", rendered)

    def test_placeholders_and_session_files_are_not_secrets(self):
        self.make("notes.md", "password: <hasło>\ntoken=${API_TOKEN}\nsecret: ***\napi_key: PII_KLUCZ_001\n")
        self.make(".sessions/sess-1.json", f'{{"context": "{self.TOKEN}"}}')
        (check,) = [c for c in doctor.check_agent_context(self.dir) if c.name == "Sekrety w agent-context"]
        self.assertEqual(check.status, doctor.OK)
        self.assertIn("sprawdzono 1 plików", check.detail)

    def test_git_exclusion_is_checked(self):
        self.make("notes.md", "ok\n")
        subprocess.run(["git", "init", "-q", str(self.dir)], check=True)
        checks = doctor.check_agent_context(self.dir)
        (warning,) = [c for c in checks if c.status == doctor.WARN and "nie jest wykluczony" in c.detail]
        self.assertIn("„agent-context/”", warning.fix)  # gotowa linia do wklejenia
        self.assertIn(".gitignore", warning.fix)
        (self.dir / ".git" / "info" / "exclude").write_text("agent-context/\n", encoding="utf-8")
        checks = doctor.check_agent_context(self.dir)
        self.assertFalse(any("nie jest wykluczony" in c.detail for c in checks))

    def test_labels_match_secret_patterns(self):
        self.assertEqual(len(doctor.SECRET_LABELS), len(fx.SECRET_PATTERNS))


class TestInit(TempHome):

    def test_init_creates_empty_file_with_every_role_and_never_overwrites(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(doctor.init_allow_file(self.allow), 0)
        self.assertIn("Utworzono pusty plik zgód", out.getvalue())
        data = json.loads(self.allow.read_text(encoding="utf-8"))
        self.assertEqual(set(data["commands"]), {"*", *fx.ROLE_COMMANDS})
        self.assertTrue(all(value == [] for value in data["commands"].values()))
        self.assertEqual(data["pii"], "strict")
        self.assertEqual(fx.user_allowed("orchestrator"), ([], []))
        if os.name != "nt":
            self.assertEqual(self.allow.stat().st_mode & 0o777, 0o600)

        self.write_allow('{"commands": {"*": ["make lint"]}}')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(doctor.init_allow_file(self.allow), 0)
        self.assertIn("już istnieje", out.getvalue())
        self.assertIn("make lint", self.allow.read_text(encoding="utf-8"))

    def test_agents_cannot_run_init(self):
        for prefixes in fx.ROLE_COMMANDS.values():
            self.assertFalse(any("init" in p or "flowkit_doctor" in p for p in prefixes))
        self.assertIsNotNone(fx.check("orchestrator", ["python", DOCTOR, "init"]))
        self.assertIsNotNone(guard.problem_with(f'python "{DOCTOR}" init', "orchestrator"))


class TestDoctorReport(TempHome):

    def run_doctor(self, *args):
        return subprocess.run([sys.executable, DOCTOR, *args], capture_output=True, text=True, encoding="utf-8",
                              env=os.environ.copy(), check=False)

    def test_broken_allow_file_fails_with_exit_code_1(self):
        self.write_allow("{nie json")
        result = self.run_doctor()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("BŁĄD", result.stdout)
        self.assertIn("Podsumowanie: błędy", result.stdout)

    def test_json_output_has_sections_and_fixes(self):
        result = self.run_doctor("--json", "--role", "analyst")
        data = json.loads(result.stdout)
        self.assertEqual(data["version"], fx.VERSION)
        sections = {c["section"] for c in data["checks"]}
        self.assertEqual(sections, {"Instalacja", "Bezpieczeństwo", "Konfiguracja", "Środowisko projektu", "Narzędzia"})
        allow = next(c for c in data["checks"] if c["name"] == "Plik zgód")
        self.assertIn("init", allow["fix"])
        self.assertTrue(any(c["name"] == "Zgody dla roli analyst" for c in data["checks"]))

    def test_bad_usage_returns_2(self):
        self.assertEqual(self.run_doctor("--role", "nieznana").returncode, 2)

    def test_executor_doctor_uses_new_report(self):
        result = subprocess.run([sys.executable, str(RUNTIME / "flowkit_exec.py"), "--role", "analyst", "--", "doctor"],
                                capture_output=True, text=True, encoding="utf-8", env=os.environ.copy(), check=False)
        self.assertIn(f"FlowKit doctor {fx.VERSION} (rola: analyst)", result.stdout)
        self.assertIn("== Bezpieczeństwo ==", result.stdout)

    def test_missing_extra_path_is_reported(self):
        with mock.patch.dict(os.environ, {fx.EXTRA_PATHS_ENV: str(self.dir / "nie-ma")}):
            checks = doctor.check_configuration()
        self.assertIn(doctor.WARN, [c.status for c in checks])

    def test_stale_agents_and_legacy_agents_are_reported(self):
        agents = self.dir / "agents"
        agents.mkdir()
        (agents / "flowkit-analyst.md").write_text("---\n---\n<!-- FlowKit 1.0.0 · Plik -->\n", encoding="utf-8")
        (agents / "agent-3x3.md").write_text("stary", encoding="utf-8")
        with mock.patch.object(doctor, "agent_dirs", return_value=[agents]):
            checks = doctor.check_installation()
        names = {(c.name, c.status) for c in checks}
        self.assertIn(("Agenci", doctor.WARN), names)
        self.assertIn(("Starzy agenci", doctor.WARN), names)

    def test_python_missing_for_hooks_is_an_error(self):
        with mock.patch.object(doctor, "hook_python", return_value=(None, None)):
            checks = doctor.check_installation()
        self.assertIn(("Python dla hooków", doctor.ERROR), {(c.name, c.status) for c in checks})


def fake_venv(root, packages):
    """Środowisko wirtualne z samymi metadanymi pakietów (bez Pythona), jak widzi je doctor."""
    site = root / ".venv" / "Lib" / "site-packages"
    for name, version in packages.items():
        info = site / f"{name}-{version}.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8")
    (root / ".venv" / "pyvenv.cfg").write_text("version = 3.12.4\n", encoding="utf-8")
    return fx.PythonEnv(root / ".venv" / "Scripts" / "python.exe", root / ".venv" / "Scripts", root / ".venv", "test")


class TestProjectEnvironment(TempHome):

    def check(self, env):
        with mock.patch.object(fx, "project_python_env", return_value=env):
            return doctor.check_project_environment(self.dir)

    def test_missing_and_mismatched_python_packages(self):
        (self.dir / "requirements.txt").write_text(
            "# komentarz\n-r requirements-base.txt\nnot-installed>=1\nFlask==3.1.0\nrequests>=2.31,<3  # http\n"
            "pywin32==306; sys_platform == 'win32' and python_version >= '3.8'\n"
            "uvloop==0.21; sys_platform != 'win32' and sys_platform != 'cygwin' and sys_platform != 'linux' "
            "and sys_platform != 'darwin'\nextra-only==1.0; extra == 'dev'\n--index-url https://example.org\n",
            encoding="utf-8")
        (self.dir / "requirements-base.txt").write_text("Jinja2~=3.1\n", encoding="utf-8")
        env = fake_venv(self.dir, {"flask": "3.0.3", "Requests": "2.32.3", "jinja2": "3.1.4"})
        checks = self.check(env)
        by_name = {c.name: c for c in checks}
        self.assertEqual(by_name["Biblioteki Pythona"].status, doctor.WARN)
        missing = by_name["Biblioteki Pythona"]
        self.assertIn("not-installed", missing.detail)
        self.assertIn("pywin32", missing.detail) if sys.platform == "win32" else self.assertNotIn("pywin32", missing.detail)
        self.assertNotIn("uvloop", missing.detail)
        self.assertIn("env-setup --project", missing.fix)
        self.assertIn("Flask 3.0.3 (wymagane ==3.1.0", by_name["Wersje bibliotek Pythona"].detail)
        self.assertNotIn("requests", by_name["Wersje bibliotek Pythona"].detail.lower())
        self.assertTrue(any("pominięto 1" in c.detail for c in checks))

    def test_complete_environment_from_pyproject(self):
        (self.dir / "pyproject.toml").write_text(
            '[project]\nname = "x"\ndependencies = ["fastapi>=0.115", "pydantic[email]==2.*"]\n'
            '[project.optional-dependencies]\ndev = ["pytest>=8"]\ndocs = ["sphinx"]\n', encoding="utf-8")
        env = fake_venv(self.dir, {"fastapi": "0.120.1", "pydantic": "2.9.0", "pytest": "9.0.1"})
        checks = self.check(env)
        self.assertEqual([(c.status, c.name) for c in checks], [(doctor.OK, "Biblioteki Pythona")])
        self.assertIn("wszystkie 3", checks[0].detail)

    def test_node_modules_missing_or_out_of_range(self):
        (self.dir / "package.json").write_text(json.dumps({
            "dependencies": {"react": "^18.2.0", "lodash": "4.17.21", "left-pad": "~1.3.0"},
            "devDependencies": {"vite": "^5.0.0", "local": "file:../local"}}), encoding="utf-8")
        self.assertIn("brak katalogu node_modules", self.check(None)[0].detail)
        for name, version in (("react", "18.3.1"), ("lodash", "4.17.20"), ("left-pad", "1.4.0")):
            (self.dir / "node_modules" / name).mkdir(parents=True)
            (self.dir / "node_modules" / name / "package.json").write_text(json.dumps({"version": version}),
                                                                         encoding="utf-8")
        checks = {c.name: c for c in self.check(None)}
        self.assertIn("vite", checks["Biblioteki Node.js"].detail)
        wrong = checks["Wersje bibliotek Node.js"].detail
        self.assertIn("lodash 4.17.20", wrong)
        self.assertIn("left-pad 1.4.0", wrong)
        self.assertNotIn("react", wrong)

    def test_version_helpers(self):
        self.assertTrue(doctor.satisfies("2.0.0", ">=2,<3"))
        self.assertFalse(doctor.satisfies("3.0", ">=2,<3"))
        self.assertTrue(doctor.satisfies("1.4.2", "~=1.4.0"))
        self.assertFalse(doctor.satisfies("1.5.0", "~=1.4.0"))
        self.assertFalse(doctor.satisfies("2.0rc1", ">=2.0"))
        self.assertIsNone(doctor.satisfies("abc", ">=1"))
        self.assertFalse(doctor.node_satisfies("0.3.0", "^0.2.3"))
        self.assertIsNone(doctor.node_satisfies("1.0.0", ">=1 <2 || 3"))

    def test_no_manifest_is_only_info(self):
        checks = self.check(None)
        self.assertEqual([c.status for c in checks], [doctor.INFO])

    def test_flowkit_libraries_follow_requirements_file(self):
        with mock.patch.object(doctor, "flowkit_library", return_value=None), \
                mock.patch.object(doctor.shutil, "which", return_value=None):
            checks = doctor.check_tools()
        names = {c.name: c for c in checks}
        for name in ("python-docx", "PyYAML", "pypdf", "Pillow"):
            self.assertEqual(names[name].status, doctor.WARN, name)
        self.assertIn("env-setup --flowkit docs", names["Biblioteki FlowKit"].fix)


class TestRolesMatchAgentInstructions(unittest.TestCase):

    def test_verifier_reads_documents_and_runs_only_readonly_checks(self):
        self.assertIsNone(fx.check("verifier", ["read-document", "dokument.docx", "--outline"]))
        script = "skills/flowkit-client-pt-prd-writer/scripts/{}"
        for name in ("check_client_version.py", "check_status_labels.py", "validate_diagram.py"):
            self.assertIsNone(fx.check("verifier", ["python", script.format(name), "a.docx"]), name)
        for name in ("insert_diagrams.py", "generate_diagram.py", "export_diagram.py"):
            self.assertIsNotNone(fx.check("verifier", ["python", script.format(name), "a.docx"]), name)
        self.assertIsNotNone(fx.check("verifier", ["md-to-docx", "a.md", "b.docx"]))

    def test_builtin_commands_named_in_agent_instructions_are_allowed_for_its_role(self):
        for agent, role in build_agents.EXEC_ROLES.items():
            text = (ROOT / "agents" / f"{agent}_agent.md").read_text(encoding="utf-8")
            for command in fx.BUILTINS:
                if re.search(rf"`{re.escape(command)}\b", text):
                    self.assertIn(command, fx.ROLE_COMMANDS[role], f"{agent} uses {command}")

    def test_rejection_hints_never_suggest_per_file_or_builtin_allow_rules(self):
        builtin = fx.check("validator", ["read-document", "dokument.docx"])
        self.assertIn("nie dopisuj go do pliku zgód", builtin)
        self.assertNotIn('dopisz "read-document', builtin)
        tool = fx.check("orchestrator", ["mvn", "src/app.java"])
        self.assertIn('dopisz "mvn"', tool)
        self.assertIn('dopisz "dotnet build"', fx.check("orchestrator", ["dotnet", "build", "x.sln"]))


class TestInstalledAgents(TempHome):

    def home(self):
        return mock.patch.object(Path, "home", return_value=self.dir)

    def test_orchestrator_without_question_tool_is_an_error(self):
        agents = self.dir / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "flowkit-orchestrator.md").write_text(
            f"---\nname: flowkit-orchestrator\ntools:\n- Read\n- Agent\n---\n<!-- FlowKit {fx.VERSION} · x -->\n",
            encoding="utf-8")
        with mock.patch.object(doctor, "agent_dirs", return_value=[agents]), self.home():
            checks = doctor.check_agents()
        error = next(c for c in checks if c.name == "Okno pytań")
        self.assertEqual(error.status, doctor.ERROR)
        self.assertIn("-AgentName all" if os.name == "nt" else "agent all", error.fix)

    def test_current_generated_agents_are_not_reported_as_stale(self):
        for platform in ("claude", "vscode"):
            directory = build_agents.target("flowkit-orchestrator", platform).parent
            with mock.patch.object(doctor, "agent_dirs", return_value=[directory]), self.home():
                checks = doctor.check_agents()
            self.assertEqual([c.detail for c in checks if c.name == "Agenci" and c.status == doctor.WARN], [], platform)

    def test_stale_vscode_agents_hint_names_the_agent_directory(self):
        agents = self.dir / "projekt" / ".github" / "agents"
        agents.mkdir(parents=True)
        (agents / "flowkit-analyst.agent.md").write_text("---\ntools:\n- read\n---\n<!-- FlowKit 1.7.0 · x -->\n",
                                                          encoding="utf-8")
        with mock.patch.object(doctor, "agent_dirs", return_value=[agents]), self.home():
            checks = doctor.check_agents()
        stale = next(c for c in checks if c.fix and "vscode" in c.fix)
        self.assertIn("1.7.0", stale.detail)
        if os.name == "nt":
            self.assertIn(f'-AgentTargetPath "{agents}"', stale.fix)
        else:
            self.assertIn(str(agents.parent.parent), stale.fix)

    def test_stale_installer_runtime_and_double_install_are_reported(self):
        runtime = self.dir / ".claude" / "flowkit" / "runtime"
        runtime.mkdir(parents=True)
        (runtime / "flowkit_exec.py").write_text('"""stary runtime bez wersji"""\n', encoding="utf-8")
        agents = self.dir / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "flowkit-analyst.md").write_text("---\ntools:\n- Read\n---\n", encoding="utf-8")
        plugins = self.dir / ".claude" / "plugins"
        plugins.mkdir(parents=True)
        (plugins / "installed_plugins.json").write_text('{"plugins": {"flowkit@flowkit": []}}', encoding="utf-8")
        with mock.patch.object(doctor, "agent_dirs", return_value=[agents]), self.home():
            checks = doctor.check_agents() + doctor.check_manual_runtime()
        found = {(c.name, c.status) for c in checks}
        self.assertIn(("Runtime instalatora", doctor.WARN), found)
        self.assertIn(("Podwójna instalacja", doctor.WARN), found)
        self.assertIn(("Agenci", doctor.WARN), found)
        stale = next(c for c in checks if c.name == "Agenci")
        self.assertIn("starsza niż 1.8.0", stale.detail)


class TestVersionAndFiles(unittest.TestCase):

    def test_runtime_version_matches_plugin_and_agents(self):
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(fx.VERSION, plugin)
        for name in build_agents.AGENTS:
            for platform in ("claude", "vscode"):
                text = build_agents.target(name, platform).read_text(encoding="utf-8")
                self.assertEqual(doctor.AGENT_MARKER.search(text).group(1), fx.VERSION, name)

    def test_repository_install_kind(self):
        self.assertIn("repozytorium", doctor.install_kind(RUNTIME))

    def test_schema_and_example_match_roles_and_rules(self):
        schema = json.loads((ROOT / "docs" / "allow.schema.json").read_text(encoding="utf-8"))
        roles = schema["properties"]["commands"]["propertyNames"]["enum"]
        self.assertEqual(roles, list(doctor.ROLE_KEYS))
        self.assertEqual(schema["$id"], doctor.SCHEMA_URL)
        self.assertEqual(schema["properties"]["pii"]["enum"], list(doctor.pii_guard.MODES))
        example = json.loads((ROOT / "docs" / "allow.example.json").read_text(encoding="utf-8"))
        self.assertIn(example["pii"], doctor.pii_guard.MODES)
        for role, entries in example["commands"].items():
            self.assertIn(role, roles)
            for entry in entries:
                self.assertIsNone(fx.allow_entry_problem(entry), entry)

    def test_doctor_entry_points_exist(self):
        command = (ROOT / "commands" / "doctor.md").read_text(encoding="utf-8")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/runtime/flowkit_doctor.py", command)
        self.assertIn("Nie uruchamiaj go sam", command)
        prompt = (ROOT / ".github" / "prompts" / "flowkit-doctor.prompt.md").read_text(encoding="utf-8")
        self.assertIn(".github/flowkit/runtime/flowkit_doctor.py", prompt)
        for installer in ("install.sh", "install.ps1"):
            self.assertIn("flowkit_doctor.py", (ROOT / "scripts" / installer).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
