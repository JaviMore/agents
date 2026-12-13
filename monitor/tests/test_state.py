"""T5: lectura de eventos y sesion vigente (R3.8, R3.9 lineas corruptas, R2.4 base).

Contrato para el implementer (monitor/state.py):
- compute_state(events_path) -> dict con la clave "agentes": dict ordenado/indexado por
  clave de agente. Claves: orquestador, specker, analister, tester, implementer,
  reviewer, giter y visitantes (8 entradas: 7 agentes reales + Visitantes aparte).
- Cada entrada tiene al menos "estado" (str) y "tokens" (int, total; 0 aqui).
- Sesion vigente = la del evento con "hora" (ISO) mas reciente.
- Lineas corruptas o que no son objeto se ignoran. Fichero inexistente no falla.
"""
import json
import os
import tempfile
import unittest

from monitor.state import compute_state

CLAVES = {"orquestador", "specker", "analister", "tester", "implementer",
          "reviewer", "giter", "visitantes"}


def ev(hora, sesion, agente=None, tipo="SubagentStart"):
    e = {"hora": hora, "session_id": sesion, "hook_event_name": tipo}
    if agente:
        e["agent_type"] = agente
        e["agent_id"] = "id-" + agente
    return e


class StateCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "events.jsonl")

    def write(self, *lineas):
        with open(self.path, "w", encoding="utf-8") as f:
            for l in lineas:
                f.write((l if isinstance(l, str) else json.dumps(l)) + "\n")

    def agentes(self):
        return compute_state(self.path)["agentes"]


class TestSesionVigente(StateCase):
    def test_r3_8_solo_cuenta_la_sesion_con_el_evento_mas_reciente(self):
        self.write(
            ev("2026-12-13T10:00:00", "vieja", "tester"),
            ev("2026-12-13T10:00:01", "vieja", "tester"),
            ev("2026-12-13T11:00:00", "nueva", "reviewer"),
        )
        a = self.agentes()
        self.assertEqual(a["tester"]["estado"], "inactivo")
        self.assertEqual(a["reviewer"]["estado"], "activo")

    def test_r3_8_la_sesion_vieja_no_gana_aunque_tenga_mas_eventos(self):
        self.write(
            *[ev("2026-12-13T10:00:%02d" % i, "vieja", "giter") for i in range(5)],
            ev("2026-12-13T12:00:00", "nueva", "specker"),
        )
        a = self.agentes()
        self.assertEqual(a["giter"]["estado"], "inactivo")
        self.assertEqual(a["specker"]["estado"], "activo")


class TestLineasCorruptas(StateCase):
    def test_r3_9_linea_corrupta_se_ignora_y_el_resto_se_calcula(self):
        self.write(
            "{esto no es json",
            ev("2026-12-13T10:00:00", "s", "tester"),
            "[1, 2, 3]",
            "",
            ev("2026-12-13T10:00:05", "s", "implementer"),
        )
        a = self.agentes()
        self.assertEqual(a["tester"]["estado"], "activo")
        self.assertEqual(a["implementer"]["estado"], "activo")

    def test_r3_9_fichero_solo_con_basura_devuelve_todo_inactivo(self):
        self.write("basura", "{", "null")
        for k, v in self.agentes().items():
            self.assertEqual(v["estado"], "inactivo", k)


class TestSinFichero(StateCase):
    def test_r2_4_fichero_inexistente_devuelve_8_entradas_inactivas(self):
        self.assertFalse(os.path.exists(self.path))
        a = self.agentes()
        self.assertEqual(set(a), CLAVES)
        self.assertEqual(len(a), 8)
        for k, v in a.items():
            self.assertEqual(v["estado"], "inactivo", k)
            self.assertEqual(v["tokens"], 0, k)

    def test_r2_4_fichero_vacio_devuelve_lo_mismo(self):
        self.write()
        a = self.agentes()
        self.assertEqual(set(a), CLAVES)
        self.assertTrue(all(v["estado"] == "inactivo" and v["tokens"] == 0
                            for v in a.values()))


CAMPOS = {"estado", "herramienta", "ultima_actividad", "invocaciones",
          "ultimo_estado", "tokens"}


def pre(hora, sesion, herramienta, agente=None):
    e = ev(hora, sesion, agente, "PreToolUse")
    e["tool_name"] = herramienta
    return e


