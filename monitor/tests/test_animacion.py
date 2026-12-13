"""T12: animacion y bocadillo (R4.2, R4.3). Analisis estatico, sin runner de JS.

Contrato para el implementer:
- style.css: reglas por estado, con selector `[data-estado="X"]` o `.X`, para activo,
  inactivo|terminado y esperando_permiso; @keyframes (>=2: animacion y parpadeo);
  una regla de iluminacion de habitacion (background/box-shadow/filter) para activo;
  el bocadillo se muestra (display distinto de none) solo con esperando_permiso;
  @media (prefers-reduced-motion: reduce) que anula animation.
- app.js: funcion `function titulo(` que devuelve una cadena que empieza por "(!)" cuando
  algun agente esta en esperando_permiso; pintar() asigna document.title con ella.
- index.html: el bocadillo tiene texto accesible (aria-label o texto visible-oculto),
  p. ej. "!" con aria-label="esperando permiso"; el estado ya sale en texto (R4.4).
"""
import os
import re
import unittest

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(n):
    with open(os.path.join(DIR, n), encoding="utf-8") as f:
        return f.read()


def reglas(css):
    return re.findall(r"([^{}]+)\{([^{}]*)\}", css)


def sel_estado(css, estado):
    pat = re.compile(r'\[data-estado=["\']?%s["\']?\]|\.%s\b' % (estado, estado))
    return [(s, b) for s, b in reglas(css) if pat.search(s)]


class AnimacionCase(unittest.TestCase):
    def test_r4_2_css_define_clases_por_estado(self):
        css = leer("style.css")
        self.assertTrue(sel_estado(css, "activo"))
        self.assertTrue(sel_estado(css, "esperando_permiso"))
        self.assertTrue(sel_estado(css, "inactivo") or sel_estado(css, "terminado"))

    def test_r4_2_keyframes_de_animacion_y_parpadeo(self):
        self.assertGreaterEqual(len(re.findall(r"@keyframes\s+[\w-]+", leer("style.css"))), 2)

    def test_r4_2_activo_anima_el_personaje(self):
        css = leer("style.css")
        self.assertTrue(any("animation" in b and "pj" in s for s, b in sel_estado(css, "activo")))

    def test_r4_2_activo_ilumina_la_habitacion(self):
        css = leer("style.css")
        self.assertTrue(any(not re.search(r"\.pj|\.bocadillo|\.mesa", s)
                            and re.search(r"background|box-shadow|filter|border", b)
                            for s, b in sel_estado(css, "activo")))

    def test_r4_2_inactivo_o_terminado_quieto(self):
        css = leer("style.css")
        r = sel_estado(css, "inactivo") + sel_estado(css, "terminado")
        self.assertTrue(r)
        self.assertFalse(any(re.search(r"animation(?!\s*:\s*none)", b) and "pj" in s for s, b in r))

    def test_r4_3_bocadillo_visible_solo_esperando_permiso(self):
        css = leer("style.css")
        r = [(s, b) for s, b in sel_estado(css, "esperando_permiso") if "bocadillo" in s]
        self.assertTrue(any(re.search(r"display\s*:\s*(?!none)", b) for s, b in r))
        self.assertTrue(any("animation" in b for s, b in r))

    def test_r4_3_bocadillo_contiene_exclamacion(self):
        css, html = leer("style.css"), leer("index.html")
        self.assertTrue(re.search(r'content\s*:\s*["\']!["\']', css)
                        or re.search(r'class="bocadillo"[^>]*>\s*!', html))

    def test_r4_3_bocadillo_con_texto_accesible(self):
        html = leer("index.html")
        self.assertTrue(re.search(r'bocadillo[^>]*aria-label=|bocadillo[^>]*>[^<]*(permiso|!)', html)
                        or re.search(r'bocadillo[^>]*>\s*<span class="[^"]*(sr|visually)[^"]*"', html))

    def test_r4_2_respeta_prefers_reduced_motion(self):
        css = leer("style.css")
        m = re.search(r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{(.*)", css, re.S)
        self.assertTrue(m)
        self.assertIn("animation", m.group(1))

    def test_r4_3_app_js_pone_estado_en_habitacion(self):
        js = leer("app.js")
        self.assertTrue(re.search(r"dataset\.estado|classList", js))

    def test_r4_3_funcion_titulo_con_prefijo(self):
        js = leer("app.js")
        self.assertRegex(js, r"function\s+titulo\s*\(")
        self.assertIn("(!)", js)
        self.assertIn("esperando_permiso", js)

    def test_r4_3_pintar_asigna_document_title(self):
        self.assertRegex(leer("app.js"), r"document\.title\s*=\s*titulo\(")


if __name__ == "__main__":
    unittest.main()
