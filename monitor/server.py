"""Servidor HTTP local del monitor: /api/state y tres estaticos fijos (R2.1-R2.4)."""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATIC_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(STATIC_DIR))  # permite ejecutarlo como script

from monitor.hook import DEFAULT as EVENTS_DEFAULT  # noqa: E402
from monitor.state import compute_state  # noqa: E402

ESTATICOS = ("index.html", "app.js", "style.css")
TIPOS = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}


class Handler(BaseHTTPRequestHandler):
    static_dir = STATIC_DIR

    def do_GET(self):
        ruta = self.path.split("?", 1)[0]
        if ruta == "/api/state":
            events = os.environ.get("AGENCIA_MONITOR_EVENTS") or EVENTS_DEFAULT
            return self.responder(200, json.dumps(compute_state(events)).encode(),
                                  "application/json")
        nombre = "index.html" if ruta == "/" else ruta[1:]
        if nombre not in ESTATICOS:  # comparacion literal: sin traversal posible
            return self.responder(404, b"no encontrado", "text/plain")
        try:
            with open(os.path.join(self.static_dir, nombre), "rb") as f:
                cuerpo = f.read()
        except OSError:
            return self.responder(404, b"no encontrado", "text/plain")
        self.responder(200, cuerpo, TIPOS[os.path.splitext(nombre)[1]])

    def responder(self, codigo, cuerpo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *args):
        pass


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Monitor 8-bit de agentes")
    p.add_argument("--port", type=int, default=8008)
    return p.parse_args(argv)


def make_server(port=8008, static_dir=STATIC_DIR):
    h = type("H", (Handler,), {"static_dir": static_dir})
    return ThreadingHTTPServer(("127.0.0.1", port), h)


if __name__ == "__main__":
    srv = make_server(parse_args().port)
    print("Monitor en http://127.0.0.1:%d" % srv.server_address[1], flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
