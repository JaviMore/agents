#!/usr/bin/env python3
"""Hook PreToolUse de AgencIA: hace cumplir los límites de cada subagente.

Lee el evento del hook por stdin. Si la llamada viene de un subagente que
aparece en policy.json, comprueba la ruta (Write/Edit/MultiEdit/NotebookEdit)
o el comando (Bash). Bloquea con exit 2 y el motivo en stderr.
La sesión principal (sin agent_type) y los agentes que no están en la
política no se tocan: el humano manda.
"""
import json
import os
import re
import shlex
import sys

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
OPERATOR_CHARS = set("();<>|&")


def glob_to_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def matches(path, patterns):
    return any(glob_to_regex(p).match(path) for p in patterns)


def expand(patterns, agent, config):
    result = []
    for p in patterns:
        if p == "@tests":
            result += config.get("test_globs", [])
        elif p == "@manifests":
            result += config.get("manifests", [])
        elif p == "@memory":
            result.append(f".claude/agent-memory/{agent}/**")
        else:
            result.append(p)
    return result


def check_write(rel, agent, rules, policy, config):
    """Devuelve None si se permite, o el motivo del bloqueo."""
    ex = lambda key: expand(rules.get(key, []), agent, config)
    if rel is None:
        return "la ruta está fuera del proyecto"
    if matches(rel, ex("except")):
        return None
    if matches(rel, policy.get("protected", [])):
        return f"'{rel}' es configuración protegida; solo el humano la cambia"
    if matches(rel, ex("deny")):
        if matches(rel, config.get("test_globs", [])):
            return f"'{rel}' es un test: no puedes modificar tests. Si crees que el test está mal, termina con ESTADO: DISPUTA_TEST y explica por qué"
        if matches(rel, config.get("manifests", [])):
            return f"'{rel}' declara dependencias: termina con ESTADO: NECESITA_DEPENDENCIA y di cuál y por qué"
        return f"'{rel}' no es tuyo según tu rol"
    if matches(rel, ex("write")):
        return None
    return f"'{rel}' queda fuera de lo que tu rol puede escribir"


READONLY_CMDS = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "pwd", "tree", "file", "stat", "diff", "find"}
READONLY_GIT = {"status", "diff", "log", "show", "blame", "ls-files", "rev-parse"}
FIND_DENY = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
PROTECTED_BRANCHES = {"main", "master"}


def is_script(argv0, name):
    return argv0 in (f".agencia/bin/{name}", f"./.agencia/bin/{name}")


def readonly_ok(argv):
    cmd = argv[0]
    if cmd == "find":
        return not any(a in FIND_DENY for a in argv[1:])
    if cmd in READONLY_CMDS:
        return True
    if cmd == "git" and len(argv) > 1:
        if argv[1] in READONLY_GIT:
            return True
        if argv[1] == "branch":
            return all(a in ("--show-current", "-a", "--list", "-v", "-vv") for a in argv[2:])
    return False


def git_ok(argv):
    if argv[0] == "gh":
        return len(argv) > 2 and argv[1] == "pr" and argv[2] in ("create", "view", "list", "edit", "status", "checks")
    if argv[0] != "git" or len(argv) < 2:
        return False
    sub, args = argv[1], argv[2:]
    if sub in ("status", "diff", "log", "show", "rev-parse", "ls-files", "fetch", "add"):
        return True
    if sub == "commit":
        return "--amend" not in args and "--no-verify" not in args and "-n" not in args
    if sub == "checkout":
        return len(args) >= 2 and args[0] == "-b"
    if sub == "switch":
        return bool(args) and all(a not in PROTECTED_BRANCHES for a in args) and not any(a.startswith("--discard") for a in args)
    if sub == "branch":
        return not any(a in ("-d", "-D", "--delete", "-m", "-M", "--move", "-f", "--force") for a in args)
    if sub == "push":
        bad_flags = {"-f", "--force", "--force-with-lease", "--force-if-includes", "-d", "--delete", "--mirror", "--all", "--tags", "--prune"}
        for a in args:
            if a in bad_flags or a.startswith("--force") or a.startswith("+"):
                return False
            target = a.split(":")[-1].replace("refs/heads/", "")
            if target in PROTECTED_BRANCHES or a.startswith(":"):
                return False
        return True
    return False


def check_bash(command, groups):
    if "$(" in command or "`" in command or "\n" in command:
        return "no se permiten sustituciones de comandos ni varias líneas"
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return "no se pudo interpretar el comando"
    if not tokens:
        return "comando vacío"
    if any(t and set(t) <= OPERATOR_CHARS for t in tokens):
        return "ejecuta un solo comando, sin encadenar (;, &&, |) ni redirigir (>, <)"
    argv = tokens
    for name in ("test", "lint", "verify"):
        if name in groups and is_script(argv[0], name):
            return None
    if "readonly" in groups and readonly_ok(argv):
        return None
    if "git" in groups and git_ok(argv):
        return None
    allowed = ", ".join(groups) or "ninguno"
    return f"comando no permitido para tu rol (grupos permitidos: {allowed})"


def project_root(event):
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd())


def relative(path, root, cwd):
    full = os.path.realpath(os.path.join(cwd, path))
    if full != root and not full.startswith(root + os.sep):
        return None
    return os.path.relpath(full, root).replace(os.sep, "/")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def decide(event, root):
    agent = event.get("agent_type") or ""
    policy = load_json(os.path.join(root, ".claude/hooks/policy.json"))
    rules = policy.get("agents", {}).get(agent)
    if rules is None:
        return None
    config_path = os.path.join(root, ".agencia/config.json")
    config = load_json(config_path) if os.path.exists(config_path) else {}
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if tool in WRITE_TOOLS:
        path = data.get("file_path") or data.get("notebook_path") or ""
        rel = relative(path, root, event.get("cwd") or root)
        reason = check_write(rel, agent, rules, policy, config)
    elif tool == "Bash":
        reason = check_bash(data.get("command", ""), rules.get("bash", []))
    else:
        return None
    return f"[AgencIA:{agent}] {reason}" if reason else None


def main():
    try:
        event = json.load(sys.stdin)
        reason = decide(event, project_root(event))
    except Exception as e:  # falla cerrado: mejor bloquear que dejar pasar
        reason = f"[AgencIA] el guardia falló ({e}); bloqueado por seguridad"
        if not (locals().get("event") or {}).get("agent_type"):
            sys.exit(0)
    if reason:
        print(reason, file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
