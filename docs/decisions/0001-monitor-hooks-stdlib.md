# 0001. Monitor de agentes: hooks de Claude Code + Python estándar

- **Estado:** Propuesta (se acepta al aprobar la spec 001)

## Contexto
Para monitorizar los agentes de AgencIA (quién está activo, tokens, permisos) necesitamos datos de Claude Code. Además debe ser fácil de correr en local y no puede añadir dependencias sin aprobación.

## Decisión
- La fuente de eventos son los hooks de Claude Code. Un script (`monitor/hook.py`) añade una línea JSON por evento a `.agencia/state/monitor/events.jsonl` y siempre sale con código 0, sin escribir nada en stdout.
- Los tokens se leen de los transcripts JSONL que ya escribe Claude Code (`usage` de los mensajes de asistente). No se hacen llamadas a la API.
- El servidor está hecho solo con la librería estándar de Python (`http.server`) y escucha en `127.0.0.1`. El frontend es HTML/CSS/JS estático, sin build ni assets externos.

## Consecuencias
- Cero dependencias: se arranca con `python3 monitor/server.py`.
- Hay que registrar los hooks en `.claude/settings.json`, que está protegido, así que lo hace el humano una vez.
- Dependemos del formato de los eventos de hook y de los transcripts, que no son una API estable. Lo que se parsee debe tolerar campos que falten o líneas corruptas.
- Se actualiza por sondeo, no por push. En local es suficiente.
