"""Ronda de revision 1 (review.md): hallazgos 2 y 3 y R3.3 con datos reales."""
import builtins
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from monitor.state import compute_state

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def e(hora, tipo, agente=None, aid=None, **extra):
    d = {"hora": hora, "session_id": "s", "hook_event_name": tipo}
    if agente is not None:
        d["agent_type"] = agente
    if aid:
        d["agent_id"] = aid
    d.update(extra)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "events.jsonl")

    def estado(self, *eventos):
        with open(self.path, "w", encoding="utf-8") as f:
            for x in eventos:
                f.write(json.dumps(x) + "\n")
        return compute_state(self.path)["agentes"]


class TestHallazgo2Herramienta(Base):
    def test_r4_5_subagent_stop_conserva_la_ultima_herramienta(self):
        a = self.estado(e("2026-12-13T10:00:00", "SubagentStart", "tester", "t1"),
                        e("2026-12-13T10:00:01", "PreToolUse", "tester", "t1", tool_name="Bash"),
                        e("2026-12-13T10:00:02", "SubagentStop", "tester", "t1"))["tester"]
        self.assertEqual(a["herramienta"], "Bash")

    def test_r4_5_stop_y_prompt_del_orquestador_conservan_la_herramienta(self):
        for tipo in ("Stop", "UserPromptSubmit", "Notification"):
            with self.subTest(tipo=tipo):
                a = self.estado(e("2026-12-13T10:00:01", "PreToolUse", tool_name="Read"),
                                e("2026-12-13T10:00:02", tipo))["orquestador"]
                self.assertEqual(a["herramienta"], "Read")

    def test_r3_2_notification_tras_permission_request_conserva_la_herramienta_pedida(self):
        a = self.estado(e("2026-12-13T10:00:00", "SubagentStart", "implementer", "i1"),
                        e("2026-12-13T10:00:01", "PermissionRequest", "implementer", "i1",
                          tool_name="Bash"),
                        e("2026-12-13T10:00:02", "Notification", "implementer", "i1",
                          notification_type="permission_prompt"))["implementer"]
        self.assertEqual(a["estado"], "esperando_permiso")
        self.assertEqual(a["herramienta"], "Bash")


class TestHallazgo3AgentTypeVacio(Base):
    def real(self):
        with open(os.path.join(FIX, "subagent_stop_agent_type_vacio.json"), encoding="utf-8") as f:
            ev = json.load(f)
        ev["hora"] = "2026-12-13T10:00:05"
        ev["session_id"] = "s"  # misma sesion que e(); si no, R3.8 descarta el PreToolUse
        return ev

    def test_r3_7_agent_id_con_agent_type_vacio_es_visitante_no_orquestador(self):
        a = self.estado(e("2026-12-13T10:00:00", "PreToolUse", tool_name="Read"), self.real())
        self.assertNotEqual(a["orquestador"]["estado"], "terminado")
        self.assertFalse(a["orquestador"]["ultimo_estado"])
        self.assertEqual(a["orquestador"]["estado"], "activo")
        self.assertEqual(a["visitantes"]["estado"], "terminado")

    def test_r3_7_agent_type_vacio_en_start_cuenta_como_visitante(self):
        a = self.estado(e("2026-12-13T10:00:00", "SubagentStart", "", "x1"))
        self.assertEqual(a["visitantes"]["invocaciones"], 1)
        self.assertEqual(a["orquestador"]["invocaciones"], 0)

    def test_r3_6_tokens_del_subagente_con_agent_type_vacio_suman_en_visitantes(self):
        t = os.path.join(self._tmp.name, "sub.jsonl")
        with open(t, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "id": "m", "usage": {"input_tokens": 7, "output_tokens": 3}}}) + "\n")
        ev = self.real()
        ev["agent_transcript_path"] = t
        with open(self.path, "w") as f:
            f.write(json.dumps(ev) + "\n")
        st = compute_state(self.path)
        self.assertEqual(st["agentes"]["visitantes"]["tokens"], 10)
        self.assertEqual(st["agentes"]["orquestador"]["tokens"], 0)
        self.assertEqual(st["tokens_total"], 10)

    def test_r3_7_sin_agent_id_ni_agent_type_sigue_siendo_orquestador(self):
        a = self.estado(e("2026-12-13T10:00:00", "PreToolUse", tool_name="Read"))
        self.assertEqual(a["orquestador"]["herramienta"], "Read")


