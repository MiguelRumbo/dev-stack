#!/usr/bin/env bash
# SessionStart: inyecta el resumen del método y el estado del proyecto.
# Salida: JSON con hookSpecificOutput.additionalContext (formato Claude Code).
# El texto fijo vive en contexto.txt: scripts/build-harness.py lo reutiliza para Codex,
# Gemini CLI y Antigravity, que no corren este hook.

set -u

here=$(cd "$(dirname "$0")" && pwd)
ctx="<metodo-stack>
$(cat "$here/contexto.txt")"

if [ -f "docs/BITACORA.md" ]; then
  # Ultimas 2 entradas para orientar. Solo cuentan los encabezados "## AAAA-MM-DD": otros
  # titulos ## (indice, archivo historico) no son entradas.
  ult=$(grep -n -E '^## [0-9]{4}-[0-9]{2}-[0-9]{2}' docs/BITACORA.md | tail -n 2 | sed 's/^[0-9]*://' | tr '\n' '|' | sed 's/|$//')
  ctx="$ctx
Bitacora encontrada. Ultimas entradas: $ult."
else
  ctx="$ctx
No hay docs/BITACORA.md. Si el usuario va a trabajar en este repo, propone /metodo:init antes de empezar (no lo ejecutes sin preguntar)."
fi

# AGENTS.md es el archivo de instrucciones comun a Claude Code, Codex, Gemini y Antigravity.
# Proyectos anteriores lo tienen todo en CLAUDE.md: se sigue leyendo.
instr=""
for f in AGENTS.md CLAUDE.md; do
  [ -f "$f" ] && instr="$instr$(cat "$f")
"
done

# Lecciones activas (metodo:lecciones): la Regla de cada una, máximo 8. Se ignoran los
# comentarios HTML, donde la plantilla trae un ejemplo.
if [ -f "docs/LECCIONES.md" ]; then
  lecc=$(awk -v max=8 '
    function flush() {
      if (id != "" && act) { n++; if (n <= max) out = out (out != "" ? " | " : "") id " · " substr(regla != "" ? regla : tit, 1, 200) }
      id = ""; act = 0; regla = ""
    }
    /<!--/ { c = 1 }
    c { if (/-->/) c = 0; next }
    /^## L-[0-9]+/ { flush(); id = $2; tit = $0; sub(/^## L-[0-9]+[[:space:]]*/, "", tit); sub(/^·[[:space:]]*/, "", tit); next }
    /^## / { flush(); next }
    id != "" && /\*\*Estado:\*\*[[:space:]]*activa/ { act = 1 }
    id != "" && /\*\*Regla:\*\*/ { regla = $0; sub(/^.*\*\*Regla:\*\*[[:space:]]*/, "", regla) }
    END { flush(); if (n > max) out = out " | (+" (n - max) " mas en docs/LECCIONES.md)"; printf "%s", out }
  ' docs/LECCIONES.md | tr -d '\000-\010\013\014\016-\037')
  if [ -n "$lecc" ]; then
    ctx="$ctx
Lecciones activas (respetalas al planear y delegar): $lecc"
  fi
fi

# Uso del plan: la instantánea que escribe el status line de metodo (balanceador §7).
uso_txt="${METODO_USO_DIR:-$HOME/.claude/metodo-uso}/ultimo.txt"
if [ -f "$uso_txt" ] && [ -n "$(find "$uso_txt" -mmin -30 2>/dev/null)" ]; then
  uso_nivel=$(sed -n 's/^nivel=//p' "$uso_txt" | head -n 1)
  uso_res=$(sed -n 's/^resumen=//p' "$uso_txt" | head -n 1)
  ctx="$ctx
Uso del plan (status line, ultimos 30 min): $uso_res. Nivel: ${uso_nivel:-ok}. Antes de repartir trabajo aplica metodo:balanceador (seccion 7)."
fi

modo=$(printf '%s' "$instr" | grep -i -m1 'Comentarios en c' | grep -o -E 'sin-comentarios|minimos|completos' | head -n 1)
detalle=$(printf '%s' "$instr" | grep -i -m1 'Detalle de bit' | grep -o -E 'breve|normal|detallado' | head -n 1)
if [ -n "$detalle" ]; then
  ctx="$ctx
Detalle minimo de bitacora: $detalle (aprendizaje, procesos repetibles e incidentes van en detallado; ver metodo:documentacion)."
fi
if [ -n "$modo" ]; then
  ctx="$ctx
Modo de comentarios en codigo: $modo (reglas en metodo:documentacion)."
else
  ctx="$ctx
Modo de comentarios en codigo sin definir. Antes de escribir el primer codigo, pregunta al usuario (sin-comentarios | minimos | completos) y guardalo en AGENTS.md segun metodo:documentacion."
fi

if [ -n "$instr" ] && ! printf '%s' "$instr" | grep -q 'dev-stack'; then
  ctx="$ctx
AGENTS.md / CLAUDE.md existen pero no mencionan el stack. Propone anadir la seccion 'Metodo de trabajo' con /metodo:init."
elif [ -f "CLAUDE.md" ] && [ ! -f "AGENTS.md" ]; then
  ctx="$ctx
El proyecto solo tiene CLAUDE.md. Si se va a usar tambien con Codex, Gemini o Antigravity, propone /metodo:init para pasar las instrucciones a AGENTS.md (CLAUDE.md queda importandolo)."
fi

ctx="$ctx
</metodo-stack>"

# Escape minimo para JSON.
esc=${ctx//\\/\\\\}
esc=${esc//\"/\\\"}
esc=${esc//$'\t'/\\t}
esc=${esc//$'\r'/}
esc=${esc//$'\n'/\\n}

printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' "$esc"
exit 0
