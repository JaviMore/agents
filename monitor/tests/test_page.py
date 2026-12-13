"""T11: pagina estatica (R4.1, R4.4, R4.5, R4.6). Sin runner de JS: analisis estatico.

Contrato para el implementer:
- index.html: 8 elementos con atributo data-agente (orquestador, specker, analister, tester,
  implementer, reviewer, giter, visitantes), cada uno con tabindex (>=0) y, dentro,
  elementos con data-campo="nombre" (texto visible), "estado" (texto) y "tokens".
- Una region aria-live="polite" en index.html.
- app.js rellena el detalle en el atributo title o aria-label de la habitacion usando las
  claves de /api/state: tokens_detalle, entrada, salida, cache, herramienta,
  ultima_actividad, ultimo_estado; y escribe en los campos estado/tokens.
- Ni index.html, style.css ni app.js hacen referencia a red externa.
"""
import os
import re
import unittest
from html.parser import HTMLParser

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTES = ["orquestador", "specker", "analister", "tester", "implementer",
           "reviewer", "giter", "visitantes"]


def leer(n):
    with open(os.path.join(DIR, n), encoding="utf-8") as f:
        return f.read()


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pila = []  # (tag, attrs, texto[])
        self.hab = {}   # agente -> {"attrs":..., "campos": {campo: texto}}
        self.live = False
        self._en = None
        self._campos = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("aria-live") == "polite":
            self.live = True
        if "data-agente" in a:
            self._en = a["data-agente"]
            self.hab[self._en] = {"attrs": a, "campos": {}}
        if self._en and "data-campo" in a and a["data-campo"] not in self.hab[self._en]["campos"]:
            self.hab[self._en]["campos"][a["data-campo"]] = ""
            self._campos.append((tag, self._en, a["data-campo"]))

    def handle_endtag(self, tag):
        if self._campos and self._campos[-1][0] == tag:
            self._campos.pop()

    def handle_data(self, d):
        if self._campos:
            _, ag, c = self._campos[-1]
            self.hab[ag]["campos"][c] += d


def parsear():
    p = P()
    p.feed(leer("index.html"))
    return p


class PageCase(unittest.TestCase):
    def test_r4_1_ocho_habitaciones(self):
        self.assertEqual(sorted(parsear().hab), sorted(AGENTES))

    def test_r4_1_nombre_visible(self):
        h = parsear().hab
        for a in AGENTES:
            self.assertTrue(h[a]["campos"].get("nombre", "").strip(), a)

    def test_r4_1_nombre_visitantes(self):
        self.assertIn("visitantes", parsear().hab["visitantes"]["campos"]["nombre"].lower())

    def test_r4_4_estado_y_tokens_en_texto(self):
        h = parsear().hab
        for a in AGENTES:
            self.assertIn("estado", h[a]["campos"], a)
            self.assertIn("tokens", h[a]["campos"], a)

    def test_r4_4_region_aria_live_polite(self):
        self.assertTrue(parsear().live)

    def test_r4_5_habitacion_enfocable(self):
        h = parsear().hab
        for a in AGENTES:
            t = h[a]["attrs"].get("tabindex")
            self.assertIsNotNone(t, a)
            self.assertGreaterEqual(int(t), 0, a)

    def test_r4_5_js_rellena_detalle_accesible(self):
        js = leer("app.js")
        self.assertRegex(js, r"title|aria-label|ariaLabel")
        for k in ("tokens_detalle", "entrada", "salida", "cache", "herramienta",
                  "ultima_actividad", "ultimo_estado", "ESTADO"):
            self.assertIn(k, js)

    def test_r4_4_js_escribe_estado_y_tokens(self):
        js = leer("app.js")
        self.assertIn("data-campo", js + leer("index.html"))
        self.assertRegex(js, r"textContent|innerText")

    def test_r4_6_sin_red_externa(self):
        for n in ("index.html", "style.css", "app.js"):
            t = leer(n)
            self.assertIsNone(re.search(r"https?://|//cdn|@import\s+url", t), n)
            self.assertNotIn("@font-face", t, n)


if __name__ == "__main__":
    unittest.main()
