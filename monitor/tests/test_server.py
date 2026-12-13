"""T10: servidor HTTP local (R2.1, R2.2, R2.3, R2.4).

Contrato para el implementer (monitor/server.py):
- ESTATICOS: conjunto/tupla con exactamente index.html, app.js, style.css.
- STATIC_DIR: carpeta monitor/ (donde vive server.py).
- parse_args(argv) -> objeto con .port (int, por defecto 8008).
- make_server(port=8008, static_dir=STATIC_DIR) -> ThreadingHTTPServer ya enlazado a
  127.0.0.1 (port=0 = efimero). Lee AGENCIA_MONITOR_EVENTS en cada peticion.
- Ejecutado como script (`python3 monitor/server.py --port N`) imprime una linea con
  http://127.0.0.1:N y sirve hasta ser terminado.
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from monitor import server

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGENTES = {"orquestador", "specker", "analister", "tester", "implementer",
           "reviewer", "giter", "visitantes"}


class ServerCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.static = os.path.join(self.tmp, "monitor")
        os.makedirs(self.static)
        for n, c in (("index.html", "<h1>hola</h1>"), ("app.js", "//js"),
                     ("style.css", "/*css*/"), ("secreto.txt", "SECRETO")):
            with open(os.path.join(self.static, n), "w") as f:
                f.write(c)
        with open(os.path.join(self.tmp, "README.md"), "w") as f:
            f.write("FUERA")
        self.events = os.path.join(self.tmp, "events.jsonl")
        old = os.environ.get("AGENCIA_MONITOR_EVENTS")
        os.environ["AGENCIA_MONITOR_EVENTS"] = self.events
        self.addCleanup(lambda: os.environ.pop("AGENCIA_MONITOR_EVENTS", None)
                        if old is None else os.environ.__setitem__("AGENCIA_MONITOR_EVENTS", old))
        self.srv = server.make_server(0, self.static)
        self.addCleanup(self.srv.server_close)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.shutdown)

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=5)
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.read()

    def test_r2_1_enlaza_solo_a_127_0_0_1(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_r2_3_api_state_200_json_con_una_entrada_por_agente(self):
        with open(self.events, "w") as f:
            f.write(json.dumps({"hora": "2026-12-13T10:00:00", "session_id": "s1",
                                "hook_event_name": "SubagentStart",
                                "agent_type": "tester", "agent_id": "a1"}) + "\n")
        st, body = self.get("/api/state")
        self.assertEqual(st, 200)
        data = json.loads(body)
        self.assertEqual(set(data["agentes"]), AGENTES)
        self.assertEqual(data["agentes"]["tester"]["estado"], "activo")

    def test_r2_4_sin_fichero_de_eventos_todos_inactivos_y_0_tokens(self):
        self.assertFalse(os.path.exists(self.events))
        st, body = self.get("/api/state")
        self.assertEqual(st, 200)
        ags = json.loads(body)["agentes"]
        self.assertEqual(set(ags), AGENTES)
        for a in ags.values():
            self.assertEqual(a["estado"], "inactivo")
            self.assertEqual(a["tokens"], 0)

    def test_r2_3_api_state_refleja_eventos_nuevos_sin_reiniciar(self):
        self.get("/api/state")
        with open(self.events, "w") as f:
            f.write(json.dumps({"hora": "2026-12-13T10:00:00", "session_id": "s1",
                                "hook_event_name": "SubagentStart",
                                "agent_type": "giter", "agent_id": "g"}) + "\n")
        _, body = self.get("/api/state")
        self.assertEqual(json.loads(body)["agentes"]["giter"]["estado"], "activo")

    def test_r5_1_linea_nueva_aparece_en_eventos_de_la_siguiente_respuesta(self):
        ev = {"hora": "2026-12-13T10:00:00", "session_id": "s1",
              "hook_event_name": "PreToolUse", "agent_type": "tester",
              "agent_id": "a1", "tool_name": "Bash", "resumen": "ls"}
        with open(self.events, "w") as f:
            f.write(json.dumps(ev) + "\n")
        antes = json.loads(self.get("/api/state")[1])["eventos"]
        with open(self.events, "a") as f:
            f.write(json.dumps(dict(ev, hora="2026-12-13T10:00:05", resumen="pwd")) + "\n")
        despues = json.loads(self.get("/api/state")[1])["eventos"]
        self.assertEqual(len(despues), len(antes) + 1)
        self.assertEqual(despues[0]["hora"], "2026-12-13T10:00:05")

    def test_r2_1_raiz_sirve_index_html(self):
        st, body = self.get("/")
        self.assertEqual(st, 200)
        self.assertEqual(body, b"<h1>hola</h1>")

    def test_r2_1_sirve_los_estaticos_permitidos(self):
        for n, c in (("/app.js", b"//js"), ("/style.css", b"/*css*/"),
                     ("/index.html", b"<h1>hola</h1>")):
            self.assertEqual(self.get(n), (200, c))

    def test_seguridad_no_sirve_ficheros_fuera_de_la_lista(self):
        self.assertIn(self.get("/secreto.txt")[0], (403, 404))
        self.assertIn(self.get("/nada")[0], (403, 404))

    def test_seguridad_path_traversal_literal_rechazado(self):
        st, body = self.get("/../README.md")
        self.assertIn(st, (403, 404))
        self.assertNotIn(b"FUERA", body)

    def test_seguridad_path_traversal_codificado_rechazado(self):
        for p in ("/%2e%2e/README.md", "/%2E%2E%2FREADME.md", "/..%2fREADME.md"):
            st, body = self.get(p)
            self.assertIn(st, (403, 404), p)
            self.assertNotIn(b"FUERA", body, p)

    def test_seguridad_lista_fija_en_el_modulo(self):
        self.assertEqual(set(server.ESTATICOS), {"index.html", "app.js", "style.css"})
        self.assertEqual(os.path.realpath(server.STATIC_DIR),
                         os.path.realpath(os.path.join(RAIZ, "monitor")))


class ArgsCase(unittest.TestCase):
    def test_r2_1_puerto_por_defecto_8008(self):
        self.assertEqual(server.parse_args([]).port, 8008)

    def test_r2_2_port_9000_se_parsea(self):
        self.assertEqual(server.parse_args(["--port", "9000"]).port, 9000)


class ArranqueCase(unittest.TestCase):
    def test_r2_1_y_r2_2_script_escucha_en_el_puerto_y_muestra_la_url(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            puerto = s.getsockname()[1]
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        p = subprocess.Popen([sys.executable, os.path.join(RAIZ, "monitor", "server.py"),
                              "--port", str(puerto)], cwd=RAIZ, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        # LIFO: terminate, wait, cerrar el pipe
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.terminate)
        linea = p.stdout.readline()
        self.assertIn("http://127.0.0.1:%d" % puerto, linea)
        for _ in range(50):
            try:
                c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=2)
                c.request("GET", "/api/state")
                self.assertEqual(c.getresponse().status, 200)
                return
            except OSError:
                time.sleep(0.1)
        self.fail("el servidor no responde")


if __name__ == "__main__":
    unittest.main()
