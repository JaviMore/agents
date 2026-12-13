# Review spec 001: Monitor 8-bit (ronda 2)

`.agencia/bin/verify`: **VERIFY: OK** (147 tests en verde, tests sin modificar). El `ResourceWarning` de la ronda 1 ya no sale.

**Qué hace el cambio (ronda 2):** el README usa `$CLAUDE_PROJECT_DIR` en todos los hooks. `state.py` ya no borra la herramienta con eventos que no la traen, y trata como visitante cualquier evento con `agent_id` aunque `agent_type` venga vacío. Además, si un `SubagentStop` no trae `last_assistant_message`, `ultimo_estado` se saca del último mensaje de asistente de `agent_transcript_path` (función `_ultimo_mensaje`).

**Carga supuesta:** una persona, una pestaña, una sesión de Claude Code (S6). Los transcripts de subagente de esta sesión pesan entre 0,2 y 0,75 MB; el requisito admite hasta 20 MB.

## Estado de la ronda 1

| # | Hallazgo | Estado |
|---|----------|--------|
| 1 | README con rutas relativas | Resuelto (`monitor/README.md:26-105`) |
| 2 | Eventos sin herramienta la borran | Resuelto (`state.py:80`), con 3 tests en `test_review1.py` |
| 3 | `agent_type` vacío = orquestador | Resuelto (`state.py:65,72`), con 4 tests. La disputa del test se cerró: el fixture usa ya `session_id: "s"` |
| 4 | Test de rendimiento pequeño | Resuelto (`test_tokens.py:167-180`, más de 20 MB) |
| 5 | Generador de sprites | Resuelto con la nota de `style.css:1` |
| 6 | Test del README débil | Resuelto (`test_readme.py:36`) |
| 7 | Pipe abierto en `test_server` | Resuelto (`test_server.py:154-155`) |
| 8 | Comentarios `shortcut:` | Resuelto (`tokens.py:5`, `app.js:48`) |

## Debe arreglarse

1. **El respaldo de R3.3 nunca encuentra el `ESTADO:` en transcripts reales** (`monitor/state.py:33-50`), para el **implementer** (código) y el **tester** (fixture y test)
   - **Qué hace:** `_ultimo_mensaje` recorre el transcript, se queda con la última línea `type: assistant` y junta solo sus bloques `type: text`.
   - **Qué falla:** en este repo cada agente termina con una llamada a la herramienta `SubagentHandback`. Su `ESTADO:` va dentro de un bloque `tool_use`, en `input.message`, no en un bloque `text`. Lo he comprobado en los 5 transcripts de subagente de esta sesión (implementer, reviewer, tester): todos acaban así. Y en `events.jsonl`, ninguno de los 7 `SubagentStop` con `agent_type` relleno trae `last_assistant_message`. Así que el respaldo es el único camino real de R3.3, y siempre devuelve `""`. En el monitor, `ultimo_estado` nunca sale para los agentes de AgencIA. Segundo fallo, en la misma función: Claude Code escribe cada bloque de un mismo mensaje en su propia línea, con el mismo `message.id`. Si el mensaje final es `[text "ESTADO: OK", tool_use]`, la línea del `tool_use` pisa a la del texto y también se pierde.
   - **Arreglo:** en `_ultimo_mensaje`, juntar todos los bloques de las líneas que tienen el mismo `message.id` que la última (empezar de cero cuando cambia el id), y de cada bloque tomar `text` o, si es `tool_use`, `input.get("message")` cuando sea un string. Son unas 5 líneas en la misma función. El tester añade un fixture con la forma real: dos líneas de asistente con el mismo `id`, la primera con un `tool_use` `Edit` y la segunda con un `tool_use` `SubagentHandback` cuyo `input.message` lleva `ESTADO: DISPUTA_TEST`. El test pide `ultimo_estado == "DISPUTA_TEST"`. Y otro caso: texto con `ESTADO: OK` y después un `tool_use` en otra línea con el mismo id da `"OK"`.
   - **Si no se arregla:** R3.3 no se cumple con datos reales. Los fixtures actuales (`transcript_con_estado.jsonl`) acaban en un bloque `text`, una forma que estos agentes no producen, por eso los tests pasan.

## Debería

2. **El respaldo relee transcripts enteros en cada sondeo y sin caché** (`monitor/state.py:92-93`), para el **implementer**
   - **Qué hace:** cada `SubagentStop` sin `last_assistant_message` llama a `_ultimo_mensaje`, que lee y parsea todo el transcript. Se repite en cada petición a `/api/state`, cada 2 s.
   - **Qué falla:** según el hallazgo 1, esto pasa con todos los `SubagentStop` de AgencIA. Hoy son 7, de 0,2 a 0,75 MB, unos 3 MB parseados cada 2 s, y la cifra crece con cada invocación de la sesión. Un agente terminado ya no cambia su transcript, pero aun así se relee, cuando `tokens.py` ya tiene el mismo patrón de caché por mtime.
   - **Arreglo:** guardar el resultado en un dict `path -> (mtime_ns, texto)`, igual que `_cache` en `tokens.py:6-16`. Unas 4 líneas, sin test nuevo obligatorio.
   - **Si no se arregla:** en sesiones largas, con decenas de invocaciones, `/api/state` se acerca al límite de 500 ms sin que lo detecte el test de rendimiento, que no incluye `SubagentStop`.

