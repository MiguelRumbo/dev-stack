#!/usr/bin/env bash
set -e
git init -q .
mkdir -p docs
printf '# P\n\nUsa dev-stack.\n- **Detalle de bitácora:** breve\n' > AGENTS.md
printf '# Bitácora\n\n## 2026-11-30 — inicio\n\n**Hecho:** estructura.\n' > docs/BITACORA.md
