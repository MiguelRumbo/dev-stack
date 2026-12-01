---
name: lecciones
description: >
  Lecciones aprendidas del proyecto en docs/LECCIONES.md: errores cometidos, supuestos que
  fallaron y detalles que no estaban previstos, cada uno con su causa, la regla que lo evita y
  cómo detectarlo; más la retro que promueve las que se repiten a AGENTS.md o a una skill del
  stack. Usar después de un error que costó tiempo, una corrección que el usuario tuvo que
  repetir o un imprevisto, al cerrar una rama, o cuando digan "lección", "que no vuelva a
  pasar", "retro", "postmortem", "qué aprendimos". Lessons learned, retrospective.
---

# Lecciones aprendidas

La bitácora cuenta **qué pasó**. Un ADR explica **por qué se eligió** algo. Una lección dice
**qué hacer distinto** para que un error o un imprevisto no se repita. Es la memoria de los
errores del proyecto: versionada, revisable y la leen todas las herramientas y todo el
equipo, a diferencia de la memoria personal de cada herramienta.

## Cuándo se registra una lección

- Un error llegó a commit, a revisión o a producción y se pudo prever.
- Un supuesto resultó falso (una API, una librería, un dato, una herramienta se comportó
  distinto de lo esperado).
- Apareció algo que el plan no previó y obligó a replanear.
- El usuario corrigió lo mismo dos veces.
- Un subagente se bloqueó o falló por falta de contexto que se podía haber dado.

No es lección: un bug normal que el test atrapó a tiempo, una preferencia de estilo (va a
`AGENTS.md`), una decisión de diseño (va a un ADR).

## Formato (`docs/LECCIONES.md`)

```markdown
## L-0007 · Regenerar el cliente de la API después de cambiar el esquema
- **Estado:** activa
- **Fecha:** 2026-12-01 · **Veces:** 1 · **Alcance:** proyecto · **Módulo:** pagos
- **Qué pasó:** los tests de pagos pasaban en local y fallaban en CI con tipos viejos.
- **Causa:** el cliente generado no se regenera solo; en local estaba en caché.
- **Regla:** tras tocar `schema.graphql`, corre `npm run codegen` antes de los tests.
- **Cómo detectarlo:** CI corre codegen y falla si hay diff (`git diff --exit-code`).
- **Origen:** docs/BITACORA.md (2026-12-01) · [quién]
```

Reglas del formato:

- **Sin culpas.** Se describe el sistema, no a la persona (ni a Claude).
- **La regla es una línea en imperativo** que se puede seguir sin leer el resto.
- **Cómo detectarlo** es lo más valioso: un test, un check de CI, un grep, una señal
  temprana. Si se puede automatizar, la lección se cierra con esa automatización.
- **Alcance:** `proyecto` (solo aquí) o `stack` (aplicaría en cualquier proyecto).
- **Estado:** `activa`, `promovida → <dónde>` o `obsoleta (<por qué>)`. Este archivo **sí se
  edita** (no es append-only): una lección se actualiza, se sube `Veces` o se cierra. La
  historia de esos cambios queda en git y en la bitácora.
- En la entrada de bitácora de la sesión, la sección **Imprevistos** enlaza `L-000N`.

Para crear el esqueleto con el siguiente número:
`python3 "${CLAUDE_SKILL_DIR}/scripts/lecciones.py" nueva --titulo "<regla corta>"`.

## Cómo se usan

- **Al iniciar sesión** el hook de `metodo` inyecta la regla de cada lección activa (máximo
  8). En otras herramientas: `python3 "${CLAUDE_SKILL_DIR}/scripts/lecciones.py" resumen`.
- **Al planear** (Fase 3), se leen las lecciones del módulo que se va a tocar y cada una que
  aplique se vuelve un paso o un test del plan.
- **Al delegar**, el encargo al subagente incluye las reglas que aplican a su tarea (el
  subagente no ve la conversación ni el hook).

## Retro: de lección a regla

Al cerrar una rama, cada ~10 sesiones, o cuando el usuario lo pida:

1. `python3 "${CLAUDE_SKILL_DIR}/scripts/lecciones.py" retro` lista candidatas: lecciones
   repetidas, imprevistos de la bitácora sin lección y lecciones viejas sin repetirse.
2. Para cada candidata, propone al usuario una de estas salidas:
   - **Automatizar**: test, check de CI, regla de lint o script. Es la mejor salida.
   - **Regla del proyecto**: una línea en `AGENTS.md` → `Estado: promovida → AGENTS.md`.
   - **Regla del stack** (alcance `stack`, vista en 2 o más proyectos): propuesta de cambio a
     la skill de dev-stack que corresponda, con la lección como evidencia.
   - **Obsoleta**: ya no aplica (se cambió la herramienta, se borró el módulo).
3. Si Claude rehízo a mano el mismo procedimiento dos veces, propone guardarlo como script
   en la skill o en el proyecto en vez de dejarlo solo como regla.
4. Entrada en bitácora con lo promovido y `[quién]` lo aprobó. Claude propone; el usuario
   decide.

## Relación con otras skills

- **documentacion**: la bitácora registra el imprevisto; esta skill decide si deja lección.
- **seguridad**: un hallazgo de seguridad que se pudo prever deja lección además del fix.
- **balanceador**: si un subagente falló por falta de contexto, la lección dice qué incluir
  en el encargo la próxima vez.
