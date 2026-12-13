"""Tokens de un transcript JSONL (R3.6), cacheado por mtime."""
import json
import os

# shortcut: cache por mtime, un transcript activo se relee entero en cada sondeo; si pasa de 500 ms, lectura incremental por offset
_cache = {}  # path -> (mtime_ns, resultado)


def leer_tokens(path):
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        return {"entrada": 0, "salida": 0, "cache": 0, "total": 0}
    hit = _cache.get(path)
    if hit and hit[0] == mtime:
        return hit[1]
    por_id = {}  # message.id -> usage; el mismo id se repite por bloque
    try:
        with open(path, encoding="utf-8") as f:
            for n, l in enumerate(f):
                try:
                    e = json.loads(l)
                    m = e["message"]
                    u = m["usage"]
                    if e.get("type") != "assistant" or not isinstance(u, dict):
                        continue
                    por_id[m.get("id") or ("sin-id", n)] = (
                        int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0),
                        int(u.get("cache_creation_input_tokens") or 0)
                        + int(u.get("cache_read_input_tokens") or 0))
                except (ValueError, TypeError, KeyError):
                    continue
    except OSError:
        pass
    i, o, c = (sum(v[k] for v in por_id.values()) for k in range(3))
    res = {"entrada": i, "salida": o, "cache": c, "total": i + o + c}
    _cache[path] = (mtime, res)
    return res
