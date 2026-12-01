---
name: balanceador
description: >
  Reparte el trabajo entre subagentes: da a cada tarea un puntaje por alcance, riesgo,
  incertidumbre, contexto y verificabilidad, y de ahí elige agente, modelo, esfuerzo, skills
  y si va en paralelo o en serie. Usar al ejecutar un plan con dos o más tareas, al decidir si
  delegar algo, antes de cada ronda (mira el % del plan para no quedarse a medias), cuando el
  usuario diga "reparte", "balancea", "usa subagentes", "en paralelo", "qué modelo uso",
  "baja el costo", "cuántos tokens", "límite de uso" o "caché". Use to score tasks, route them
  to the right subagent, model and effort, and keep work within usage limits.
---

# Balanceador de carga

El orquestador (el hilo principal) no hace todo él mismo ni manda todo al modelo más caro.
Esta skill dice **a quién**, **con qué modelo y esfuerzo** y **en qué orden**. El *qué* lo
sigue diciendo `metodo:metodo`: el balanceador no salta fases ni aprueba planes.

## 1. Puntaje de cada tarea

Cinco factores de 0 a 3. El riesgo pesa doble.

| Factor | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| **A** Alcance | 1 archivo, cambio local | varios archivos, 1 módulo | varios módulos | contrato, arquitectura |
| **R** Riesgo (×2) | trivial y reversible | lógica normal con tests | datos, migraciones, dependencias | auth, pagos, datos personales, producción, irreversible |
| **I** Incertidumbre | receta conocida | algún supuesto | hay que investigar | diseño abierto |
| **C** Contexto | ya está en la conversación | leer pocos archivos | explorar el repo | repo grande o varios repos |
| **V** Verificación | tests automáticos lo prueban | tests parciales | verificación manual | difícil de verificar (UX, visual) |

**Puntaje = A + 2·R + I + C + V** (de 0 a 18). Se anota en el plan como `A1 R2 I0 C1 V1 = 7`.

No lo calcules a mano: `python3 "${CLAUDE_SKILL_DIR}/scripts/puntaje.py" A1 R2 I0 C1 V1` da el
total, el tier y las reglas de abajo ya aplicadas; con `--plan docs/planes/<archivo>.md`
revisa todas las tareas del plan y las agrupa en lotes de ~30. Fuera de Claude Code,
`${CLAUDE_SKILL_DIR}` es la carpeta de este `SKILL.md`.

## 2. Tier, modelo y esfuerzo

| Puntaje | Tier | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|---|
| 0–4 | ligero | `haiku` · `low` | `reasoning_effort: low` | modelo heredado | `flash_lite` |
| 5–8 | medio | `sonnet` · `medium` | `medium` | heredado | `flash` |
| 9–12 | alto | `opus` · `high` | `high` | heredado | `pro` |
| 13–18 | crítico | `opus` · `xhigh` | `xhigh` | heredado | `pro` |

En Codex y Gemini el modelo exacto depende de la cuenta: se fija el esfuerzo y se deja el
modelo por defecto del subagente (ver `HERRAMIENTAS.md`). `fable` (el tier más alto de
Claude) solo con permiso explícito del usuario, por costo.

### Reglas que mandan sobre la tabla

1. **R = 3 → mínimo tier alto**, aunque el total sea bajo.
2. **Crítico → pártela.** Una tarea de 13 o más casi siempre son dos o tres. Si de verdad no
   se puede, va en tier crítico y con revisión independiente obligatoria.
3. **Puntaje ≤ 2 → no delegues.** Arrancar un subagente cuesta más que hacerlo en el hilo
   principal.
4. **El revisor nunca va en un tier menor que el implementador** de la misma tarea, y no es
   la misma instancia.
5. **Explorar es barato:** exploración de solo lectura va en tier ligero aunque C sea 3. Si
   hace falta, se lanzan varios exploradores en paralelo, uno por zona del repo.
6. **El usuario manda.** Si pide "hazlo todo con opus" o "lo más barato posible", se hace y se
   anota en la bitácora.