class TestEstadoBase(StateCase):
    """T6 (R3.1, R3.4, R3.5, R3.7). Contrato: cada entrada de agentes tiene
    estado, herramienta, ultima_actividad, invocaciones, ultimo_estado, tokens.
    Sin datos: herramienta/ultima_actividad/ultimo_estado falsos (None o ""),
    invocaciones 0. invocaciones = numero de SubagentStart. ultima_actividad =
    "hora" del ultimo evento de ese agente. herramienta = tool_name del ultimo
    evento con herramienta de ese agente."""

    def test_r3_1_subagent_start_sin_stop_esta_activo(self):
        self.write(ev("2026-12-13T10:00:00", "s", "tester"))
        self.assertEqual(self.agentes()["tester"]["estado"], "activo")

    def test_r3_4_agente_sin_eventos_inactivo_con_ceros(self):
        self.write(ev("2026-12-13T10:00:00", "s", "tester"))
        a = self.agentes()["giter"]
        self.assertEqual(a["estado"], "inactivo")
        self.assertEqual(a["invocaciones"], 0)
        self.assertEqual(a["tokens"], 0)
        self.assertFalse(a["herramienta"])
        self.assertFalse(a["ultima_actividad"])
        self.assertFalse(a["ultimo_estado"])

    def test_r3_4_todas_las_entradas_tienen_los_campos_del_contrato(self):
        self.write(ev("2026-12-13T10:00:00", "s", "tester"))
        for k, v in self.agentes().items():
            self.assertTrue(CAMPOS <= set(v), k)

    def test_r3_5_dos_start_dos_invocaciones(self):
        self.write(ev("2026-12-13T10:00:00", "s", "tester"),
                   ev("2026-12-13T10:01:00", "s", "tester"))
        a = self.agentes()
        self.assertEqual(a["tester"]["invocaciones"], 2)
        self.assertEqual(a["reviewer"]["invocaciones"], 0)

    def test_r3_5_solo_cuentan_los_subagent_start(self):
        self.write(ev("2026-12-13T10:00:00", "s", "tester"),
                   pre("2026-12-13T10:00:01", "s", "Read", "tester"),
                   pre("2026-12-13T10:00:02", "s", "Bash", "tester"))
        self.assertEqual(self.agentes()["tester"]["invocaciones"], 1)

    def test_r3_5_start_de_otra_sesion_no_cuenta(self):
        self.write(ev("2026-12-13T09:00:00", "vieja", "tester"),
                   ev("2026-12-13T10:00:00", "nueva", "tester"))
        self.assertEqual(self.agentes()["tester"]["invocaciones"], 1)

    def test_r3_7_agente_desconocido_cuenta_en_visitantes_sin_clave_nueva(self):
        self.write(ev("2026-12-13T10:00:00", "s", "Explore"))
        a = self.agentes()
        self.assertEqual(set(a), CLAVES)
        self.assertEqual(a["visitantes"]["estado"], "activo")
        self.assertEqual(a["visitantes"]["invocaciones"], 1)
        self.assertEqual(a["orquestador"]["invocaciones"], 0)

    def test_r3_7_visitantes_acumula_varios_tipos(self):
        self.write(ev("2026-12-13T10:00:00", "s", "Explore"),
                   ev("2026-12-13T10:00:01", "s", "general-purpose"))
        a = self.agentes()
        self.assertEqual(set(a), CLAVES)
        self.assertEqual(a["visitantes"]["invocaciones"], 2)

    def test_r3_7_evento_sin_agent_type_va_al_orquestador(self):
        self.write(pre("2026-12-13T10:00:00", "s", "Bash"))
        a = self.agentes()
        self.assertEqual(a["orquestador"]["herramienta"], "Bash")
        self.assertEqual(a["orquestador"]["ultima_actividad"], "2026-12-13T10:00:00")
        self.assertFalse(a["visitantes"]["herramienta"])

    def test_r3_7_herramienta_de_visitante_no_ensucia_a_otros(self):
        self.write(pre("2026-12-13T10:00:00", "s", "Grep", "Explore"))
        a = self.agentes()
        self.assertEqual(a["visitantes"]["herramienta"], "Grep")
        self.assertFalse(a["orquestador"]["herramienta"])

    def test_r3_1_herramienta_es_la_ultima_y_hora_la_ultima_actividad(self):
        self.write(ev("2026-12-13T10:00:00", "s", "implementer"),
                   pre("2026-12-13T10:00:05", "s", "Read", "implementer"),
                   pre("2026-12-13T10:00:09", "s", "Edit", "implementer"),
                   pre("2026-12-13T10:00:20", "s", "Bash", "tester"))
        a = self.agentes()["implementer"]
        self.assertEqual(a["herramienta"], "Edit")
        self.assertEqual(a["ultima_actividad"], "2026-12-13T10:00:09")
        self.assertEqual(self.agentes()["tester"]["herramienta"], "Bash")

    def test_r3_1_eventos_desordenados_en_el_fichero_se_ordenan_por_hora(self):
        self.write(pre("2026-12-13T10:00:09", "s", "Edit", "implementer"),
                   pre("2026-12-13T10:00:05", "s", "Read", "implementer"))
        a = self.agentes()["implementer"]
        self.assertEqual(a["herramienta"], "Edit")
        self.assertEqual(a["ultima_actividad"], "2026-12-13T10:00:09")


