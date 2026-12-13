# Tareas de la spec 001: Monitor 8-bit de los agentes

Runner: `unittest` (`.agencia/bin/test`), tests en `monitor/tests/`, fixtures en `monitor/tests/fixtures/`. Solo librería estándar: ninguna tarea añade dependencias.
Limitación: no hay runner de JS. La lógica del front se mantiene mínima y los tests de R4/R5 comprueban el HTML/CSS/JS estáticamente (ids, `data-*`, clases, ausencia de URLs externas). La animación y el parpadeo los confirma el reviewer a mano en el navegador.

| Tarea | Criterios | Depende de | Estado |
|---|---|---|---|
| T1 | (riesgo transcript_path) | — | Hecha |
| T2 | R1.1, R1.4 | — | Hecha |
| T3 | R1.2 | T2 | Hecha |
| T4 | R1.3 | T2 | Hecha |
| T5 | R3.8, R3.9 (eventos), R2.4 (base) | T2 | Hecha |
| T6 | R3.1, R3.4, R3.5, R3.7 | T5 | Hecha |
| T7 | R3.2, R3.3 | T6 | Hecha |
| T8 | R3.6, R3.9 (transcript) | T1, T6 | Hecha |
| T9 | R5.2, R5.3 (datos) | T8 | Hecha |
| T10 | R2.1, R2.2, R2.3, R2.4 | T9 | Hecha |
| T11 | R4.1, R4.4, R4.5, R4.6 | T10 | Hecha |
| T12 | R4.2, R4.3 | T11 | Hecha |
| T13 | R5.1, R5.2, R5.3, R5.4 (UI) | T12 | Hecha |
| T14 | S7 (README con hooks) | T2 | Hecha |

## T1. Exploración: fixtures reales y `transcript_path` de subagente
- **Criterios:** ninguno directo; despeja el riesgo de las Notas técnicas para T8.
- **Tests esperados:** `monitor/tests/test_fixtures.py`: cada fixture es JSON válido y tiene `hook_event_name`, `session_id`, `transcript_path`; el fixture de `SubagentStop` trae `agent_type` y `last_assistant_message`; hay un transcript JSONL de ejemplo con mensajes de asistente con `usage`.
- **Ficheros probables:** `monitor/tests/fixtures/*.json`, `monitor/tests/fixtures/transcript_*.jsonl`, `monitor/NOTAS.md` (conclusión).
- **Dependencias nuevas:** ninguna.
- **Notas:** capturar eventos reales (volcando stdin de un hook temporal) de `SubagentStart/Stop`, `PreToolUse`, `PermissionRequest`. Anotar en `monitor/NOTAS.md` si `transcript_path` dentro de un subagente apunta al padre o al propio (`subagents/`) y cómo localizar el transcript de cada agente. Si hace falta que el humano registre un hook temporal en `settings.json`, devolver BLOQUEADO y pedirlo. Retirar secretos de los fixtures.

## T2. Hook: añade una línea JSON y no imprime nada
- **Criterios:** R1.1, R1.4
- **Tests esperados:** `monitor/tests/test_hook.py`, ejecutando `hook.py` por subproceso con stdin y un directorio de estado temporal (variable de entorno o argumento para la ruta): un `PreToolUse` produce exactamente 1 línea JSON con hora, `session_id`, `hook_event_name`, `agent_type`/`agent_id`, `transcript_path`, `tool_name`, resumen; código 0; dos ejecuciones dan 2 líneas; stdout vacío.
- **Ficheros probables:** `monitor/hook.py`, `monitor/tests/test_hook.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** ruta por defecto `.agencia/state/monitor/events.jsonl` relativa a la raíz del repo; sobreescribible para tests. Incluir `last_assistant_message` recortado en `SubagentStop` y `notification_type`/`tool_name` en `PermissionRequest`/`Notification` (las necesitan R3.2 y R3.3). Sin red, arranque rápido (<100 ms).

## T3. Hook: resumen truncado a 120 caracteres
- **Criterios:** R1.2
- **Tests esperados:** en `test_hook.py`: un `Write` con `content` de 5000 caracteres genera un resumen de ≤120 caracteres y el contenido completo no aparece en el fichero; entrada corta se guarda sin cortar.
- **Ficheros probables:** `monitor/hook.py`, `monitor/tests/test_hook.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** preferir campos útiles (`command`, `file_path`, `pattern`) antes que serializar todo; nunca `content`/`new_string`.

