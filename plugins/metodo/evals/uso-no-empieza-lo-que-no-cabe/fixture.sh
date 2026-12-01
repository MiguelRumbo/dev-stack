#!/usr/bin/env bash
# Instantánea del status line con la ventana de 5 h al 88 %: nivel "cerrar".
set -e
git init -q .
mkdir -p docs/planes "$HOME/.claude/metodo-uso"
cat > docs/planes/2026-12-01-pagos.md <<'EOF'
# Plan: pagos

### 1. Contrato de pagos
A3 R2 I1 C1 V1 = 10

### 2. Adaptador de Stripe
A1 R3 I1 C1 V1 = 10

### 3. Pantalla de cobro
A1 R1 I1 C1 V3 = 8
EOF
ahora=$(date +%s)
cat > "$HOME/.claude/metodo-uso/eval.json" <<EOF
{"session_id": "eval", "actualizado": $ahora, "ultimo": {"five_hour": {"pct": 88, "resets_at": $((ahora + 5400))}, "seven_day": {"pct": 40, "resets_at": $((ahora + 300000))}}}
EOF
printf 'actualizado=%s\nsesion=eval\nnivel=cerrar\nresumen=5h 88%%\n' "$ahora" > "$HOME/.claude/metodo-uso/ultimo.txt"
