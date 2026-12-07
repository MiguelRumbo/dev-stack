#!/usr/bin/env bash
# Instala las herramientas del grupo de seguridad de ci.sh con versiones verificadas:
#   zizmor      pip --require-hashes (hash del wheel en scripts/requirements-seguridad.txt)
#   skillspector pip --require-hashes en un entorno aislado de Python 3.12 / Linux x86_64
#   gitleaks    go install, que verifica el módulo contra sum.golang.org
#   actionlint  go install, igual
# Todo queda en $DEST/bin (por defecto $RUNNER_TEMP/seguridad o ~/.cache/dev-stack-seguridad).
# En GitHub Actions lo añade a GITHUB_PATH; en local imprime el export.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
GITLEAKS_VERSION=v8.30.1
ACTIONLINT_VERSION=v1.7.12
dest=${DEST:-${RUNNER_TEMP:-$HOME/.cache}/dev-stack-seguridad}
mkdir -p "$dest/bin"

py=$(command -v python3 || command -v python) || { echo "Falta Python" >&2; exit 1; }
"$py" -m venv "$dest/venv"
"$dest/venv/bin/pip" install -q --disable-pip-version-check --require-hashes --only-binary=:all: \
  -r "$root/scripts/requirements-seguridad.txt"
ln -sf "$dest/venv/bin/zizmor" "$dest/bin/zizmor"

# Los hashes fijan wheels para Python 3.12 en Linux x86_64.
python3.12 -m venv "$dest/skillspector-venv"
"$dest/skillspector-venv/bin/pip" install -q --disable-pip-version-check --require-hashes \
  --only-binary=:all: -r "$root/scripts/requirements-skillspector.txt"
ln -sf "$dest/skillspector-venv/bin/skillspector" "$dest/bin/skillspector"

if command -v go >/dev/null 2>&1; then
  GOBIN="$dest/bin" GOFLAGS=-modcacherw go install "github.com/zricethezav/gitleaks/v8@$GITLEAKS_VERSION"
  GOBIN="$dest/bin" GOFLAGS=-modcacherw go install "github.com/rhysd/actionlint/cmd/actionlint@$ACTIONLINT_VERSION"
else
  echo "::warning::No hay Go: gitleaks y actionlint no se instalan y ci.sh los salta."
fi

if [ -n "${GITHUB_PATH:-}" ]; then
  echo "$dest/bin" >> "$GITHUB_PATH"
else
  echo "Listo. Para usarlas: export PATH=\"$dest/bin:\$PATH\""
fi
"$dest/bin/zizmor" --version
"$dest/bin/skillspector" --version
