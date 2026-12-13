#!/usr/bin/env python3
"""Hook del monitor: anade una linea JSON por evento a events.jsonl. Nunca imprime ni falla."""
import json
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, ".agencia", "state", "monitor", "events.jsonl")
COPY = ("session_id", "hook_event_name", "agent_type", "agent_id", "transcript_path",
        "tool_name", "notification_type", "agent_transcript_path")
MAX_MSG = 1000


def resumen(ev):
    ti = ev.get("tool_input")
    if not isinstance(ti, dict):
        return ""
    for k in ("command", "file_path", "pattern", "path", "url", "description"):
        if isinstance(ti.get(k), str):
            return ti[k][:120]
    return ""


def build(ev):
    line = {"hora": datetime.now().isoformat(timespec="seconds")}
    line.update({k: ev[k] for k in COPY if k in ev})
    line["resumen"] = resumen(ev)
    msg = ev.get("last_assistant_message")
    if isinstance(msg, str):
        line["last_assistant_message"] = msg[-MAX_MSG:]  # ESTADO: va al final
    return line


def main():
    try:
        ev = json.load(sys.stdin)
        if not isinstance(ev, dict):
            return
        path = os.environ.get("AGENCIA_MONITOR_EVENTS") or DEFAULT
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(build(ev), ensure_ascii=False) + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    main()
