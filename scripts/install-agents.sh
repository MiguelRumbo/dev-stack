#!/usr/bin/env bash
# Instala el stack en Codex, Gemini CLI o Antigravity desde esta copia del repo.
# Claude Code no lo necesita: usa el marketplace (README → Instalar).
#
# Uso: bash scripts/install-agents.sh codex|gemini|antigravity [--all | --only a,b]
#   Sin --all ni --only instala el núcleo: metodo, superpowers, ponytail.
#   Para ver qué se generaría sin instalar: python scripts/build-harness.py <herramienta>
#
# Vuelve a correrlo después de `git pull` para actualizar. Detalles: docs/MULTI-AGENTE.md
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)

case "${1:-}" in
  codex|gemini|antigravity) ;;
  *) echo "Uso: bash scripts/install-agents.sh codex|gemini|antigravity [--all | --only a,b]" >&2; exit 2 ;;
esac

py=""
for c in python3 python py; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then
    py=$c; break
  fi
done
[ -n "$py" ] || { echo "Falta Python 3.8+" >&2; exit 1; }

"$py" "$root/scripts/build-harness.py" "$@" --install