if __name__ == "__main__":
    unittest.main()


def evt(hora, tipo, agente, **extra):
    e = {"hora": hora, "session_id": "s", "hook_event_name": tipo,
         "agent_type": agente, "agent_id": extra.pop("agent_id", "id-" + agente)}
    e.update(extra)
    return e


class TestPermisoPendiente(StateCase):
    """T7 (R3.2). PermissionRequest / Notification permission_prompt sin eventos
    posteriores del agente -> esperando_permiso con la herramienta pedida."""

    def test_r3_2_permission_request_deja_esperando_permiso_con_la_herramienta(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "PermissionRequest", "implementer", tool_name="Bash"))
        a = self.agentes()["implementer"]
        self.assertEqual(a["estado"], "esperando_permiso")
        self.assertEqual(a["herramienta"], "Bash")

    def test_r3_2_notification_permission_prompt_tambien_espera(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "Notification", "implementer",
                       notification_type="permission_prompt"))
        self.assertEqual(self.agentes()["implementer"]["estado"], "esperando_permiso")

    def test_r3_2_notification_de_otro_tipo_no_espera_permiso(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "Notification", "implementer",
                       notification_type="idle_prompt"))
        self.assertEqual(self.agentes()["implementer"]["estado"], "activo")

    def test_r3_2_post_tool_use_posterior_saca_de_esperando_permiso(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "PermissionRequest", "implementer", tool_name="Bash"),
                   evt("2026-12-13T10:00:02", "PostToolUse", "implementer", tool_name="Bash"))
        self.assertEqual(self.agentes()["implementer"]["estado"], "activo")

    def test_r3_2_pre_tool_use_posterior_saca_de_esperando_permiso(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "PermissionRequest", "implementer", tool_name="Bash"),
                   evt("2026-12-13T10:00:02", "PreToolUse", "implementer", tool_name="Read"))
        self.assertEqual(self.agentes()["implementer"]["estado"], "activo")

    def test_r3_2_stop_posterior_saca_de_esperando_permiso(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:01", "PermissionRequest", "implementer", tool_name="Bash"),
                   evt("2026-12-13T10:00:02", "SubagentStop", "implementer"))
        self.assertEqual(self.agentes()["implementer"]["estado"], "terminado")

    def test_r3_2_orquestador_espera_permiso_y_stop_lo_saca(self):
        perm = {"hora": "2026-12-13T10:00:01", "session_id": "s",
                "hook_event_name": "PermissionRequest", "tool_name": "Write"}
        self.write(perm)
        self.assertEqual(self.agentes()["orquestador"]["estado"], "esperando_permiso")
        self.write(perm, {"hora": "2026-12-13T10:00:02", "session_id": "s",
                          "hook_event_name": "Stop"})
        self.assertNotEqual(self.agentes()["orquestador"]["estado"], "esperando_permiso")

    def test_r3_2_el_permiso_de_un_agente_no_afecta_a_otro(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "tester"),
                   evt("2026-12-13T10:00:01", "SubagentStart", "implementer"),
                   evt("2026-12-13T10:00:02", "PermissionRequest", "implementer", tool_name="Bash"))
        a = self.agentes()
        self.assertEqual(a["implementer"]["estado"], "esperando_permiso")
        self.assertEqual(a["tester"]["estado"], "activo")