## Opcional

3. **La spec no recoge el respaldo de R3.3** (`specs/001-monitor-8bit/spec.md:49`), para el **specker**/humano
   - **Qué hace:** R3.3 solo habla de `last_assistant_message`.
   - **Qué falla:** el código y 4 tests implementan un comportamiento (leer el transcript, el mensaje del evento tiene prioridad) que la spec no menciona.
   - **Arreglo:** una frase en R3.3: "si el evento no trae mensaje, se usa el último mensaje de asistente de `agent_transcript_path`, incluida la entrega final del agente".
   - **Si no se arregla:** el siguiente que lea la spec cree que el código hace de más y lo borra.

## No comprobado
- Animaciones y parpadeo del "!" (R4.2/R4.3): no tengo navegador.
- No he ejecutado `_ultimo_mensaje` contra los transcripts reales (mi rol no puede ejecutar python suelto). La conclusión del hallazgo 1 sale de leer el código y el final de los transcripts con `tail`/`grep`.

---

# Ronda 3

`.agencia/bin/verify`: **VERIFY: OK** (151 tests en verde, tests sin modificar).

**Qué hace el cambio (ronda 3):** `_ultimo_mensaje` (`monitor/state.py:36-74`) junta todas las líneas de asistente con el mismo `message.id` que la última, toma los bloques `text` y el `input.message` de los `tool_use`, y guarda el resultado en `_CACHE_MSG` por `mtime_ns`. El tester añade el fixture `transcript_subagente_handback.jsonl` (forma real: `Edit` y `SubagentHandback` en dos líneas con el mismo id) y 4 tests en `TestRonda3TranscriptReal`.

**Carga supuesta:** la misma de la ronda 2 (una persona, una sesión).

## Estado de la ronda 2

| # | Hallazgo | Estado |
|---|----------|--------|
| 1 | El respaldo de R3.3 no ve el `ESTADO:` del `SubagentHandback` | Resuelto. Código en `state.py:55-68`; tests `test_r3_3_estado_sale_del_handback_del_fixture_real` y `test_r3_3_texto_y_tool_use_con_el_mismo_id_en_lineas_distintas`. El fixture tiene la forma de un transcript real. Dato del orquestador: con el `events.jsonl` real salen `tester=OK`, `implementer=OK`, `reviewer=CAMBIOS`. |
| 2 | Relectura de transcripts en cada sondeo | Resuelto. Caché por mtime en `state.py:33,40-44,73`, con test que espía `open` (`test_r3_3_cache_por_mtime_no_relee_el_transcript`) y test de invalidación al cambiar el mtime. Ambos fallan si se quita o rompe la caché. |
| 3 | La spec no recoge el respaldo de R3.3 | Sigue abierto (`spec.md:49` sin cambios). Es Opcional y va al specker/humano; no bloquea. `impl-notes.md:40` sí lo documenta. |

## Debe arreglarse

Nada.

## Opcional

4. **Ningún test comprueba que se empieza de cero al cambiar el `message.id`** (`monitor/state.py:65-66`), para el **tester**
   - **Qué hace:** cuando cambia el id, `partes = []` borra el texto de mensajes anteriores.
   - **Qué falla:** si alguien borra esas dos líneas, los tests siguen en verde: el fixture tiene `ESTADO: ANTIGUO` en un mensaje anterior, pero el último `ESTADO:` es `DISPUTA_TEST`, y `m[-1]` lo elige igual. El caso que se rompería: un agente cuya entrega final no trae `ESTADO:` mostraría el `ESTADO:` de un mensaje antiguo, en vez de nada.
   - **Arreglo:** un test con un mensaje viejo `ESTADO: OK` y un último mensaje (otro id) sin `ESTADO:`; esperar `ultimo_estado` `None`.
   - **Si no se arregla:** un cambio futuro puede romper el reinicio sin que nadie lo note. El impacto es pequeño.

## Veredicto

**APROBADO.** Los dos hallazgos que tocaban código están resueltos y cubiertos por tests que fallan si se rompen. Lo que queda es opcional.

## No comprobado
- No he ejecutado `compute_state` contra el `events.jsonl` real (mi rol no puede ejecutar python suelto). Me fío del dato del orquestador, que coincide con lo que espera el código.
- Animaciones (R4.2/R4.3): sigo sin navegador.
