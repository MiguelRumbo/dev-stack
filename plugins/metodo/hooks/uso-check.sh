#!/usr/bin/env bash
# UserPromptSubmit: si la instantánea del status line de metodo dice que el plan pasó un
# umbral (avisar, cerrar, detener), se lo recuerda a Claude como contexto. Solo cuando el
# nivel cambia en la sesión, o siempre en "detener"; si no, silencio. No llama a la red.
# La instantánea la escribe skills/balanceador/scripts/uso_statusline.py (balanceador §7).

set -u

input=$(cat 2>/dev/null || true)
dir=${METODO_USO_DIR:-$HOME/.claude/metodo-uso}
f="$dir/ultimo.txt"
[ -f "$f" ] || exit 0
[ -n "$(find "$f" -mmin -15 2>/dev/null)" ] || exit 0

nivel=$(sed -n 's/^nivel=//p' "$f" | head -n 1)
resumen=$(sed -n 's/^resumen=//p' "$f" | head -n 1)
case "$nivel" in
  avisar) que="Maximo 2 subagentes en paralelo, nada critico nuevo y estado para retomar al cerrar cada tarea." ;;
  cerrar) que="No empieces tareas nuevas: termina la que esta en curso, escribe 'Estado para retomar' en el plan, la entrada de bitacora y commitea." ;;
  detener) que="Para ya: deja el estado para retomar en el plan y avisa al usuario cuando se reinicia la ventana." ;;
  *) exit 0 ;;
esac

sesion=$(printf '%s' "$input" | sed -n 's/.*"session_id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1 | tr -cd 'A-Za-z0-9_-')
marca="$dir/.aviso-${sesion:-sin-sesion}"
previo=$(cat "$marca" 2>/dev/null || true)
if [ "$nivel" = "$previo" ] && [ "$nivel" != "detener" ]; then
  exit 0
fi
printf '%s' "$nivel" > "$marca" 2>/dev/null || true

msg="[metodo] Uso del plan: $resumen (nivel $nivel). $que Detalle en metodo:balanceador seccion 7. Si el usuario pide seguir, se sigue y se anota en la bitacora."
esc=${msg//\\/\\\\}
esc=${esc//\"/\\\"}
esc=${esc//$'\t'/\\t}
esc=${esc//$'\r'/}
esc=${esc//$'\n'/\\n}
printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"%s"}}\n' "$esc"
exit 0