class TestCierreConEstado(StateCase):
    """T7 (R3.3). El ESTADO: se toma SOLO del evento (last_assistant_message);
    si falta el mensaje o la linea, ultimo_estado es falso (None o "")."""

    def stop(self, msg=None, agente="reviewer", hora="2026-12-13T10:00:05"):
        extra = {} if msg is None else {"last_assistant_message": msg}
        return evt(hora, "SubagentStop", agente, **extra)

    def start(self, agente="reviewer", hora="2026-12-13T10:00:00"):
        return evt(hora, "SubagentStart", agente)

    def test_r3_3_stop_con_estado_cambios_es_terminado_y_guarda_cambios(self):
        self.write(self.start(), self.stop("Revision hecha.\nESTADO: CAMBIOS\nRESUMEN: x"))
        a = self.agentes()["reviewer"]
        self.assertEqual(a["estado"], "terminado")
        self.assertEqual(a["ultimo_estado"], "CAMBIOS")

    def test_r3_3_otros_valores_de_estado(self):
        for valor in ("OK", "BLOQUEADO", "NECESITA_DEPENDENCIA"):
            self.write(self.start(), self.stop("ESTADO: %s\nTAREA: T7" % valor))
            self.assertEqual(self.agentes()["reviewer"]["ultimo_estado"], valor)

    def test_r3_3_stop_sin_linea_estado_deja_ultimo_estado_vacio(self):
        self.write(self.start(), self.stop("Termine sin bloque final."))
        a = self.agentes()["reviewer"]
        self.assertEqual(a["estado"], "terminado")
        self.assertFalse(a["ultimo_estado"])

    def test_r3_3_stop_sin_last_assistant_message_no_falla(self):
        # NOTAS.md: el SubagentStop real de Explore no lo trae.
        self.write(self.start(), self.stop(None))
        a = self.agentes()["reviewer"]
        self.assertEqual(a["estado"], "terminado")
        self.assertFalse(a["ultimo_estado"])

    def test_r3_3_gana_la_ultima_linea_estado_del_mensaje(self):
        self.write(self.start(), self.stop("ESTADO: OK\n...\nESTADO: CAMBIOS"))
        self.assertEqual(self.agentes()["reviewer"]["ultimo_estado"], "CAMBIOS")

    def test_r3_3_nuevo_start_reactiva_y_conserva_el_ultimo_estado(self):
        self.write(self.start(), self.stop("ESTADO: CAMBIOS"),
                   self.start(hora="2026-12-13T10:01:00"))
        a = self.agentes()["reviewer"]
        self.assertEqual(a["estado"], "activo")
        self.assertEqual(a["ultimo_estado"], "CAMBIOS")
        self.assertEqual(a["invocaciones"], 2)

    def test_r3_3_el_estado_de_un_agente_no_pasa_a_otro(self):
        self.write(self.start(), self.stop("ESTADO: CAMBIOS"))
        self.assertFalse(self.agentes()["tester"]["ultimo_estado"])


class TestVisitantesVarios(StateCase):
    """T7 (R3.7). Regla: visitantes esta activo si ALGUN visitante (por agent_id)
    tiene un Start sin su Stop; si ninguno sigue activo y hubo algun Stop,
    terminado."""

    def test_r3_7_visitantes_sigue_activo_si_otro_visitante_no_ha_parado(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "Explore"),
                   evt("2026-12-13T10:00:01", "SubagentStart", "general-purpose"),
                   evt("2026-12-13T10:00:02", "SubagentStop", "Explore"))
        self.assertEqual(self.agentes()["visitantes"]["estado"], "activo")

    def test_r3_7_visitantes_termina_cuando_paran_todos(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "Explore"),
                   evt("2026-12-13T10:00:01", "SubagentStart", "general-purpose"),
                   evt("2026-12-13T10:00:02", "SubagentStop", "Explore"),
                   evt("2026-12-13T10:00:03", "SubagentStop", "general-purpose"))
        a = self.agentes()["visitantes"]
        self.assertEqual(a["estado"], "terminado")
        self.assertEqual(a["invocaciones"], 2)


def orq(hora, tipo, **extra):
    e = {"hora": hora, "session_id": "s", "hook_event_name": tipo}
    e.update(extra)
    return e


