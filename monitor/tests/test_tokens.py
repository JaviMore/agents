"""T8: tokens desde transcripts (R3.6, R3.9 transcript inexistente).

Contrato para el implementer:
- monitor/tokens.py: leer_tokens(path) -> {"entrada","salida","cache","total"} (ints).
  entrada = input_tokens; salida = output_tokens;
  cache = cache_creation_input_tokens + cache_read_input_tokens; total = suma de los tres.
  Solo cuentan lineas type=assistant con message.usage; se deduplica por message.id.
  Lineas corruptas / sin usage se ignoran; fichero inexistente -> todo 0.
  Cacheo por mtime: sin cambios de mtime no se vuelve a llamar a open() sobre el fichero.
- compute_state: cada entrada de "agentes" lleva "tokens" (int, total) y
  "tokens_detalle" {"entrada","salida","cache"}.
  Transcript de un subagente: "agent_transcript_path" de sus eventos, o, si el evento solo
  trae agent_id y transcript_path (<dir>/<session>.jsonl), <dir>/<session>/subagents/agent-<agent_id>.jsonl.
  Orquestador: "transcript_path" de sus eventos (sin agent_type). Visitantes: suma de los suyos.
"""
import builtins
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from monitor import tokens
from monitor.state import compute_state

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "transcript_explore.jsonl")


