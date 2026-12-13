<!-- agencia:start -->
# AgencIA: desarrollo guiado por specs

Este proyecto usa un equipo de agentes. Flujo: `/feature <idea>` → specker → **humano aprueba la spec** → analister → por tarea: tester (rojo) → implementer (verde) → reviewer → giter abre el PR → **humano hace el merge**.

Reglas comunes para todos los agentes:
- El trabajo se pasa por ficheros en `specs/NNN-slug/` (ver `specs/README.md`), nunca pegando contenido largo en la conversación.
- Tests y lint siempre con `.agencia/bin/test` y `.agencia/bin/lint`.
- Nadie modifica tests salvo el tester. Nadie añade dependencias sin aprobación humana.
- Cada agente termina con su bloque `ESTADO:` corto. Nada de resúmenes largos.
- Un guardia (`.claude/hooks/guard.py`) bloquea lo que tu rol no puede tocar. Si te bloquea, no lo rodees: devuelve el estado que corresponda.

@.agencia/memory/shared.md
<!-- agencia:end -->
