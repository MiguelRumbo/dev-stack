#!/usr/bin/env bash
# Pruebas de los hooks de metodo en repos temporales. Uso: bash scripts/tests/hooks.sh
set -u
root=$(cd "$(dirname "$0")/../.." && pwd)
hooks="$root/plugins/metodo/hooks"
py=${PY:-python3}
# Instantáneas de uso aisladas: que el ~/.claude real de la máquina no cambie los resultados.
METODO_USO_DIR=$(mktemp -d)
export METODO_USO_DIR
trap 'rm -rf "$METODO_USO_DIR"' EXIT
pass=0
fail=0

check() {
  local name=$1 cond=$2
  if [ "$cond" = 0 ]; then pass=$((pass + 1)); echo "  ok    $name"
  else fail=$((fail + 1)); echo "  FALLO $name"; fi
}

valid_json() { printf '%s' "$1" | "$py" -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null; }
contains() { case "$1" in *"$2"*) return 0 ;; *) return 1 ;; esac; }
empty() { [ -z "$1" ]; }
is_file() { [ -f "$1" ]; }

new_repo() {
  local d
  d=$(mktemp -d)
  git -C "$d" init -q
  git -C "$d" config user.name ci
  git -C "$d" config user.email ci@example.com
  git -C "$d" config core.autocrlf false
  echo "$d"
}

echo "session-start.sh"
d=$(mktemp -d)
out=$(cd "$d" && bash "$hooks/session-start.sh")
valid_json "$out"; check "sin docs: JSON válido" $?
contains "$out" "/metodo:init"; check "sin docs: propone /metodo:init" $?
contains "$out" "sin definir"; check "sin CLAUDE.md: pide modo de comentarios" $?

mkdir -p "$d/docs"
printf '# B\n\n## 2026-01-01 — uno\n\n## 2026-01-02 — dos "con comillas"\n' > "$d/docs/BITACORA.md"
printf '# P\nUsa dev-stack.\n- **Comentarios en código:** completos\n' > "$d/CLAUDE.md"
out=$(cd "$d" && bash "$hooks/session-start.sh")
valid_json "$out"; check "con bitácora y comillas: JSON válido" $?
contains "$out" "dos"; check "con bitácora: incluye últimas entradas" $?
contains "$out" "comentarios en codigo: completos"; check "lee el modo de comentarios de CLAUDE.md" $?
contains "$out" "solo tiene CLAUDE.md"; check "solo CLAUDE.md: propone pasar a AGENTS.md" $?

printf '# P\nUsa dev-stack.\n- **Comentarios en código:** minimos\n' > "$d/AGENTS.md"
printf '@AGENTS.md\n' > "$d/CLAUDE.md"
out=$(cd "$d" && bash "$hooks/session-start.sh")
valid_json "$out"; check "con AGENTS.md: JSON válido" $?
contains "$out" "comentarios en codigo: minimos"; check "lee el modo de comentarios de AGENTS.md" $?
! contains "$out" "solo tiene CLAUDE.md" && ! contains "$out" "no mencionan el stack"; check "AGENTS.md + CLAUDE.md que lo importa: sin avisos" $?
rm "$d/AGENTS.md"

printf '# B\n\n## Índice\n\n## 2026-01-01 — uno\n\n## 2026-01-02 — dos\n\n## Archivo histórico\n\n- 2025-Q4\n' > "$d/docs/BITACORA.md"
out=$(cd "$d" && bash "$hooks/session-start.sh")
contains "$out" "uno" && contains "$out" "dos"; check "bitácora: toma las 2 últimas entradas con fecha" $?
! contains "$out" "Archivo" && ! contains "$out" "Índice"; check "bitácora: ignora títulos ## sin fecha" $?

cp "$root/plugins/metodo/templates/docs/LECCIONES.md" "$d/docs/LECCIONES.md"
out=$(cd "$d" && bash "$hooks/session-start.sh")
! contains "$out" "Lecciones activas"; check "lecciones: el ejemplo comentado de la plantilla no cuenta" $?
cat >> "$d/docs/LECCIONES.md" <<'EOF'

## L-0001 · Regenerar el cliente
- **Estado:** activa
- **Regla:** corre `npm run codegen` antes de los "tests"
## L-0002 · Vieja
- **Estado:** obsoleta (se quitó el módulo)
- **Regla:** no aplica
## L-0003 · Sin regla escrita
- **Estado:** activa
EOF
out=$(cd "$d" && bash "$hooks/session-start.sh")
valid_json "$out"; check "lecciones con comillas y backticks: JSON válido" $?
contains "$out" "L-0001 · corre" && contains "$out" "L-0003 · Sin regla escrita"; check "lecciones: regla de cada activa (o su título)" $?
! contains "$out" "L-0002"; check "lecciones: omite las obsoletas" $?
for i in 4 5 6 7 8 9 10 11; do printf '\n## L-%04d · Extra %s\n- **Estado:** activa\n- **Regla:** regla %s\n' "$i" "$i" "$i" >> "$d/docs/LECCIONES.md"; done
out=$(cd "$d" && bash "$hooks/session-start.sh")
contains "$out" "(+2 mas en docs/LECCIONES.md)" && ! contains "$out" "regla 11"; check "lecciones: máximo 8 y avisa cuántas faltan" $?

