# Notas de exploración (T1)

- `transcript_path`: dentro de un subagente apunta al transcript de la sesión PADRE (`<session>.jsonl`), no al del subagente.
- `agent_transcript_path`: solo viene en `SubagentStop`; forma `.../<session>/subagents/agent-<agent_id>.jsonl`. Es la forma de localizar el transcript de cada subagente (guardarlo en el evento del hook).
- Los eventos de subagente se asocian por `agent_id`, además de por `agent_type`.
- Un mismo `message.id` aparece en varias líneas del transcript (una por bloque de contenido) con el mismo `usage`: T8 debe deduplicar por `message.id` para no contar tokens de más.
- `SubagentStop` de Explore puede no traer `last_assistant_message`; `agent_type` puede venir vacío.
- `PermissionRequest`: fixture sintético (no se capturó uno real).