class TestOrquestadorStop(StateCase):
    """Decision del humano: Stop sin agent_type -> orquestador inactivo; cualquier
    evento posterior del orquestador lo devuelve a activo."""

    def test_stop_sin_agent_type_deja_al_orquestador_inactivo(self):
        self.write(orq("2026-12-13T10:00:00", "PreToolUse", tool_name="Read"),
                   orq("2026-12-13T10:00:01", "Stop"))
        self.assertEqual(self.agentes()["orquestador"]["estado"], "inactivo")

    def test_evento_posterior_al_stop_devuelve_al_orquestador_a_activo(self):
        for tipo, extra in (("PreToolUse", {"tool_name": "Bash"}), ("UserPromptSubmit", {})):
            with self.subTest(tipo=tipo):
                self.write(orq("2026-12-13T10:00:00", "Stop"),
                           orq("2026-12-13T10:00:01", tipo, **extra))
                self.assertEqual(self.agentes()["orquestador"]["estado"], "activo")

    def test_stop_del_orquestador_no_afecta_a_los_subagentes(self):
        self.write(evt("2026-12-13T10:00:00", "SubagentStart", "tester"),
                   orq("2026-12-13T10:00:01", "Stop"))
        self.assertEqual(self.agentes()["tester"]["estado"], "activo")


def _ev(i, **extra):
    return orq("2026-12-13T10:%02d:00" % i, "PreToolUse", tool_name="T%d" % i, **extra)


class TestSesionYRegistro(StateCase):
    """T9 (R5.2, R5.3 datos). Contrato: compute_state devuelve ademas de "agentes":
    "session_id" (primeros 8 chars), "tokens_total" (suma de tokens de todos los
    agentes) y "eventos" (<=20, mas reciente primero, dicts con hora, agente, tipo,
    herramienta)."""

    def estado(self):
        return compute_state(self.path)

    def test_r5_2_session_id_abreviado_a_8_caracteres(self):
        self.write(orq("2026-12-13T10:00:00", "Stop", session_id="abcdef0123456789"))
        self.assertEqual(self.estado()["session_id"], "abcdef01")

    def test_r5_2_total_de_tokens_suma_todos_los_agentes(self):
        def asist(mid, i, o):
            return json.dumps({"type": "assistant", "message": {
                "id": mid, "usage": {"input_tokens": i, "output_tokens": o}}})
        t1, t2 = (os.path.join(self._tmp.name, n) for n in ("o.jsonl", "t.jsonl"))
        for p, l in ((t1, asist("a", 1, 2)), (t2, asist("b", 10, 20))):
            with open(p, "w") as f:
                f.write(l + "\n")
        self.write(orq("2026-12-13T10:00:00", "PreToolUse", transcript_path=t1),
                   evt("2026-12-13T10:00:01", "SubagentStop", "tester", agent_transcript_path=t2))
        st = self.estado()
        self.assertEqual(st["tokens_total"], 33)
        self.assertEqual(st["tokens_total"], sum(a["tokens"] for a in st["agentes"].values()))

    def test_r5_2_sin_eventos_total_cero_y_sin_registro(self):
        st = self.estado()
        self.assertEqual(st["tokens_total"], 0)
        self.assertEqual(st["eventos"], [])

    def test_r5_3_eventos_con_menos_de_20_devuelve_los_que_hay_mas_reciente_primero(self):
        self.write(_ev(1), _ev(3), _ev(2))
        ev_ = self.estado()["eventos"]
        self.assertEqual([e["herramienta"] for e in ev_], ["T3", "T2", "T1"])

    def test_r5_3_solo_los_ultimos_20(self):
        self.write(*[_ev(i) for i in range(30)])
        ev_ = self.estado()["eventos"]
        self.assertEqual(len(ev_), 20)
        self.assertEqual(ev_[0]["herramienta"], "T29")
        self.assertEqual(ev_[-1]["herramienta"], "T10")

    def test_r5_3_campos_de_cada_evento_y_nombres_de_agente(self):
        self.write(orq("2026-12-13T10:00:00", "PreToolUse", tool_name="Read"),
                   evt("2026-12-13T10:00:01", "SubagentStart", "tester"),
                   evt("2026-12-13T10:00:02", "SubagentStart", "Explore"))
        e = self.estado()["eventos"]
        self.assertEqual([x["agente"] for x in e], ["visitantes", "tester", "orquestador"])
        self.assertEqual(e[2], {"hora": "2026-12-13T10:00:00", "agente": "orquestador",
                                "tipo": "PreToolUse", "herramienta": "Read"})
        self.assertEqual(e[1]["tipo"], "SubagentStart")

    def test_r5_3_solo_eventos_de_la_sesion_vigente(self):
        self.write(orq("2026-12-13T09:00:00", "PreToolUse", session_id="vieja", tool_name="Viejo"),
                   orq("2026-12-13T10:00:00", "PreToolUse", tool_name="Nuevo"))
        self.assertEqual([e["herramienta"] for e in self.estado()["eventos"]], ["Nuevo"])
