# Specs

Una carpeta por feature: `specs/NNN-slug/`, numeradas en orden (001, 002...). Cuando una petición abarca varios módulos, Specker primero escribe un mapa de capacidades en `specs/maps/<slug>.md` y luego se hace una feature por módulo.

| Fichero | Lo escribe | Contenido |
|---|---|---|
| `spec.md` | Specker (lo aprueba el humano) | Qué y por qué, con criterios de aceptación |
| `tasks.md` | Analister | Tareas pequeñas y trazabilidad |
| `test-report.md` | Tester | Tests por criterio y prueba del rojo |
| `impl-notes.md` | Implementer | Qué cambió y por qué |
| `review.md` | Reviewer | Hallazgos y veredicto |
| `pr.md` | Giter | Descripción del pull request |

Estos ficheros son la memoria compartida de cada feature: los agentes se pasan el trabajo a través de ellos, no por conversación.