printf '@AGENTS.md\n' > "$d/CLAUDE.md"
printf 'Usa dev-stack.\n- **Comentarios en código:** minimos\n- **Detalle de bitácora:** detallado\n' > "$d/AGENTS.md"
out=$(cd "$d" && bash "$hooks/session-start.sh")
contains "$out" "Detalle minimo de bitacora: detallado"; check "lee el detalle de bitácora de AGENTS.md" $?

printf 'actualizado=1\nsesion=s\nnivel=cerrar\nresumen=5h 87%% (reinicia 14:30) · 7d 40%%\n' > "$METODO_USO_DIR/ultimo.txt"
out=$(cd "$d" && bash "$hooks/session-start.sh")
valid_json "$out" && contains "$out" "Uso del plan (status line, ultimos 30 min): 5h 87%" && contains "$out" "Nivel: cerrar"; check "uso: inyecta la instantánea reciente" $?
touch -t 202001010000 "$METODO_USO_DIR/ultimo.txt"
out=$(cd "$d" && bash "$hooks/session-start.sh")
! contains "$out" "Uso del plan"; check "uso: ignora una instantánea vieja" $?
rm -f "$METODO_USO_DIR/ultimo.txt"
rm -rf "$d"

echo "uso-check.sh"
u="$METODO_USO_DIR"
out=$(echo '{"session_id":"s1"}' | bash "$hooks/uso-check.sh")
empty "$out"; check "sin instantánea: silencio" $?
printf 'nivel=ok\nresumen=5h 20%%\n' > "$u/ultimo.txt"
out=$(echo '{"session_id":"s1"}' | bash "$hooks/uso-check.sh")
empty "$out"; check "nivel ok: silencio" $?
printf 'nivel=avisar\nresumen=5h 72%% (reinicia 14:30)\n' > "$u/ultimo.txt"
out=$(echo '{"session_id":"s1","prompt":"hola"}' | bash "$hooks/uso-check.sh")
valid_json "$out" && contains "$out" "UserPromptSubmit" && contains "$out" "5h 72%" && contains "$out" "nivel avisar"; check "avisar: contexto para Claude" $?
out=$(echo '{"session_id":"s1"}' | bash "$hooks/uso-check.sh")
empty "$out"; check "mismo nivel en la misma sesión: no repite" $?
out=$(echo '{"session_id":"s2"}' | bash "$hooks/uso-check.sh")
contains "$out" "nivel avisar"; check "otra sesión: avisa aunque el nivel sea el mismo" $?
printf 'nivel=detener\nresumen=5h 97%%\n' > "$u/ultimo.txt"
out1=$(echo '{"session_id":"s1"}' | bash "$hooks/uso-check.sh")
out2=$(echo '{"session_id":"s1"}' | bash "$hooks/uso-check.sh")
contains "$out1" "Para ya" && contains "$out2" "Para ya"; check "detener: avisa en cada prompt" $?
touch -t 202001010000 "$u/ultimo.txt"
out=$(echo '{"session_id":"s3"}' | bash "$hooks/uso-check.sh")
empty "$out"; check "instantánea vieja: silencio" $?
printf 'nivel=cerrar\nresumen=5h 90%%\n' > "$u/ultimo.txt"
out=$(echo '{"session_id":"../../x y"}' | bash "$hooks/uso-check.sh")
is_file "$u/.aviso-xy"; check "session_id con ../ se sanea: la marca queda en la carpeta de uso" $?
rm -rf "$u"/.aviso-* "$u/ultimo.txt"

echo "stop-check.sh"
d=$(mktemp -d)
out=$(cd "$d" && echo '{}' | bash "$hooks/stop-check.sh")
empty "$out"; check "fuera de git: silencio" $?
rm -rf "$d"

d=$(new_repo)
mkdir -p "$d/docs/modulos" "$d/src"
echo x > "$d/docs/BITACORA.md"; echo a > "$d/src/mi archivo.ts"
git -C "$d" add -A && git -C "$d" commit -qm init

echo b >> "$d/src/mi archivo.ts"
out=$(cd "$d" && echo '{}' | bash "$hooks/stop-check.sh")
valid_json "$out" && contains "$out" "systemMessage"; check "código sin docs: avisa" $?

out=$(cd "$d" && echo '{"stop_hook_active":true}' | bash "$hooks/stop-check.sh")
empty "$out"; check "stop_hook_active: no repite el aviso" $?

echo y >> "$d/docs/BITACORA.md"
out=$(cd "$d" && echo '{}' | bash "$hooks/stop-check.sh")
empty "$out"; check "código con bitácora: silencio" $?

git -C "$d" checkout -q -- . && git -C "$d" mv "src/mi archivo.ts" "src/otro nombre.ts"
out=$(cd "$d" && echo '{}' | bash "$hooks/stop-check.sh")
contains "$out" "systemMessage"; check "renombre con espacios: avisa" $?

git -C "$d" reset -q --hard && echo z >> "$d/README.md"
out=$(cd "$d" && echo '{}' | bash "$hooks/stop-check.sh")
empty "$out"; check "solo .md cambiado: silencio" $?
rm -rf "$d"

echo "hooks.sh: $pass ok, $fail fallo(s)"
[ "$fail" = 0 ]
