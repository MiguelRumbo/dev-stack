---
name: balanceador
description: >
  Reparte el trabajo entre subagentes: da a cada tarea un puntaje por alcance, riesgo,
  incertidumbre, contexto y verificabilidad, y de ahí elige agente, modelo, esfuerzo, skills
  y si va en paralelo o en serie. Usar al ejecutar un plan con dos o más tareas, al decidir si
  delegar algo, cuando el usuario diga "reparte", "balancea", "usa subagentes", "en paralelo",
  "qué modelo uso" o "baja el costo". Use to score tasks and route them to the right subagent,
  model and effort level.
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
  se parte en lotes.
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
Hecho cuando: <test que debe pasar / criterio verificable>
Devuelve: <el formato de salida de tu agente>
```

## 6. Qué queda escrito

- En el plan: puntaje, tier y agente de cada tarea.
- En la bitácora, al cerrar: tareas delegadas, a qué tier, y cualquier cambio de tier que pidió
  el usuario o que hubo que hacer porque un subagente no pudo.

Cómo se despacha en cada herramienta (Claude Code, Codex, Gemini CLI, Antigravity):
`HERRAMIENTAS.md`, en esta misma carpeta.
