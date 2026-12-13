"""T13: sondeo en vivo, registro y "sin conexion" (R5.1-R5.4). Analisis estatico, sin runner JS.

Contrato para el implementer:
- index.html: un elemento id="registro" (lista/panel del registro), un elemento
  id="total-tokens" y un elemento id="sesion" (session_id).
- app.js: setInterval(..., <=2000) que vuelve a llamar a fetch('/api/state'); un unico
  bucle de sondeo (el fetch ya no solo al cargar); "sin conexión" en el catch y se borra
  al recibir respuesta; el registro se pinta con estado.eventos en el orden recibido
  (sin reverse/sort) y con textContent, nunca innerHTML; usa tokens_total y session_id.
"""
import os
import re
import unittest

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(n):
    with open(os.path.join(DIR, n), encoding="utf-8") as f:
        return f.read()


class TestVivo(unittest.TestCase):
    def test_r5_2_html_tiene_registro_total_y_sesion(self):
        h = leer("index.html")
        for i in ("registro", "total-tokens", "sesion"):
            self.assertRegex(h, r'id="%s"' % i)

    def test_r5_1_set_interval_de_2s_o_menos(self):
        js = leer("app.js")
        m = re.search(r"setInterval\([\s\S]*?,\s*(\d+)\s*\)\s*;", js)
        self.assertIsNotNone(m, "falta setInterval")
        self.assertLessEqual(int(m.group(1)), 2000)

    def test_r5_1_fetch_api_state_dentro_de_funcion_reutilizable(self):
        js = leer("app.js")
        self.assertRegex(js, r"setInterval\(\s*(\w+|function|\(\)\s*=>)")
        self.assertIn("/api/state", js)
        # el fetch no puede ser una sentencia suelta de nivel superior (solo al cargar)
        self.assertNotRegex(js, r"(?m)^fetch\(")

    def test_r5_3_sin_conexion_en_catch_y_se_limpia(self):
        js = leer("app.js")
        self.assertRegex(js, r"catch[\s\S]{0,200}sin conexión")
        # al llegar una respuesta buena el aviso se vacia (retoma sin recargar)
        self.assertRegex(js, r'aviso[\s\S]{0,80}=\s*""|aviso[\s\S]{0,80}=\s*\'\'')

    def test_r5_2_pinta_eventos_total_y_sesion(self):
        js = leer("app.js")
        for k in ("eventos", "tokens_total", "session_id", "registro", "total-tokens", "sesion"):
            self.assertIn(k, js)

    def test_r5_2_registro_conserva_orden_recibido(self):
        js = leer("app.js")
        self.assertNotRegex(js, r"\.reverse\(|\.sort\(")

    def test_r5_4_sin_innerhtml(self):
        js = leer("app.js")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write")
        self.assertIn("textContent", js)


if __name__ == "__main__":
    unittest.main()
