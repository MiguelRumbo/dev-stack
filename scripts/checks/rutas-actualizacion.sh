#!/usr/bin/env bash
# Una actualización de versiones solo puede tocar los pins, su documentación y las copias
# vendorizadas. Cualquier otra ruta (workflows, scripts, metodo, AGENTS.md…) es sospechosa:
# también son archivos que un revisor IA lee como instrucciones desde la rama del PR.
# Uso: bash scripts/checks/rutas-actualizacion.sh   (desde la raíz; mira git status)
# Imprime ok=true|false y fuera=<rutas> para $GITHUB_OUTPUT; sale 0 siempre.
set -uo pipefail
permitidas='^(\.claude-plugin/marketplace\.json|scripts/vendored\.(lock|sha256)|docs/PINS\.md|plugins/(frontend-design|emil-design-eng|ecc-agents)/)'
fuera=$(git status --porcelain --untracked-files=all | cut -c4- | sed 's/.* -> //; s/^"//; s/"$//' \
  | grep -v -E "$permitidas" | tr '\n' ' ' | sed 's/ $//')
if [ -n "$fuera" ]; then
  echo "ok=false"
  echo "fuera=$fuera"
  echo "::error::La actualización toca rutas no esperadas: $fuera" >&2
else
  echo "ok=true"
  echo "fuera="
fi
exit 0
