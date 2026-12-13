# Spec 001: Monitor 8-bit de los agentes

- **Estado:** Aprobada <!-- Borrador | Aprobada (solo el humano la aprueba) -->
- **Fecha:** 2026-12-13
- **Mapa:** —

## Problema
Cuando el orquestador lanza a specker, tester, implementer, etc., el humano solo ve la conversación principal. No sabe qué agente está trabajando, cuántos tokens lleva gastados cada uno ni si alguno está parado esperando un permiso.

## Objetivo
Con un solo comando, el humano abre en el navegador una oficina 8-bit con una habitación por agente. Ahí ve, casi en tiempo real, quién está activo, cuántos tokens lleva cada uno y quién espera un permiso.

## Supuestos
- S1. Los datos salen de los **hooks de Claude Code**: un script que añade una línea JSON por evento a un fichero local. Los tokens salen de los transcripts JSONL que Claude Code ya escribe (`transcript_path`). No se toca la API de Anthropic. (ADR 0001)
- S2. Stack: **Python 3 solo con la librería estándar** (servidor `http.server`) y una página HTML/CSS/JS sin framework ni paso de build. No hay dependencias nuevas, así que no hace falta aprobarlas.
- S3. Todo el código vive en `monitor/` en la raíz del repo. El fichero de eventos va en `.agencia/state/monitor/events.jsonl`, que ya está en `.gitignore`.
- S4. Los agentes conocidos son los 6 de `.claude/hooks/policy.json` (specker, analister, tester, implementer, reviewer, giter) más el **orquestador**, que son los eventos sin `agent_type`. Cualquier otro tipo de agente (Explore, general-purpose...) aparece en una habitación compartida, "Visitantes".
- S5. Se monitoriza una sola sesión de Claude Code a la vez: la que tenga el evento más reciente. Las demás se ignoran.
- S6. Solo para uso local y para un único usuario. El servidor escucha solo en `127.0.0.1`, sin autenticación.
- S7. Registrar los hooks en `.claude/settings.json` lo hace el humano, porque ese fichero está protegido. El implementer deja el bloque listo para copiar en `monitor/README.md`.
- S8. El aspecto 8-bit se hace con CSS o canvas y píxeles dibujados en código. No hay imágenes ni fuentes externas ni nada que se descargue de internet.

## Requisitos

### R1. Captura de eventos
Un script de hook (`monitor/hook.py`) recibe el evento de Claude Code por stdin y lo añade como una línea JSON a `.agencia/state/monitor/events.jsonl`. Cada línea lleva: hora, `session_id`, `hook_event_name`, `agent_type`/`agent_id` si vienen, `transcript_path`, nombre de la herramienta y un resumen corto de su entrada.

**Criterios de aceptación**
- R1.1 Dado un evento `PreToolUse` válido por stdin, cuando se ejecuta el hook, entonces se añade al fichero exactamente una línea JSON con los campos de arriba y el script sale con código 0.
- R1.2 Dado un evento cuya entrada de herramienta mide más de 120 caracteres (p. ej. un `Write` con contenido largo), cuando se registra, entonces el resumen guardado mide como mucho 120 caracteres y nunca incluye el campo `content` completo.
- R1.3 Dado un stdin vacío o con JSON inválido, o un directorio de estado que no existe, cuando se ejecuta el hook, entonces sale con código 0 sin lanzar excepción y no bloquea a Claude Code. Crea el directorio si falta.
- R1.4 Dado cualquier evento, cuando se ejecuta el hook, entonces no escribe nada en stdout, para no inyectar contexto ni decisiones en Claude Code.

### R2. Arranque local con un comando
`python3 monitor/server.py` arranca el servidor y sirve la página y un endpoint JSON de estado.

