#!/usr/bin/env bash
# CI del marketplace. El mismo script corre en local y en GitHub Actions.
# Uso: bash scripts/ci.sh              # validación propia + tests + seguridad sin red
#      bash scripts/ci.sh --claude     # además `claude plugin validate --strict` (usa npx si no hay claude)
#      bash scripts/ci.sh --seguridad  # solo el grupo de seguridad
#      bash scripts/ci.sh --red        # además, chequeos con red: procedencia de los sha y
#                                      # copias vendorizadas = upstream
#      bash scripts/ci.sh --skillspector  # exige el escáner estático de NVIDIA
# Las opciones se combinan. gitleaks, zizmor, actionlint y shellcheck corren si están en el PATH.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 1

with_claude=0
only_security=0
with_network=0
with_skillspector=0
for arg in "$@"; do
  case "$arg" in
    --claude) with_claude=1 ;;
    --seguridad) only_security=1 ;;
    --red) with_network=1 ;;
    --skillspector) with_skillspector=1 ;;
    *) echo "Opción desconocida: $arg"; exit 2 ;;
  esac
done

PY=""
for c in python3 python py; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then
    PY=$c; break
  fi
done
[ -n "$PY" ] || { echo "Falta Python 3.8+"; exit 1; }
export PY
# Las pruebas importan scripts que también se inspeccionan como parte de las skills.
export PYTHONDONTWRITEBYTECODE=1

failed=()
group() { if [ -n "${GITHUB_ACTIONS:-}" ]; then echo "::group::$1"; else echo; echo "== $1"; fi; }
endgroup() { [ -n "${GITHUB_ACTIONS:-}" ] && echo "::endgroup::"; return 0; }
step() {
  local name=$1; shift
  group "$name"
  if "$@"; then endgroup; echo "OK     $name"
  else endgroup; echo "FALLO  $name"; failed+=("$name"); fi
}
skip() { echo; echo "SALTO  $1"; }

gitleaks_scan() {
  # Árbol de trabajo (incluye lo que aún no está commiteado) y, en un repo git, la historia.
  gitleaks dir --no-banner --redact . || return 1
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    gitleaks git --no-banner --redact . || return 1
  fi
}

if [ "$only_security" = 0 ]; then
  step "Estructura del marketplace" "$PY" scripts/checks/validate.py
  step "Versión de plugins cambiados" "$PY" scripts/checks/versions.py
  step "Tests de hooks" bash scripts/tests/hooks.sh
  step "Tests de scripts de las skills" "$PY" scripts/tests/scripts.py
  step "Paquetes Codex / Gemini / Antigravity" "$PY" scripts/tests/harness.py
  step "Sintaxis bash" bash -c 'for f in $(find . -name "*.sh" -not -path "./.git/*"); do bash -n "$f" || exit 1; done'
  if command -v shellcheck >/dev/null 2>&1; then
    step "shellcheck" bash -c 'find . -name "*.sh" -not -path "./.git/*" -print0 | xargs -0 shellcheck -S warning'
  else
    skip "shellcheck (no instalado; en GitHub Actions sí corre)"
  fi
fi

# ---------- seguridad ----------
step "Prompt injection en plugins/" "$PY" scripts/checks/injection_scan.py
step "Hashes de lo vendorizado (manifiesto)" "$PY" scripts/checks/vendored_hashes.py
step "Tests de seguridad" "$PY" scripts/tests/seguridad.py
if [ "$with_skillspector" = 1 ]; then
  step "SkillSpector (skills propias y vendorizadas)" "$PY" scripts/checks/skillspector_scan.py \
    plugins --baseline scripts/checks/skillspector-baseline.json
fi
if [ "$with_network" = 1 ]; then
  step "Procedencia de los sha fijados (sin commits de forks)" "$PY" scripts/checks/integrity.py
  step "Copias vendorizadas = upstream en el sha fijado" "$PY" scripts/checks/vendored_hashes.py --upstream
else
  skip "procedencia y vendorizado contra upstream (usa --red)"
fi
if command -v gitleaks >/dev/null 2>&1; then
  step "gitleaks (secretos)" gitleaks_scan
else
  skip "gitleaks (no instalado; en GitHub Actions sí corre)"
fi
if command -v zizmor >/dev/null 2>&1; then
  step "zizmor (seguridad de los workflows)" zizmor --offline --min-severity medium .github/workflows
else
  skip "zizmor (no instalado; en GitHub Actions sí corre)"
fi
if command -v actionlint >/dev/null 2>&1; then
  step "actionlint" actionlint
else
  skip "actionlint (no instalado)"
fi

if [ "$with_claude" = 1 ] && [ "$only_security" = 0 ]; then
  if command -v claude >/dev/null 2>&1; then
    claude_cmd=(claude)
  elif command -v npx >/dev/null 2>&1; then
    claude_cmd=(npx -y @anthropic-ai/claude-code)
  else
    claude_cmd=()
    echo "FALLO  claude plugin validate: no hay claude ni npx"; failed+=("claude plugin validate")
  fi
  if [ ${#claude_cmd[@]} -gt 0 ]; then
    # --strict: un aviso (campo desconocido, metadata que falta…) también falla. Claude Code
    # los tolera, pero claude.ai los marca o descarta al sincronizar el marketplace.
    step "claude plugin validate (marketplace)" "${claude_cmd[@]}" plugin validate --strict .
    for p in plugins/*/; do
      step "claude plugin validate ($p)" "${claude_cmd[@]}" plugin validate --strict "$p"
    done
  fi
elif [ "$only_security" = 0 ]; then
  skip "claude plugin validate (usa --claude)"
fi

echo
if [ ${#failed[@]} -eq 0 ]; then echo "CI OK"; exit 0; fi
echo "CI FALLÓ: ${failed[*]}"
exit 1
