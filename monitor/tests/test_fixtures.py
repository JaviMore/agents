"""T1: fixtures reales de hooks y conclusion sobre transcript_path de subagente."""
import glob
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
NOTAS = os.path.join(HERE, "..", "NOTAS.md")


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def all_json():
    return sorted(glob.glob(os.path.join(FIX, "*.json")))


class TestFixturesEventos(unittest.TestCase):
    def test_t1_hay_fixtures_de_cada_evento(self):
        names = {load(os.path.basename(p))["hook_event_name"] for p in all_json()}
        for ev in ("PreToolUse", "SubagentStart", "SubagentStop", "PermissionRequest"):
            self.assertIn(ev, names)

    def test_t1_campos_comunes(self):
        for p in all_json():
            d = load(os.path.basename(p))
            for k in ("hook_event_name", "session_id", "transcript_path"):
                self.assertTrue(d.get(k), f"{os.path.basename(p)} sin {k}")

    def test_t1_pretooluse_con_y_sin_agent_type(self):
        self.assertNotIn("agent_type", load("pretooluse_orquestador.json"))
        self.assertEqual(load("pretooluse_subagente_explore.json")["agent_type"], "Explore")

    def test_t1_subagent_stop_trae_agent_type_y_ultimo_mensaje(self):
        stops = [load(os.path.basename(p)) for p in all_json()
                 if load(os.path.basename(p))["hook_event_name"] == "SubagentStop"]
        self.assertTrue(stops)
        for d in stops:
            self.assertIn("agent_type", d)
        self.assertTrue(any(d.get("last_assistant_message") for d in stops))

    def test_t1_subagent_stop_con_agent_type_vacio(self):
        self.assertEqual(load("subagent_stop_agent_type_vacio.json")["agent_type"], "")

    def test_t1_transcript_path_de_subagente_apunta_al_padre(self):
        for n in ("pretooluse_subagente_explore.json", "subagent_start_explore.json",
                  "subagent_stop_explore.json"):
            d = load(n)
            self.assertNotIn("/subagents/", d["transcript_path"])
            self.assertTrue(d["transcript_path"].endswith(d["session_id"] + ".jsonl"))

    def test_t1_agent_transcript_path_del_stop(self):
        d = load("subagent_stop_explore.json")
        self.assertTrue(d["agent_transcript_path"].endswith(
            "/%s/subagents/agent-%s.jsonl" % (d["session_id"], d["agent_id"])))

    def test_t1_permission_request_sintetico_marcado_y_con_herramienta(self):
        names = [os.path.basename(p) for p in all_json()
                 if load(os.path.basename(p))["hook_event_name"] == "PermissionRequest"]
        self.assertTrue(names)
        for n in names:
            self.assertIn("SINTETICO", n)
            self.assertTrue(load(n).get("tool_name"))

    def test_t1_fixtures_sin_contenido_largo(self):
        for p in glob.glob(os.path.join(FIX, "*")):
            self.assertLess(os.path.getsize(p), 8000, p)


class TestTranscriptEjemplo(unittest.TestCase):
    def lines(self):
        with open(os.path.join(FIX, "transcript_explore.jsonl"), encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]

    def test_t1_transcript_tiene_asistente_con_usage(self):
        usages = [d["message"]["usage"] for d in self.lines() if d.get("type") == "assistant"]
        self.assertGreaterEqual(len(usages), 2)
        for u in usages:
            for k in ("input_tokens", "output_tokens",
                      "cache_creation_input_tokens", "cache_read_input_tokens"):
                self.assertIsInstance(u[k], int)

    def test_t1_transcript_repite_message_id_con_mismo_usage(self):
        # Streaming: un mismo mensaje se escribe una vez por bloque; T8 debe deduplicar por message.id.
        asist = [d["message"] for d in self.lines() if d.get("type") == "assistant"]
        ids = [m["id"] for m in asist]
        self.assertLess(len(set(ids)), len(ids))


class TestNotas(unittest.TestCase):
    def test_t1_notas_documentan_la_conclusion(self):
        self.assertTrue(os.path.exists(NOTAS), "falta monitor/NOTAS.md")
        with open(NOTAS, encoding="utf-8") as f:
            txt = f.read()
        for s in ("transcript_path", "agent_transcript_path", "subagents/", "message.id"):
            self.assertIn(s, txt)


if __name__ == "__main__":
    unittest.main()