**Criterios de aceptación**
- R2.1 Dado el repo clonado y Python 3 instalado, cuando se ejecuta `python3 monitor/server.py`, entonces escucha en `127.0.0.1:8008` y muestra en consola la URL que hay que abrir.
- R2.2 Dado `--port 9000`, cuando arranca, entonces escucha en ese puerto.
- R2.3 Dado el servidor arrancado, cuando se pide `GET /api/state`, entonces responde 200 con JSON que tiene una entrada por agente (ver R3).
- R2.4 Dado que el fichero de eventos todavía no existe, cuando se pide `/api/state`, entonces responde 200 con los 7 agentes en estado `inactivo` y 0 tokens.

### R3. Estado de cada agente
A partir de los eventos de la sesión vigente, el servidor calcula para cada agente: estado, herramienta en curso o la última, hora de la última actividad, número de veces que se ha lanzado, la línea `ESTADO:` de su último cierre y sus tokens.

**Criterios de aceptación**
- R3.1 Dado un `SubagentStart` de `tester` sin `SubagentStop` después, cuando se calcula el estado, entonces `tester` está `activo`.
- R3.2 Dado un `PermissionRequest` (o un `Notification` con `notification_type` = `permission_prompt`) de `implementer`, y ningún `PostToolUse`, `PreToolUse` ni fin posterior de ese agente, cuando se calcula el estado, entonces `implementer` está `esperando_permiso`. Se ve también qué herramienta pide.
- R3.3 Dado un `SubagentStop` de `reviewer` cuyo `last_assistant_message` contiene `ESTADO: CAMBIOS`, cuando se calcula el estado, entonces `reviewer` está `terminado` y su último estado es `CAMBIOS`.
- R3.4 Dado un agente sin eventos en la sesión vigente, entonces está `inactivo`, con 0 invocaciones y 0 tokens.
- R3.5 Dados dos `SubagentStart` de `tester` en la sesión, cuando se calcula, entonces sus invocaciones son 2.
- R3.6 Dado el transcript de un agente con mensajes de asistente que llevan `usage`, cuando se calculan sus tokens, entonces muestra por separado entrada, salida y caché (suma de `cache_creation_input_tokens` + `cache_read_input_tokens`) y el total es la suma de los tres.
- R3.7 Dado un evento con un `agent_type` que no está entre los 6 conocidos, entonces cuenta en "Visitantes" y no crea una habitación nueva.
- R3.8 Dados eventos de dos `session_id` distintos, entonces solo cuentan los de la sesión con el evento más reciente.
- R3.9 Dada una línea corrupta en el fichero de eventos o un transcript que no existe, entonces se ignora y el resto del estado se calcula igual.

### R4. Oficina 8-bit
La página muestra una oficina en estilo 8-bit con una habitación o mesa por cada agente conocido, más el orquestador y "Visitantes". Cada habitación tiene un personaje pixelado, el nombre del agente, su estado en texto y sus tokens.

**Criterios de aceptación**
- R4.1 Dada la página abierta, entonces hay 8 habitaciones con el nombre visible: orquestador, los 6 agentes y Visitantes.
- R4.2 Dado un agente `activo`, entonces su personaje está animado en su mesa y la habitación está iluminada. Dado uno `inactivo` o `terminado`, entonces el personaje está quieto o "dormido".
- R4.3 Dado un agente `esperando_permiso`, entonces sale un bocadillo "!" que parpadea sobre su personaje y el título de la pestaña empieza por "(!)".
- R4.4 Dado cualquier agente, entonces su estado también aparece como texto (no solo como color o animación) y se lee con lector de pantalla.
- R4.5 Dada cualquier habitación, entonces muestra los tokens totales del agente. Al pasar el ratón o hacer foco se ven entrada/salida/caché, la última herramienta, la última actividad y el último `ESTADO:`.
- R4.6 Dada la página, entonces se renderiza sin ninguna petición a dominios externos.

### R5. Actualización en vivo y registro
La página se actualiza sola y muestra un registro de los últimos eventos y los tokens totales de la sesión.