class TestUltimoEstadoDesdeTranscript(Base):
    """R3.3: si el SubagentStop no trae last_assistant_message, ultimo_estado sale de la
    ultima linea ESTADO: del ULTIMO mensaje de asistente de agent_transcript_path."""

    def stop(self, fixture, **extra):
        t = os.path.join(FIX, fixture)
        return self.estado(e("2026-12-13T10:00:00", "SubagentStart", "reviewer", "r1"),
                           e("2026-12-13T10:00:05", "SubagentStop", "reviewer", "r1",
                             agent_transcript_path=t, **extra))["reviewer"]

    def test_r3_3_sin_mensaje_toma_el_estado_del_ultimo_mensaje_del_transcript(self):
        a = self.stop("transcript_con_estado.jsonl")
        self.assertEqual(a["estado"], "terminado")
        self.assertEqual(a["ultimo_estado"], "OK")

    def test_r3_3_ignora_estados_de_mensajes_anteriores_del_transcript(self):
        a = self.stop("transcript_sin_estado.jsonl")
        self.assertFalse(a["ultimo_estado"])

    def test_r3_3_transcript_inexistente_no_falla(self):
        a = self.estado(e("2026-12-13T10:00:05", "SubagentStop", "reviewer", "r1",
                          agent_transcript_path=os.path.join(self._tmp.name, "no.jsonl"))
                        )["reviewer"]
        self.assertEqual(a["estado"], "terminado")
        self.assertFalse(a["ultimo_estado"])

    def test_r3_3_el_mensaje_del_evento_tiene_prioridad_sobre_el_transcript(self):
        a = self.stop("transcript_con_estado.jsonl", last_assistant_message="ESTADO: CAMBIOS")
        self.assertEqual(a["ultimo_estado"], "CAMBIOS")


class TestRonda3TranscriptReal(Base):
    """Ronda 3: el ESTADO real va en input.message de un tool_use SubagentHandback, y el
    ultimo message.id se reparte en varias lineas. El respaldo se cachea por mtime."""

    def stop(self, path):
        return self.estado(e("2026-12-13T10:00:00", "SubagentStart", "implementer", "i1"),
                           e("2026-12-13T10:00:05", "SubagentStop", "implementer", "i1",
                             agent_transcript_path=path))["implementer"]

    def copia(self, nombre="t.jsonl"):
        p = os.path.join(self._tmp.name, nombre)
        shutil.copy(os.path.join(FIX, "transcript_subagente_handback.jsonl"), p)
        return p

    def test_r3_3_estado_sale_del_handback_del_fixture_real(self):
        a = self.stop(os.path.join(FIX, "transcript_subagente_handback.jsonl"))
        self.assertEqual(a["ultimo_estado"], "DISPUTA_TEST")

    def test_r3_3_texto_y_tool_use_con_el_mismo_id_en_lineas_distintas(self):
        p = os.path.join(self._tmp.name, "mixto.jsonl")
        def linea(bloque):
            return json.dumps({"type": "assistant", "message": {
                "id": "msg_X", "role": "assistant", "content": [bloque]}}) + "\n"
        with open(p, "w", encoding="utf-8") as f:
            f.write(linea({"type": "text", "text": "ESTADO: OK"}))
            f.write(linea({"type": "tool_use", "name": "Edit", "input": {"file_path": "x"}}))
        self.assertEqual(self.stop(p)["ultimo_estado"], "OK")

    def test_r3_3_cache_por_mtime_no_relee_el_transcript(self):
        p = self.copia()
        self.assertEqual(self.stop(p)["ultimo_estado"], "DISPUTA_TEST")
        real = builtins.open
        llamadas = []

        def espia(f, *a, **k):
            if str(f) == p:
                llamadas.append(f)
            return real(f, *a, **k)
        with mock.patch("builtins.open", espia):
            compute_state(self.path)
        self.assertEqual(llamadas, [])

    def test_r3_3_si_cambia_el_mtime_se_vuelve_a_leer(self):
        p = self.copia()
        self.assertEqual(self.stop(p)["ultimo_estado"], "DISPUTA_TEST")
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "id": "msg_NUEVO", "role": "assistant", "content": [
                    {"type": "text", "text": "ESTADO: CAMBIOS"}]}}) + "\n")
        st = os.stat(p)
        os.utime(p, (st.st_atime, st.st_mtime + 5))
        self.assertEqual(compute_state(self.path)["agentes"]["implementer"]["ultimo_estado"],
                         "CAMBIOS")


if __name__ == "__main__":
    unittest.main()