def asist(mid, i=0, o=0, cc=0, cr=0):
    return {"type": "assistant", "message": {"id": mid, "role": "assistant", "usage": {
        "input_tokens": i, "output_tokens": o,
        "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr}}}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def escribe(self, nombre, *lineas):
        p = os.path.join(self.dir, nombre)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            for l in lineas:
                f.write((l if isinstance(l, str) else json.dumps(l)) + "\n")
        return p


class TestLeerTokens(Base):
    def test_r3_6_separa_entrada_salida_cache_y_total_es_la_suma(self):
        p = self.escribe("t.jsonl", asist("a", 10, 20, 30, 40), asist("b", 1, 2, 3, 4))
        self.assertEqual(tokens.leer_tokens(p),
                         {"entrada": 11, "salida": 22, "cache": 77, "total": 110})

    def test_r3_6_fixture_real_deduplica_por_message_id(self):
        self.assertEqual(tokens.leer_tokens(FIX),
                         {"entrada": 4, "salida": 358, "cache": 38912, "total": 39274})

    def test_r3_6_mismo_message_id_se_cuenta_una_vez(self):
        p = self.escribe("t.jsonl", asist("a", 5, 5), asist("a", 5, 5), asist("b", 1, 1))
        self.assertEqual(tokens.leer_tokens(p)["total"], 12)

    def test_r3_9_lineas_corruptas_o_sin_usage_se_ignoran(self):
        p = self.escribe("t.jsonl", "{no json", "[1,2]", '{"type":"user","message":{"id":"u"}}',
                         {"type": "assistant", "message": {"id": "x"}}, asist("a", 1, 2, 3, 4))
        self.assertEqual(tokens.leer_tokens(p),
                         {"entrada": 1, "salida": 2, "cache": 7, "total": 10})

    def test_r3_9_transcript_inexistente_da_ceros(self):
        self.assertEqual(tokens.leer_tokens(os.path.join(self.dir, "nada.jsonl")),
                         {"entrada": 0, "salida": 0, "cache": 0, "total": 0})

    def test_r3_6_cache_por_mtime_no_reabre_el_fichero(self):
        p = self.escribe("t.jsonl", asist("a", 1, 1))
        tokens.leer_tokens(p)
        real = builtins.open
        llamadas = []

        def espia(f, *a, **k):
            if str(f) == p:
                llamadas.append(f)
            return real(f, *a, **k)
        with mock.patch("builtins.open", espia):
            self.assertEqual(tokens.leer_tokens(p)["total"], 2)
        self.assertEqual(llamadas, [])

    def test_r3_6_si_cambia_el_mtime_se_vuelve_a_leer(self):
        p = self.escribe("t.jsonl", asist("a", 1, 1))
        self.assertEqual(tokens.leer_tokens(p)["total"], 2)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(asist("b", 3, 3)) + "\n")
        st = os.stat(p)
        os.utime(p, (st.st_atime, st.st_mtime + 5))
        self.assertEqual(tokens.leer_tokens(p)["total"], 8)


def ev(hora, tipo, agente=None, aid=None, **extra):
    e = {"hora": hora, "session_id": "S", "hook_event_name": tipo}
    if agente:
        e["agent_type"] = agente
    if aid:
        e["agent_id"] = aid
    e.update(extra)
    return e


class TestEnEstado(Base):
    def estado(self, *eventos):
        p = self.escribe("events.jsonl", *eventos)
        return compute_state(p)["agentes"]

    def test_r3_6_subagente_por_agent_transcript_path(self):
        t = self.escribe("tt.jsonl", asist("a", 1, 2, 3, 4))
        a = self.estado(ev("2026-01-01T00:00:01", "SubagentStart", "tester", "t1"),
                        ev("2026-01-01T00:00:02", "SubagentStop", "tester", "t1",
                           agent_transcript_path=t))["tester"]
        self.assertEqual(a["tokens"], 10)
        self.assertEqual(a["tokens_detalle"], {"entrada": 1, "salida": 2, "cache": 7})

    def test_r3_6_subagente_por_ruta_derivada_de_transcript_path(self):
        padre = os.path.join(self.dir, "S.jsonl")
        self.escribe(os.path.join("S", "subagents", "agent-t1.jsonl"), asist("a", 5, 5))
        a = self.estado(ev("2026-01-01T00:00:01", "SubagentStart", "tester", "t1",
                           transcript_path=padre))["tester"]
        self.assertEqual(a["tokens"], 10)

    def test_r3_6_orquestador_por_transcript_path(self):
        t = self.escribe("S.jsonl", asist("a", 2, 3, 4, 5))
        a = self.estado(ev("2026-01-01T00:00:01", "PreToolUse", tool_name="Read",
                           transcript_path=t))["orquestador"]
        self.assertEqual(a["tokens"], 14)
        self.assertEqual(a["tokens_detalle"], {"entrada": 2, "salida": 3, "cache": 9})

    def test_r3_6_orquestador_no_cuenta_los_tokens_del_subagente(self):
        padre = self.escribe("S.jsonl", asist("p", 1, 1))
        sub = self.escribe("sub.jsonl", asist("s", 100, 100))
        ag = self.estado(ev("2026-01-01T00:00:01", "PreToolUse", transcript_path=padre),
                         ev("2026-01-01T00:00:02", "SubagentStop", "tester", "t1",
                            transcript_path=padre, agent_transcript_path=sub))
        self.assertEqual(ag["orquestador"]["tokens"], 2)
        self.assertEqual(ag["tester"]["tokens"], 200)

    def test_r3_6_visitantes_suma_los_suyos(self):
        a1 = self.escribe("a1.jsonl", asist("a", 1, 1))
        a2 = self.escribe("a2.jsonl", asist("b", 2, 2))
        ag = self.estado(ev("2026-01-01T00:00:01", "SubagentStop", "Explore", "x1", agent_transcript_path=a1),
                         ev("2026-01-01T00:00:02", "SubagentStop", "Plan", "x2", agent_transcript_path=a2))
        self.assertEqual(ag["visitantes"]["tokens"], 6)

    def test_r3_9_transcript_inexistente_no_rompe_el_resto_del_estado(self):
        ag = self.estado(ev("2026-01-01T00:00:01", "SubagentStart", "tester", "t1"),
                         ev("2026-01-01T00:00:02", "SubagentStop", "tester", "t1",
                            agent_transcript_path=os.path.join(self.dir, "no.jsonl"),
                            last_assistant_message="ESTADO: OK"))
        self.assertEqual(ag["tester"]["tokens"], 0)
        self.assertEqual(ag["tester"]["estado"], "terminado")
        self.assertEqual(ag["tester"]["ultimo_estado"], "OK")

    def test_r3_9_agente_sin_transcript_tiene_cero_y_detalle(self):
        ag = self.estado(ev("2026-01-01T00:00:01", "SubagentStart", "tester", "t1"))
        self.assertEqual(ag["giter"]["tokens"], 0)
        self.assertEqual(ag["giter"]["tokens_detalle"], {"entrada": 0, "salida": 0, "cache": 0})

    def test_r3_6_humo_10000_eventos_y_transcript_de_20mb_en_menos_de_500ms(self):
        # lineas de tamano real (bloque content de ~4 KB) hasta ~20 MB
        def linea(i):
            d = asist("m%d" % i, 1, 1, 1, 1)
            d["message"]["content"] = [{"type": "text", "text": "x" * 4000}]
            return d
        t = self.escribe("S.jsonl", *[linea(i) for i in range(5000)])
        self.assertGreater(os.path.getsize(t), 20_000_000)
        eventos = [ev("2026-01-01T00:%02d:%02d" % (i // 60 % 60, i % 60), "PreToolUse",
                      tool_name="Read", transcript_path=t) for i in range(10000)]
        p = self.escribe("events.jsonl", *eventos)
        t0 = time.perf_counter()
        ag = compute_state(p)["agentes"]
        self.assertLess(time.perf_counter() - t0, 0.5, "lectura en frio")
        self.assertEqual(ag["orquestador"]["tokens"], 20000)
        # agente activo: el transcript cambia en cada sondeo (la cache por mtime no ayuda)
        with open(t, "a", encoding="utf-8") as f:
            f.write(json.dumps(linea(5000)) + "\n")
        st = os.stat(t)
        os.utime(t, (st.st_atime, st.st_mtime + 5))
        t0 = time.perf_counter()
        ag = compute_state(p)["agentes"]
        self.assertLess(time.perf_counter() - t0, 0.5, "tras anadir una linea")
        self.assertEqual(ag["orquestador"]["tokens"], 20004)


if __name__ == "__main__":
    unittest.main()
