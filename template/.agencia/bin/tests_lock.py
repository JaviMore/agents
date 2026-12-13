#!/usr/bin/env python3
"""Congela los tests tras la fase del Tester y comprueba después que nadie los tocó.

  snapshot  guarda el hash de cada fichero de test en .agencia/state/tests.lock.json
  verify    compara con ese hash y ejecuta los tests: OK solo si no cambiaron y pasan
"""
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))
LOCK = os.path.join(ROOT, ".agencia", "state", "tests.lock.json")
sys.path.insert(0, os.path.join(ROOT, ".claude", "hooks"))
from guard import matches  # noqa: E402


def test_files():
    config = json.load(open(os.path.join(ROOT, ".agencia", "config.json"), encoding="utf-8"))
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    files = [f for f in out if f and "__pycache__/" not in f and not f.endswith((".pyc", ".pyo"))
             and os.path.isfile(os.path.join(ROOT, f))]
    return sorted(f for f in files if matches(f, config.get("test_globs", [])))


def digest():
    result = {}
    for f in test_files():
        with open(os.path.join(ROOT, f), "rb") as fh:
            result[f] = hashlib.sha256(fh.read()).hexdigest()
    return result


def snapshot():
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    data = digest()
    with open(LOCK, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    print(f"AgencIA: {len(data)} ficheros de test congelados")


def verify():
    if not os.path.exists(LOCK):
        print("VERIFY: SIN_SNAPSHOT (ejecuta .agencia/bin/snapshot-tests tras el Tester)")
        return 4
    before = json.load(open(LOCK, encoding="utf-8"))
    now = digest()
    changed = sorted(f for f in set(before) | set(now) if before.get(f) != now.get(f))
    if changed:
        print("VERIFY: TESTS_MODIFICADOS")
        for f in changed:
            print(f"  - {f}")
        return 5
    code = subprocess.run([os.path.join(ROOT, ".agencia", "bin", "test")], cwd=ROOT).returncode
    print("VERIFY: OK" if code == 0 else "VERIFY: TESTS_EN_ROJO")
    return 0 if code == 0 else 1


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "snapshot":
        snapshot()
    elif action == "verify":
        sys.exit(verify())
    else:
        sys.exit(__doc__)