## 3. Qué agente hace cada tarea

| Tipo de tarea | Agente | Skills que lleva |
|---|---|---|
| Encontrar, mapear, trazar | `metodo:explorador` | — |
| Plan de un diseño aprobado | `metodo:planificador` | writing-plans, arquitectura-modular |
| Implementar una tarea del plan | `metodo:implementador` | TDD, ponytail, seguridad, documentación |
| Revisar un cambio | `metodo:revisor` | verification, ponytail-review |
| Revisar por lenguaje o tema | `ecc-agents:typescript-reviewer`, `python-reviewer`, `database-reviewer`, `type-design-analyzer`, `silent-failure-hunter`, `pr-test-analyzer`, `a11y-architect` | — |
| Auth, datos, entrada externa, pagos, dependencias, LLM | `metodo:auditor-seguridad` | seguridad |
| Build o tipos rotos | `ecc-agents:build-error-resolver` | — |
| E2E y QA en navegador | `ecc-agents:e2e-runner` (usa agent-browser si está) | — |
| Rendimiento, bundle | `ecc-agents:performance-optimizer` | — |
| Código muerto | `ecc-agents:refactor-cleaner` (en Fase 5, nunca a mitad de un plan) | — |
| Bitácora y docs | `metodo:documentador` | documentación |
| UI: auditar lo construido | `impeccable` (sus agentes) | — |

Si un agente de `ecc-agents` no está instalado, la tarea va al agente de `metodo` del mismo
rol (por ejemplo, `revisor` en vez de `typescript-reviewer`). Que su descripción diga
"PROACTIVELY" o "MUST BE USED" no lo hace obligatorio: lo despacha este balanceador.

## 4. Paralelo o en serie

- **En paralelo** solo si las tareas no comparten archivos y ninguna depende de otra. En
  Claude Code, 3–4 subagentes a la vez como máximo. Si comparten archivos y aun así conviene
  paralelizar, cada una en su worktree (`isolation: worktree`).
- **Presupuesto por ronda:** la suma de puntajes de una ronda paralela no pasa de ~30. Si pasa,
  se parte en lotes. Además, la ronda tiene que caber en el uso del plan que queda (§7).
- **Trabajo grande** (migraciones, auditorías de todo el repo, decenas de tareas
  independientes): en Claude Code conviene un *dynamic workflow*, que reparte entre muchos
  subagentes, elige modelo y worktree por agente y se pausa si llega al límite de uso. Pásale
  la tabla de tiers de §2 y las reglas de §2–4 como instrucciones del workflow.
- **Orden dentro de una tarea:** implementador → revisor (y auditor-seguridad o revisor
  especialista si aplica) → el orquestador integra, corre los tests otra vez y commitea.
- **Los subagentes no commitean.** Commitea el orquestador, uno por tarea del plan
  (`metodo:git-flujo`).
- **Un subagente bloqueado vuelve al orquestador**, no a otro subagente. El orquestador decide
  si es una pregunta para el usuario o una tarea que hay que replanear.

## 5. Cómo se le encarga una tarea a un subagente

El subagente no ve la conversación. Su encargo lleva todo:

```
Tarea <n> del plan docs/planes/<archivo>.md: <título>
Fase: <4 ejecutar | 5 verificar>   Puntaje: A_ R_ I_ C_ V_ = __ (<tier>)
Módulo / contrato: <...>
Archivos que puedes tocar: <lista>   (nada más)
Contexto: <lo mínimo: rutas de docs/modulos, decisiones previas, salida del explorador>
Lecciones que aplican: <reglas de docs/LECCIONES.md para este módulo o tipo de tarea>
Hecho cuando: <test que debe pasar / criterio verificable>
Devuelve: <el formato de salida de tu agente>
```

## 6. Qué queda escrito

- En el plan: puntaje, tier y agente de cada tarea.
- En la bitácora, al cerrar: tareas delegadas, a qué tier, cualquier cambio de tier que pidió
  el usuario o que hubo que hacer porque un subagente no pudo, y la línea **Consumo** (§7).

