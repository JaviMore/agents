"""Estado de los agentes a partir de events.jsonl (T5: lectura y sesion vigente)."""
import json
import os
import re

from .tokens import leer_tokens

AGENTES = ("orquestador", "specker", "analister", "tester", "implementer",
           "reviewer", "giter", "visitantes")


def leer_eventos(path):
    """Eventos validos; ignora lineas corruptas o que no son objetos (R3.9)."""
    try:
        with open(path, encoding="utf-8") as f:
            lineas = f.readlines()
    except OSError:
        return []
    out = []
    for l in lineas:
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("hora"), str):
            out.append(e)
    return out


ESTADO_RE = re.compile(r"^ESTADO:\s*(\S+)", re.M)


_CACHE_MSG = {}  # path -> (mtime_ns, texto)


def _ultimo_mensaje(path):
    """Texto del ultimo mensaje de asistente ('' si no hay o no se lee). Junta las lineas con
    el mismo message.id; toma `text` y el input.message de los tool_use (SubagentHandback)."""
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return ""
    if path in _CACHE_MSG and _CACHE_MSG[path][0] == mt:
        return _CACHE_MSG[path][1]
    mid, partes = None, []
    try:
        with open(path, encoding="utf-8") as f:
            for l in f:
                try:
                    o = json.loads(l)
                    m = o["message"]
                    if o["type"] != "assistant":
                        continue
                    c = m["content"]
                    nuevos = [c] if isinstance(c, str) else []
                    for b in ([] if isinstance(c, str) else c):
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text":
                            nuevos.append(b.get("text", ""))
                        elif b.get("type") == "tool_use" and isinstance(b.get("input"), dict) \
                                and isinstance(b["input"].get("message"), str):
                            nuevos.append(b["input"]["message"])
                    i = m.get("id")
                    if i is None or i != mid:
                        partes = []
                    mid = i
                    partes += nuevos
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    except OSError:
        return ""
    _CACHE_MSG[path] = (mt, "\n".join(partes))
    return _CACHE_MSG[path][1]


def compute_state(events_path):
    eventos = leer_eventos(events_path)
    agentes = {k: {"estado": "inactivo", "herramienta": None, "ultima_actividad": None,
                       "invocaciones": 0, "ultimo_estado": None, "tokens": 0,
                       "tokens_detalle": {"entrada": 0, "salida": 0, "cache": 0}} for k in AGENTES}
    recientes = []
    rutas = {}  # (agente, agent_id) -> transcript
    abiertos = set()  # visitantes con Start sin Stop (R3.7)
    if eventos:
        sesion = max(eventos, key=lambda e: e["hora"]).get("session_id")  # R3.8
        for e in sorted((e for e in eventos if e.get("session_id") == sesion),
                        key=lambda e: e["hora"]):
            tipo = e.get("agent_type") or ("visitantes" if e.get("agent_id") else "orquestador")  # R3.7
            clave = tipo if tipo in agentes else "visitantes"
            a = agentes[clave]
            recientes.append({"hora": e["hora"], "agente": clave,
                              "tipo": e.get("hook_event_name"), "herramienta": e.get("tool_name")})
            ev = e.get("hook_event_name")
            tp, aid = e.get("transcript_path"), e.get("agent_id")
            if not aid:
                if tp:
                    rutas[("orquestador", None)] = tp
            elif e.get("agent_transcript_path"):
                rutas[(tipo, aid)] = e["agent_transcript_path"]
            elif tp and aid and (tipo, aid) not in rutas:
                base, _ = os.path.splitext(tp)
                rutas[(tipo, aid)] = os.path.join(base, "subagents", "agent-%s.jsonl" % aid)
            if e.get("tool_name"):
                a["herramienta"] = e["tool_name"]
            a["ultima_actividad"] = e["hora"]
            if ev == "SubagentStart":
                a["estado"] = "activo"
                a["invocaciones"] += 1
                if a is agentes["visitantes"]:
                    abiertos.add(e.get("agent_id") or tipo)
            elif ev == "SubagentStop":
                abiertos.discard(e.get("agent_id") or tipo)
                a["estado"] = "terminado"
                m = ESTADO_RE.findall(e.get("last_assistant_message") or "")  # R3.3
                if not m and e.get("agent_transcript_path"):
                    m = ESTADO_RE.findall(_ultimo_mensaje(e["agent_transcript_path"]))
                if m:
                    a["ultimo_estado"] = m[-1]
            elif ev == "PermissionRequest" or (
                    ev == "Notification" and e.get("notification_type") == "permission_prompt"):
                a["estado"] = "esperando_permiso"  # R3.2
            elif not aid:
                a["estado"] = "inactivo" if ev == "Stop" else "activo"  # orquestador
            elif a["estado"] == "esperando_permiso":
                a["estado"] = "activo"
        for (tipo, _), ruta in rutas.items():
            a = agentes[tipo if tipo in agentes else "visitantes"]
            t = leer_tokens(ruta)
            a["tokens"] += t["total"]
            for k in ("entrada", "salida", "cache"):
                a["tokens_detalle"][k] += t[k]
        if abiertos and agentes["visitantes"]["estado"] == "terminado":
            agentes["visitantes"]["estado"] = "activo"
    return {"agentes": agentes, "session_id": (sesion or "")[:8] if eventos else "",
            "tokens_total": sum(a["tokens"] for a in agentes.values()),
            "eventos": recientes[-20:][::-1]}