**Criterios de aceptación**
- R5.1 Dado que se añade un evento nuevo al fichero, cuando pasan como mucho 3 segundos, entonces la página lo refleja sin recargar.
- R5.2 Dada la sesión vigente, entonces la página muestra el total de tokens de todos los agentes y el `session_id` abreviado.
- R5.3 Dada la página, entonces un panel lista los últimos 20 eventos (hora, agente, tipo, herramienta), el más reciente arriba.
- R5.4 Dado que el servidor se cae, cuando falla el sondeo, entonces la página muestra "sin conexión" y vuelve sola cuando el servidor regresa.

## Requisitos no funcionales
- El hook tarda menos de 100 ms por evento y no hace red.
- `/api/state` responde en menos de 500 ms con 10 000 eventos y transcripts de hasta 20 MB. Se puede cachear por fecha de modificación.
- Seguridad: escuchar solo en `127.0.0.1` y no servir ficheros fuera de `monitor/` (sin path traversal). Los resúmenes de las herramientas van truncados (R1.2) para no copiar secretos enteros al fichero de eventos.
- Funciona en las versiones actuales de Chrome y Firefox.

## Fuera de alcance (backlog V2)
- Progreso de la feature (spec aprobada, tabla de tareas de `tasks.md`, PR) en la oficina: aporta mucho, pero obliga a parsear ficheros de specs. Mejor como feature aparte.
- Ver varias sesiones a la vez o un histórico de sesiones pasadas: con la sesión vigente basta para monitorizar.
- Coste en dólares por agente: los precios cambian y hace falta saber qué modelo usa cada agente.
- Aprobar o denegar permisos desde la web: es un riesgo de seguridad y cambia el modelo de puertas humanas.
- Sonidos 8-bit y avisos del sistema: estaría bien, pero no hace falta para monitorizar.
- Un script que instale los hooks solo: `.claude/` está protegido y basta con el bloque en el README.
- Push por SSE/WebSocket en vez de sondeo: con sondear cada 2 s basta en local.

## Preguntas abiertas
Ninguna. Todas resueltas por el humano el 2026-12-13 (los supuestos S1–S8 también quedan confirmados):
- P1. Runner de tests → **Resuelta: `unittest` de la librería estándar.** El humano ya puso `"test": "python3 -m unittest discover -s monitor/tests -t ."` en `.agencia/config.json`. Los tests viven en `monitor/tests/`.
- P2. ¿Una sesión o varias? → **Resuelta: solo la sesión más reciente** (S5, R3.8).
- P3. Puerto por defecto → **Resuelta: 8008, cambiable con `--port`** (R2.1, R2.2).
- P4. Agentes ajenos a AgencIA → **Resuelta: habitación compartida "Visitantes"** (S4, R3.7, R4.1).

## Notas técnicas
- Hooks útiles: `SubagentStart`, `SubagentStop` (trae `last_assistant_message`), `PreToolUse`, `PostToolUse`, `PermissionRequest`, `Notification` (`permission_prompt`), `Stop`, `UserPromptSubmit`. Los campos `agent_type`/`agent_id` solo vienen dentro de un subagente, que es lo mismo que ya usa `guard.py`.
- **Riesgo que hay que comprobar en la primera tarea:** no está claro si, dentro de un subagente, `transcript_path` apunta al transcript del subagente o al de la sesión padre. Si apunta al padre, los tokens por subagente se sacan de sus transcripts propios (en versiones recientes viven bajo el directorio de la sesión, en `subagents/`). El analister debe poner una tarea de exploración con un evento real capturado como fixture.
- El hook ya existente (`guard.py`) no se toca. Los hooks del monitor se añaden junto a él en `settings.json`, lo hace el humano (S7).
- `.agencia/state/` está ignorado por git: los eventos nunca se commitean.
- ADR relacionado: `docs/decisions/0001-monitor-hooks-stdlib.md`.
