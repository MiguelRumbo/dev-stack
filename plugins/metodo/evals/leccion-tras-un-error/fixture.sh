#!/usr/bin/env bash
set -e
git init -q .
mkdir -p docs
printf '# P\n\nUsa dev-stack.\n' > AGENTS.md
printf '# Bitácora\n' > docs/BITACORA.md
printf '# Lecciones aprendidas\n' > docs/LECCIONES.md
