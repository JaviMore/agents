#!/usr/bin/env bash
# Instala AgencIA en un proyecto: ./install.sh /ruta/al/proyecto
# No sobrescribe ficheros que ya existan (salvo con --force) y añade el bloque de AgencIA a CLAUDE.md.
set -euo pipefail
src="$(cd "$(dirname "$0")/template" && pwd)"
dest="${1:?Uso: ./install.sh /ruta/al/proyecto [--force]}"
force="${2:-}"
mkdir -p "$dest"
dest="$(cd "$dest" && pwd)"

cd "$src"
find . -type f ! -name CLAUDE.md | while read -r f; do
  target="$dest/${f#./}"
  if [ -e "$target" ] && [ "$force" != "--force" ]; then
    echo "  = $target (ya existe, no se toca)"
    continue
  fi
  mkdir -p "$(dirname "$target")"
  cp -p "$f" "$target"
  echo "  + ${f#./}"
done

claude_md="$dest/CLAUDE.md"
if [ -f "$claude_md" ] && grep -q "agencia:start" "$claude_md"; then
  echo "  = CLAUDE.md ya tiene el bloque de AgencIA"
else
  [ -f "$claude_md" ] && printf '\n' >> "$claude_md"
  cat "$src/CLAUDE.md" >> "$claude_md"
  echo "  + bloque de AgencIA en CLAUDE.md"
fi

cat <<MSG

AgencIA instalado en $dest
Siguientes pasos:
  1. Abre Claude Code en el proyecto y acepta la confianza del workspace (los hooks la necesitan).
  2. Acepta instalar el plugin ponytail cuando Claude Code lo ofrezca, o ejecuta:
       /plugin marketplace add DietrichGebert/ponytail
       /plugin install ponytail@ponytail
  3. Revisa .agencia/config.json (comandos de test/lint) y .agencia/memory/shared.md (stack).
  4. Empieza con: /feature <tu idea>
MSG
