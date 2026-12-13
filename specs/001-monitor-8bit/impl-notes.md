# Notas de implementación

## T1
- Añadido `monitor/NOTAS.md` con la conclusión de la exploración (transcript_path = padre, agent_transcript_path en SubagentStop, dedup por message.id). Sin código.

## T2
- `monitor/hook.py`: lee stdin, añade una línea JSON a `AGENCIA_MONITOR_EVENTS` (o `.agencia/state/monitor/events.jsonl`), crea el directorio, stdout vacío, siempre sale 0 (try/except global). `last_assistant_message` se recorta conservando la cola (ahí va `ESTADO:`). El resumen ya usa command/file_path/pattern y 120 chars (adelanta T3/T4).

## T5
- `monitor/state.py`: `compute_state` lee eventos (ignora líneas corruptas), toma la sesión del evento más reciente y devuelve 8 entradas; Start/Stop mínimo para activo/inactivo. El resto es T6.

## T6
- `monitor/state.py`: campos completos por agente; sin agent_type -> orquestador, desconocido -> visitantes; invocaciones = SubagentStart; herramienta/hora del ultimo evento.

## T7
- `monitor/state.py`: PermissionRequest/Notification permission_prompt -> esperando_permiso (cualquier otro evento del agente lo vuelve a activo); SubagentStop -> terminado y `ultimo_estado` = ultima linea `ESTADO:` de last_assistant_message; visitantes sigue activo mientras algun visitante (agent_id) no haya parado.

## T8 tokens
- `monitor/tokens.py`: `leer_tokens(path)`, dedup por `message.id`, cache por `mtime_ns` (dict en memoria), inexistente -> ceros.
- `monitor/state.py`: recoge un transcript por (agente, agent_id) (explicito o derivado `<dir>/<session>/subagents/agent-<id>.jsonl`; orquestador por `transcript_path` de eventos sin `agent_type`) y suma `tokens` y `tokens_detalle`.

## T9
- `monitor/state.py`: `compute_state` añade `session_id` (8 chars), `tokens_total` y `eventos` (últimos 20, recientes primero). Orquestador (sin agent_type): `Stop` -> inactivo, cualquier otro evento (salvo permiso) -> activo.

## T10
- `monitor/server.py`: ThreadingHTTPServer en 127.0.0.1, `/api/state` (compute_state, lee AGENCIA_MONITOR_EVENTS en cada peticion), estaticos por comparacion literal con lista fija (sin decodificar la ruta, asi no hay traversal). Como script inserta la raiz en sys.path para los imports.

## T11
index.html (8 habitaciones estaticas, data-estado en cada una, .pj/.bocadillo/.mesa listos para T12), style.css (pixel art box-shadow), app.js (pintar(estado) escribe estado/tokens/title/aria-label; un fetch al cargar, T13 anade sondeo; "sin conexion" minimo en catch).

## T12
- style.css reescrito: pixel art con box-shadow (sprite, mesa con monitor), habitacion con pared de ladrillo y suelo de baldosas por gradientes, color por agente via `--c`, tipografia pixelada con CSS puro, estados activo/inactivo/terminado/esperando_permiso, bocadillo "!" y reduced-motion.
- app.js: `titulo()` con prefijo "(!)"; `pintar` asigna document.title. index.html: bocadillo con role=img y aria-label.

## T13
- app.js: `sondear()` (fetch + limpia aviso + pintar + registro) cada 2000 ms; catch -> "sin conexión". index.html: #sesion, #total-tokens, #registro (ul). style.css: estilo 8-bit del registro/aviso. Orden de eventos tal cual (textContent, sin sort).
T14: monitor/README.md creado (bloque hooks fusionable con guard.py).

## Revision 1
- README: comandos con `"$CLAUDE_PROJECT_DIR/..."` (hallazgo 1). state.py: `herramienta` solo se actualiza si el evento trae tool_name (2); agent_id sin agent_type = visitante, orquestador = sin agent_id (3); `ultimo_estado` cae al ultimo mensaje de asistente de agent_transcript_path si el Stop no trae mensaje (R3.3).
- Comentarios `shortcut:` en tokens.py y app.js; style.css indica que los sprites se editan a mano (sin generador).
- DISPUTA: test_r3_7_agent_id_con_agent_type_vacio_es_visitante_no_orquestador (test_review1.py:71) usa session_id "s" para el PreToolUse y el session_id real del fixture para el Stop; R3.8 solo cuenta la sesion mas reciente, asi que el orquestador queda "inactivo" y el assert "activo" es imposible.

## Pasada visual 8-bit (T12/T13)
- style.css regenerado: sprites 16x16 (celdas 4px, box-shadow) por rol, fantasma para visitantes; suelo de baldosas visible (capas de pared sin repeat); estanterias/lampara/planta/cables en .escena::before/::after; marco doble inset; ojos y Zzz segun estado. HTML y JS sin cambios.

## Ronda 3 (transcript real)
- state.py `_ultimo_mensaje`: junta bloques de todas las lineas con el mismo message.id del ultimo mensaje de asistente; toma `text` e `input.message` de tool_use (SubagentHandback); cache por path -> (mtime_ns, texto).
