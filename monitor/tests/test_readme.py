"""T14 (S7): README con el bloque de hooks para pegar en settings.json."""
import json
import re
import unittest
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
EVENTOS = ["SubagentStart", "SubagentStop", "PreToolUse", "PostToolUse",
           "PermissionRequest", "Notification", "Stop", "UserPromptSubmit"]


def _bloque_hooks():
    texto = README.read_text(encoding="utf-8")
    for b in re.findall(r"```json\s*\n(.*?)```", texto, re.S):
        d = json.loads(b)  # un bloque json invalido debe fallar
        if "hooks" in d:
            return d["hooks"]
    return None


def _comandos(entradas):
    return [h.get("command", "") for e in entradas for h in e.get("hooks", [])]


class TestReadme(unittest.TestCase):
    def test_s7_readme_existe(self):
        self.assertTrue(README.is_file())

    def test_s7_bloque_json_valido_con_todos_los_eventos(self):
        hooks = _bloque_hooks()
        self.assertIsNotNone(hooks, "no hay bloque json con clave 'hooks'")
        for ev in EVENTOS:
            self.assertIn(ev, hooks)
            self.assertTrue(any("monitor/hook.py" in c for c in _comandos(hooks[ev])), ev)
            for c in _comandos(hooks[ev]):  # review hallazgo 1/6: ruta absoluta
                self.assertIn("$CLAUDE_PROJECT_DIR", c, ev)

    def test_s7_convive_con_guard(self):
        pre = _bloque_hooks()["PreToolUse"]
        self.assertTrue(any("guard.py" in c for c in _comandos(pre)))
        guard = [e for e in pre if any("guard.py" in h.get("command", "") for h in e["hooks"])]
        self.assertEqual(guard[0].get("matcher"), "Write|Edit|MultiEdit|NotebookEdit|Bash")

    def test_s7_orden_de_arranque(self):
        self.assertIn("python3 monitor/server.py", README.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