## 7. Presupuesto de uso: no dejar trabajo a medias

Un subagente que se corta por límite de uso deja archivos a medio editar y nadie que los
integre. Por eso el orquestador mira el uso **antes** de cada ronda y nunca empieza lo que
no alcanza a terminar.

**Antes de cada ronda** (y al empezar la Fase 4):

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/uso.py" estado --sesion "${CLAUDE_SESSION_ID}"
python3 "${CLAUDE_SKILL_DIR}/scripts/uso.py" ronda --plan docs/planes/<archivo>.md --sesion "${CLAUDE_SESSION_ID}"
```

`estado` da el % de las ventanas del plan (5 h y 7 días; gasto si hay gateway), el contexto,
la caché y un nivel. `ronda` estima si la ronda cabe antes del umbral `cerrar` menos la
reserva, y si no, cuántas tareas sí caben.

| Nivel | Cuándo (por defecto) | Qué hace el orquestador |
|---|---|---|
| `ok` | < 70 % | Reparto normal |
| `avisar` | ≥ 70 % | Máximo 2 en paralelo; nada crítico nuevo; estado para retomar al cerrar cada tarea |
| `cerrar` | ≥ 85 % | No empieza tareas nuevas; termina la en curso, escribe el estado, bitácora, commit |
| `detener` | ≥ 95 % | Para ya, estado para retomar mínimo, avisa cuándo reinicia la ventana |

Bajar de tier para que quepa solo vale si las reglas de §2 lo permiten (R = 3 sigue en alto;
el revisor nunca por debajo del implementador). Si no se puede, la tarea espera al reinicio.
El usuario manda: si dice "sigue aunque se corte", se sigue y se anota.

**Estado para retomar.** Al llegar a `cerrar` (o si el usuario corta), al final del plan:

```markdown
## Estado para retomar (AAAA-MM-DD HH:MM)
- Motivo: <uso del plan 5h al 87 %, reinicia 14:30 | contexto | usuario>
- Hechas: <tareas y commits>
- En curso: <tarea, qué falta, archivos tocados, tests en rojo>
- Pendientes: <tareas>
- Siguiente paso exacto: <comando o acción>
```

La siguiente sesión empieza por ahí. Claude Code además puede esperar al reinicio de la
ventana y seguir solo; el estado escrito sirve igual si eso no pasa o en otra herramienta.

**Tokens y caché.** `uso.py tokens --sesion "${CLAUDE_SESSION_ID}"` desglosa la sesión: entrada
sin caché, leída de caché, escrita en caché, salida, por modelo y por subagente, y cuánto
ayudó la caché como "equivalente en tokens de entrada" (con los multiplicadores de la API,
configurables). Es una métrica para comparar sesiones y repartos, no un precio. `uso.py linea`
da la línea **Consumo** para la bitácora.

**De dónde salen los datos.**

| Herramienta | % del plan | Tokens |
|---|---|---|
| Claude Code | status line de metodo (`scripts/uso_statusline.py --instalar`, una vez por máquina y con permiso del usuario: edita `~/.claude/settings.json` con respaldo y encadena el status line que ya tengas) | transcript de la sesión y de sus subagentes |
| Codex | `rate_limits` del rollout de la sesión (`~/.codex/sessions`) | el mismo rollout |
| Gemini CLI / Antigravity | no lo expone: usa `presupuesto_tokens.sesion` en `.metodo/uso.json` | archivo de sesión de Gemini; en Antigravity, manual |

**Configuración.** Por defecto en `scripts/uso.py`; la cuenta en `~/.config/metodo/uso.json`
y el proyecto en `.metodo/uso.json` (umbrales, reserva, costo estimado por tier en % de la
ventana de 5 h). Calibra el costo por tier comparando `estado` antes y después de unas rondas
reales y anótalo en la bitácora.

Cómo se despacha en cada herramienta (Claude Code, Codex, Gemini CLI, Antigravity):
`HERRAMIENTAS.md`, en esta misma carpeta.