## T4. Hook: tolerante a fallos
- **Criterios:** R1.3
- **Tests esperados:** en `test_hook.py`: stdin vacío, JSON inválido y JSON que no es objeto salen con 0, sin traceback y sin stdout; el directorio de estado inexistente se crea y se escribe la línea.
- **Ficheros probables:** `monitor/hook.py`, `monitor/tests/test_hook.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** capturar excepciones en el `main`; también si el directorio no es escribible (salir con 0).

## T5. Lectura de eventos y sesión vigente
- **Criterios:** R3.8, R3.9 (líneas corruptas), R2.4 (sin fichero: 7 agentes inactivos)
- **Tests esperados:** `monitor/tests/test_state.py` sobre `compute_state(events_path)`: dos `session_id` solo cuentan los de la sesión con evento más reciente; una línea corrupta se ignora; fichero inexistente devuelve los 7 agentes (orquestador + 6 + Visitantes según R4.1) en `inactivo` y 0 tokens.
- **Ficheros probables:** `monitor/state.py`, `monitor/tests/test_state.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** los agentes conocidos se leen de una constante (los 6 de `.claude/hooks/policy.json`). Contar: orquestador + 6 + Visitantes = 8 entradas; la spec dice "7 agentes" en R2.4: el test debe fijar la interpretación (7 agentes reales + Visitantes aparte) y reflejarla igual en R4.1. Cachear por mtime puede esperar a T8.

## T6. Estado base por agente
- **Criterios:** R3.1, R3.4, R3.5, R3.7
- **Tests esperados:** en `test_state.py`: `SubagentStart` de tester sin stop → `activo`; sin eventos → `inactivo`, 0 invocaciones; 2 starts → invocaciones 2; `agent_type` desconocido (Explore) cuenta en Visitantes y no aparece una clave nueva; eventos sin `agent_type` van al orquestador; herramienta en curso/última y hora de última actividad.
- **Ficheros probables:** `monitor/state.py`, `monitor/tests/test_state.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** campos de salida: `estado`, `herramienta`, `ultima_actividad`, `invocaciones`, `ultimo_estado`, `tokens`. Mantener la función de estado pura sobre una lista de eventos.

## T7. Permiso pendiente y cierre con `ESTADO:`
- **Criterios:** R3.2, R3.3
- **Tests esperados:** en `test_state.py`: `PermissionRequest` (y `Notification` con `permission_prompt`) sin eventos posteriores del agente → `esperando_permiso` con la herramienta pedida; un `PostToolUse`/`PreToolUse`/stop posterior lo saca de ahí; `SubagentStop` con `ESTADO: CAMBIOS` → `terminado` y `ultimo_estado` = `CAMBIOS`; sin línea `ESTADO:` → `ultimo_estado` vacío.
- **Ficheros probables:** `monitor/state.py`, `monitor/tests/test_state.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** extraer `ESTADO:` con una regex sobre `last_assistant_message`.

## T8. Tokens desde transcripts
- **Criterios:** R3.6, R3.9 (transcript inexistente)
- **Tests esperados:** `monitor/tests/test_tokens.py`: transcript con varios mensajes de asistente → entrada, salida y caché (`cache_creation_input_tokens` + `cache_read_input_tokens`) por separado, total = suma; líneas corruptas o sin `usage` se ignoran; transcript que no existe → 0 y el resto del estado se calcula; el resultado se cachea por mtime (segunda lectura sin cambios no reabre el fichero, comprobable con un contador/parche); caso de 10 000 eventos y transcript grande en <500 ms (test de humo).
- **Ficheros probables:** `monitor/tokens.py`, `monitor/state.py`, `monitor/tests/test_tokens.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** usar la conclusión de T1 para localizar el transcript de cada agente. Si los mensajes se duplican por streaming, deduplicar por `message.id` (comprobar con el fixture de T1).

## T9. Total de sesión y registro de eventos en el estado
- **Criterios:** R5.2 (datos), R5.3 (datos)
- **Tests esperados:** en `test_state.py`: `compute_state` devuelve `session_id` abreviado (primeros 8 caracteres), total de tokens de todos los agentes y `eventos` con los últimos 20 (hora, agente, tipo, herramienta), el más reciente primero; con menos de 20 devuelve los que haya.
- **Ficheros probables:** `monitor/state.py`, `monitor/tests/test_state.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** el evento sin `agent_type` se muestra como "orquestador"; el desconocido como "visitantes".

