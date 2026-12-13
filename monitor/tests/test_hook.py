"""T2: hook.py anade una linea JSON por evento y no imprime nada (R1.1, R1.4).

Contrato para el implementer:
- La ruta del fichero de eventos se sobreescribe con la variable de entorno
  AGENCIA_MONITOR_EVENTS (ruta completa al .jsonl).
- Campos de cada linea: hora, session_id, hook_event_name, agent_type, agent_id,
  transcript_path, tool_name, resumen (solo los que vengan en el evento, salvo hora).
- SubagentStop guarda ademas last_assistant_message (recortado) y agent_transcript_path.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.abspath(os.path.join(HERE, "..", "hook.py"))
FIX = os.path.join(HERE, "fixtures")


def fixture_text(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


class HookCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.events = os.path.join(self._tmp.name, "estado", "events.jsonl")

    def run_hook(self, stdin):
        env = dict(os.environ, AGENCIA_MONITOR_EVENTS=self.events)
        return subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True,
                              text=True, env=env, cwd=self._tmp.name, timeout=10)

    def lines(self):
        with open(self.events, encoding="utf-8") as f:
            return [json.loads(l) for l in f.read().splitlines()]


class TestHookPreToolUse(HookCase):
    def test_r1_1_una_linea_json_con_los_campos_y_codigo_0(self):
        r = self.run_hook(fixture_text("pretooluse_subagente_explore.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.events, encoding="utf-8") as f:
            raw = f.read()
        self.assertEqual(len(raw.splitlines()), 1)
        d = json.loads(raw)
        self.assertEqual(d["hook_event_name"], "PreToolUse")
        self.assertEqual(d["session_id"], "bc5c62e7-4057-46b5-b3ae-ee503d1e0686")
        self.assertEqual(d["agent_type"], "Explore")
        self.assertEqual(d["agent_id"], "ac10311f45991f8af")
        self.assertTrue(d["transcript_path"].endswith("bc5c62e7-4057-46b5-b3ae-ee503d1e0686.jsonl"))
        self.assertEqual(d["tool_name"], "Read")
        self.assertIn("README.md", d["resumen"])
        self.assertTrue(d["hora"])

    def test_r1_1_orquestador_sin_agent_type(self):
        self.assertEqual(self.run_hook(fixture_text("pretooluse_orquestador.json")).returncode, 0)
        d = self.lines()[0]
        self.assertFalse(d.get("agent_type"))
        self.assertEqual(d["tool_name"], "Bash")
        self.assertTrue(d["hora"])

    def test_r1_1_dos_ejecuciones_dos_lineas(self):
        for _ in range(2):
            self.assertEqual(self.run_hook(fixture_text("pretooluse_orquestador.json")).returncode, 0)
        self.assertEqual(len(self.lines()), 2)

    def test_r1_4_stdout_vacio(self):
        for n in ("pretooluse_orquestador.json", "subagent_start_explore.json",
                  "subagent_stop_agent_type_vacio.json", "permission_request_SINTETICO.json"):
            r = self.run_hook(fixture_text(n))
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout, "", n)


class TestHookOtrosEventos(HookCase):
    def test_r1_1_subagent_stop_guarda_ultimo_mensaje_y_transcript_del_agente(self):
        self.run_hook(fixture_text("subagent_stop_agent_type_vacio.json"))
        d = self.lines()[0]
        self.assertEqual(d["hook_event_name"], "SubagentStop")
        self.assertEqual(d["last_assistant_message"], "ok, avísame cuando relances al tester")
        self.assertTrue(d["agent_transcript_path"].endswith("/subagents/agent-a9d8ed5d18042738a.jsonl"))

    def test_r1_1_subagent_stop_recorta_ultimo_mensaje_largo_conservando_estado(self):
        ev = json.loads(fixture_text("subagent_stop_agent_type_vacio.json"))
        ev["last_assistant_message"] = "x" * 5000 + "\nESTADO: OK"
        self.run_hook(json.dumps(ev))
        msg = self.lines()[0]["last_assistant_message"]
        self.assertLess(len(msg), 5000)

    def test_r1_1_permission_request_guarda_herramienta(self):
        self.run_hook(fixture_text("permission_request_SINTETICO.json"))
        d = self.lines()[0]
        self.assertEqual(d["hook_event_name"], "PermissionRequest")
        self.assertEqual(d["tool_name"], "Bash")
        self.assertEqual(d["agent_type"], "implementer")

    def test_r1_1_notification_guarda_notification_type(self):
        ev = {"session_id": "s1", "transcript_path": "/t/s1.jsonl", "hook_event_name": "Notification",
              "notification_type": "permission_prompt", "message": "Claude needs permission to use Bash"}
        self.assertEqual(self.run_hook(json.dumps(ev)).returncode, 0)
        d = self.lines()[0]
        self.assertEqual(d["notification_type"], "permission_prompt")


def ev_tool(tool, tool_input):
    return json.dumps({"session_id": "s1", "transcript_path": "/t/s1.jsonl",
                       "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input})


class TestHookResumen(HookCase):
    """T3 (R1.2): resumen de a lo sumo 120 caracteres, nunca el content completo."""

    def test_r1_2_write_con_contenido_largo_no_guarda_content(self):
        big = "SECRETO" + "x" * 5000
        r = self.run_hook(ev_tool("Write", {"file_path": "/repo/a.txt", "content": big}))
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.events, encoding="utf-8") as f:
            raw = f.read()
        self.assertLessEqual(len(self.lines()[0]["resumen"]), 120)
        self.assertNotIn("x" * 200, raw)
        self.assertNotIn("SECRETO", raw)

    def test_r1_2_content_sin_otros_campos_no_se_serializa(self):
        self.run_hook(ev_tool("Write", {"content": "y" * 5000}))
        d = self.lines()[0]
        self.assertLessEqual(len(d["resumen"]), 120)
        self.assertNotIn("y" * 200, json.dumps(d))

    def test_r1_2_comando_largo_se_recorta_a_120(self):
        self.run_hook(ev_tool("Bash", {"command": "echo " + "a" * 3000}))
        res = self.lines()[0]["resumen"]
        self.assertLessEqual(len(res), 120)
        self.assertTrue(res.startswith("echo aaa"))

    def test_r1_2_new_string_largo_no_se_guarda(self):
        self.run_hook(ev_tool("Edit", {"file_path": "/a.py", "old_string": "o" * 3000, "new_string": "n" * 3000}))
        with open(self.events, encoding="utf-8") as f:
            raw = f.read()
        self.assertNotIn("n" * 200, raw)
        self.assertNotIn("o" * 200, raw)
        self.assertLessEqual(len(self.lines()[0]["resumen"]), 120)

    def test_r1_2_entrada_corta_se_guarda_sin_cortar(self):
        self.run_hook(ev_tool("Bash", {"command": "ls -la"}))
        self.assertEqual(self.lines()[0]["resumen"], "ls -la")


class TestHookTolerante(HookCase):
    """T4 (R1.3): nunca falla ni imprime; crea el directorio si falta."""

    def assert_silencioso(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertNotIn("Traceback", r.stderr)

    def test_r1_3_stdin_vacio(self):
        self.assert_silencioso(self.run_hook(""))

    def test_r1_3_json_invalido(self):
        self.assert_silencioso(self.run_hook("{no es json"))

    def test_r1_3_json_que_no_es_objeto(self):
        for s in ("[1, 2]", "42", "null", '"hola"'):
            self.assert_silencioso(self.run_hook(s))
        self.assertFalse(os.path.exists(self.events))

    def test_r1_3_directorio_inexistente_se_crea(self):
        self.assertFalse(os.path.exists(os.path.dirname(self.events)))
        self.assert_silencioso(self.run_hook(fixture_text("pretooluse_orquestador.json")))
        self.assertEqual(len(self.lines()), 1)

    def test_r1_3_directorio_no_escribible_sale_con_0(self):
        # un fichero donde deberia ir el directorio: makedirs/open fallan
        bloqueo = os.path.join(self._tmp.name, "bloqueo")
        open(bloqueo, "w").close()
        self.events = os.path.join(bloqueo, "sub", "events.jsonl")
        self.assert_silencioso(self.run_hook(fixture_text("pretooluse_orquestador.json")))


if __name__ == "__main__":
    unittest.main()
