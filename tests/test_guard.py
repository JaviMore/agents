"""Tests del guardia de AgencIA. Ejecutar con: python3 -m unittest discover tests"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "template")


class GuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = os.path.realpath(tempfile.mkdtemp())
        subprocess.run([os.path.join(HERE, "..", "install.sh"), cls.root], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root)

    def run_guard(self, agent, tool, tool_input):
        event = {"agent_type": agent, "tool_name": tool, "tool_input": tool_input, "cwd": self.root}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        p = subprocess.run(["python3", os.path.join(self.root, ".claude/hooks/guard.py")],
                           input=json.dumps(event), capture_output=True, text=True, env=env)
        return p.returncode, p.stderr

    def assertAllowed(self, agent, tool, tool_input):
        code, err = self.run_guard(agent, tool, tool_input)
        self.assertEqual(code, 0, f"{agent} {tool_input} debería pasar: {err}")

    def assertBlocked(self, agent, tool, tool_input):
        code, err = self.run_guard(agent, tool, tool_input)
        self.assertEqual(code, 2, f"{agent} {tool_input} debería bloquearse")
        return err

    def write(self, agent, path, allowed):
        (self.assertAllowed if allowed else self.assertBlocked)(agent, "Write", {"file_path": path, "content": "x"})

    def bash(self, agent, cmd, allowed):
        (self.assertAllowed if allowed else self.assertBlocked)(agent, "Bash", {"command": cmd})

    def test_main_session_unrestricted(self):
        self.write("", "src/app.py", True)
        self.write("", ".claude/settings.json", True)
        self.bash("", "rm -rf build && echo hi", True)

    def test_specker(self):
        self.write("specker", "specs/001-login/spec.md", True)
        self.write("specker", "docs/decisions/0001-db.md", True)
        self.write("specker", "specs/maps/saas.md", True)
        self.write("implementer", "specs/maps/saas.md", False)
        self.write("specker", ".agencia/memory/shared.md", True)
        self.write("specker", ".claude/agent-memory/specker/MEMORY.md", True)
        self.write("specker", ".claude/agent-memory/tester/MEMORY.md", False)
        self.write("specker", "src/app.py", False)
        self.write("specker", "specs/001-login/tasks.md", False)
        self.bash("specker", "ls", False)

    def test_analister(self):
        self.write("analister", "specs/001-login/tasks.md", True)
        self.write("analister", "specs/001-login/spec.md", False)

    def test_tester(self):
        for path in ["tests/test_login.py", "src/auth/login.test.ts", "pkg/auth/login_test.go",
                     "tests/integration.rs", "app/test_models.py", "web/__tests__/a.js"]:
            self.write("tester", path, True)
        self.write("tester", "specs/001-login/test-report.md", True)
        self.write("tester", "src/auth/login.ts", False)
        self.write("tester", "specs/001-login/spec.md", False)
        self.bash("tester", ".agencia/bin/test tests/test_login.py", True)
        self.bash("tester", "./.agencia/bin/lint", True)
        self.bash("tester", "git diff", True)
        self.bash("tester", "pip install pytest", False)

    def test_implementer(self):
        self.write("implementer", "src/auth/login.ts", True)
        self.write("implementer", "app/models.py", True)
        self.write("implementer", "specs/001-login/impl-notes.md", True)
        self.write("implementer", ".claude/agent-memory/implementer/MEMORY.md", True)
        err = self.assertBlocked("implementer", "Edit", {"file_path": os.path.join(self.root, "tests/test_login.py")})
        self.assertIn("DISPUTA_TEST", err)
        err = self.assertBlocked("implementer", "Write", {"file_path": "package.json"})
        self.assertIn("NECESITA_DEPENDENCIA", err)
        for path in ["specs/001-login/spec.md", "pkg/a_test.go", "src/a.spec.ts", ".claude/settings.json",
                     ".claude/hooks/policy.json", ".agencia/config.json", "CLAUDE.md", "Cargo.toml",
                     "../fuera.txt", "/etc/passwd", "src/../tests/x.py"]:
            self.write("implementer", path, False)

    def test_implementer_bash(self):
        self.bash("implementer", ".agencia/bin/test", True)
        self.bash("implementer", "grep -rn 'def login' src", True)
        self.bash("implementer", "find . -name '*.py'", True)
        for cmd in [".agencia/bin/test && rm -rf tests", ".agencia/bin/test; sed -i s/a/b/ tests/x.py",
                    "cat tests/x.py > src/x.py", "echo $(rm -rf /)", "sed -i 's/1/2/' tests/test_x.py",
                    "find . -delete", "git checkout -- tests", "git commit -m x", "npm install lodash",
                    "python3 -c 'open(\"tests/x\",\"w\")'", "git branch -D main"]:
            self.bash("implementer", cmd, False)

    def test_reviewer(self):
        self.write("reviewer", "specs/001-login/review.md", True)
        self.write("reviewer", "src/app.py", False)
        self.bash("reviewer", ".agencia/bin/verify", True)
        self.bash("reviewer", "git diff main...HEAD", True)
        self.bash("reviewer", "git push", False)

    def test_giter(self):
        self.write("giter", ".agencia/state/commit-msg.txt", True)
        self.write("giter", "specs/001-login/pr.md", True)
        self.write("giter", "src/app.py", False)
        for cmd in ["git add src tests specs/001-login", "git commit -F .agencia/state/commit-msg.txt",
                    "git push -u origin feat/001-login", "git checkout -b feat/001-login",
                    "gh pr create --base main --title 'feat: login; parte 1' --body-file specs/001-login/pr.md"]:
            self.bash("giter", cmd, True)
        for cmd in ["git push --force origin feat/x", "git push -f", "git push origin main",
                    "git push origin HEAD:main", "git push origin +feat/x", "git push origin :feat/x",
                    "git commit --amend", "git switch main", "gh pr merge 1", "git reset --hard",
                    "git push --delete origin feat/x", "gh api repos/x/y -X DELETE"]:
            self.bash("giter", cmd, False)

    def test_unknown_agent_unrestricted(self):
        self.write("Explore", "src/app.py", True)


class TestsLockTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        subprocess.run([os.path.join(HERE, "..", "install.sh"), self.root], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        os.makedirs(os.path.join(self.root, "tests"))
        with open(os.path.join(self.root, ".agencia/config.json")) as f:
            config = json.load(f)
        config["test"] = "python3 -m unittest discover -s tests -q"
        with open(os.path.join(self.root, ".agencia/config.json"), "w") as f:
            json.dump(config, f)
        self.test_file = os.path.join(self.root, "tests/test_sum.py")
        with open(self.test_file, "w") as f:
            f.write("import unittest, sys\nsys.path.insert(0, '.')\nfrom calc import add\n"
                    "class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_bin(self, name):
        return subprocess.run([os.path.join(self.root, ".agencia/bin", name)], cwd=self.root,
                              capture_output=True, text=True)

    def test_red_then_green_then_tamper(self):
        self.assertNotEqual(self.run_bin("test").returncode, 0)
        self.assertIn("1 ficheros de test", self.run_bin("snapshot-tests").stdout)
        self.assertIn("TESTS_EN_ROJO", self.run_bin("verify").stdout)
        with open(os.path.join(self.root, "calc.py"), "w") as f:
            f.write("def add(a, b):\n    return a + b\n")
        result = self.run_bin("verify")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("VERIFY: OK", result.stdout)
        with open(self.test_file, "a") as f:
            f.write("# trampa\n")
        result = self.run_bin("verify")
        self.assertIn("TESTS_MODIFICADOS", result.stdout)
        self.assertIn("tests/test_sum.py", result.stdout)


if __name__ == "__main__":
    unittest.main()