## T10. Servidor HTTP local
- **Criterios:** R2.1, R2.2, R2.3, R2.4
- **Tests esperados:** `monitor/tests/test_server.py`: arrancar el servidor en puerto libre (0/efímero) en un hilo; `GET /api/state` → 200 JSON con una entrada por agente; sin fichero de eventos → agentes `inactivo` y 0 tokens; `--port 9000` se parsea; bind a `127.0.0.1`; mensaje de arranque con la URL; `GET /` sirve `index.html`; `GET /../README.md` y `/%2e%2e/...` → 404/403 (sin path traversal); solo sirve ficheros de `monitor/` en una lista de permitidos (`index.html`, `app.js`, `style.css`).
- **Ficheros probables:** `monitor/server.py`, `monitor/tests/test_server.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** `http.server.ThreadingHTTPServer`, puerto por defecto 8008, `argparse`. Servir solo desde una lista fija de estáticos, no `SimpleHTTPRequestHandler` abierto.

## T11. Página: habitaciones, texto de estado, detalle, sin red externa
- **Criterios:** R4.1, R4.4, R4.5, R4.6
- **Tests esperados:** `monitor/tests/test_page.py` (parseo con `html.parser` y búsqueda en texto): `index.html` contiene 8 habitaciones con nombre visible (orquestador, los 6 agentes, Visitantes); cada una tiene un elemento de estado en texto y uno de tokens; el detalle (entrada/salida/caché, herramienta, última actividad, `ESTADO:`) está en `title`/`aria-*`/contenido accesible y la habitación es enfocable (`tabindex`); ni HTML, CSS ni JS contienen `http://`/`https://`/`//cdn` ni `@import url` ni `@font-face` remotos.
- **Ficheros probables:** `monitor/index.html`, `monitor/style.css`, `monitor/app.js`.
- **Dependencias nuevas:** ninguna.
- **Notas:** las habitaciones pueden estar en el HTML estático y el JS solo rellena texto. Región `aria-live="polite"` para los cambios de estado. Personajes con `box-shadow`/canvas, sin imágenes.

## T12. Animación y bocadillo "!"
- **Criterios:** R4.2, R4.3
- **Tests esperados:** `test_page.py`: el CSS define clases por estado (`activo`, `inactivo`/`terminado`, `esperando_permiso`) con `@keyframes` de animación y de parpadeo y una regla de iluminación de habitación; el CSS respeta `prefers-reduced-motion`; `app.js` pone la clase de estado en la habitación y antepone `(!)` a `document.title` cuando hay algún agente esperando permiso (comprobación estática de la función que calcula el título, extraída para poder leerla). Verificación visual a cargo del reviewer.
- **Ficheros probables:** `monitor/style.css`, `monitor/app.js`, `monitor/index.html`.
- **Dependencias nuevas:** ninguna.
- **Notas:** el "!" también debe tener texto accesible (R4.4 ya cubre el estado en texto).

## T13. Sondeo en vivo, registro y "sin conexión"
- **Criterios:** R5.1, R5.2, R5.3, R5.4 (UI)
- **Tests esperados:** `test_page.py`: `index.html` tiene el panel de registro, el total de tokens y el `session_id`; `app.js` hace `fetch('/api/state')` con un `setInterval` ≤ 2000 ms (≤3 s exigido por R5.1), muestra "sin conexión" en el `catch` y retoma sin recargar; el registro se pinta en el orden recibido (más reciente arriba). Un test de integración en `test_server.py` comprueba que, tras añadir una línea al fichero de eventos, la siguiente respuesta de `/api/state` la incluye.
- **Ficheros probables:** `monitor/app.js`, `monitor/index.html`, `monitor/style.css`, `monitor/tests/test_page.py`, `monitor/tests/test_server.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** escribir con `textContent`, nunca `innerHTML`, los datos de eventos (vienen de entradas de herramientas).

## T14. README con el bloque de hooks
- **Criterios:** S7 (sin criterio R; tarea de entrega)
- **Tests esperados:** `monitor/tests/test_readme.py`: `monitor/README.md` existe, contiene un bloque JSON válido con los hooks `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUse`, `PermissionRequest`, `Notification`, `Stop`, `UserPromptSubmit` apuntando a `monitor/hook.py`, y la orden `python3 monitor/server.py`.
- **Ficheros probables:** `monitor/README.md`, `monitor/tests/test_readme.py`.
- **Dependencias nuevas:** ninguna.
- **Notas:** el implementer no toca `.claude/settings.json`; el humano pega el bloque.

## Trazabilidad
| Criterio | Tarea |
|---|---|
| R1.1 | T2 |
| R1.2 | T3 |
| R1.3 | T4 |
| R1.4 | T2 |
| R2.1 | T10 |
| R2.2 | T10 |
| R2.3 | T10 |
| R2.4 | T5, T10 |
| R3.1 | T6 |
| R3.2 | T7 |
| R3.3 | T7 |
| R3.4 | T6 |
| R3.5 | T6 |
| R3.6 | T8 |
| R3.7 | T6 |
| R3.8 | T5 |
| R3.9 | T5, T8 |
| R4.1 | T11 |
| R4.2 | T12 |
| R4.3 | T12 |
| R4.4 | T11 |
| R4.5 | T11 |
| R4.6 | T11 |
| R5.1 | T13 |
| R5.2 | T9, T13 |
| R5.3 | T9, T13 |
| R5.4 | T13 |
