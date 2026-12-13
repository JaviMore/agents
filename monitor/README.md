# Monitor 8-bit

Panel local que muestra la actividad de los agentes a partir de los hooks de Claude Code.

## Arrancar

```
python3 monitor/server.py            # http://127.0.0.1:8008
python3 monitor/server.py --port 9000
```

Abre la URL en el navegador. Solo usa la biblioteca estándar de Python.

## Registrar los hooks

Fusiona este bloque en `.claude/settings.json` (junto a `permissions`, `enabledPlugins`...). Si ya tienes una entrada `PreToolUse` con `guard.py`, **conservala** con su matcher y añade la de `monitor/hook.py` como entrada aparte, como abajo. No sustituyas el guardia.

```json
{
  "hooks": {
    "SubagentStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "SubagentStop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py\""
          }
        ]
      },
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "PermissionRequest": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "Notification": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/monitor/hook.py\""
          }
        ]
      }
    ]
  }
}
```

## Dónde quedan los eventos

`hook.py` añade cada evento a `.agencia/state/monitor/events.jsonl` (ignorado por git) y el servidor lo lee de ahí. Para usar otro fichero, define `AGENCIA_MONITOR_EVENTS=/ruta/events.jsonl` tanto para los hooks como para el servidor.
