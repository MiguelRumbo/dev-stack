---
name: metodo
description: >
  Metodología de trabajo y orquestación del stack. Define las fases de todo trabajo
  (entender, diseñar, planear, ejecutar, verificar, cerrar), qué skill se usa en cada
  fase y cómo se resuelven los conflictos entre skills. Usar al inicio de cualquier
  tarea no trivial, cuando el usuario diga "metodo", "cómo trabajamos", "flujo de
  trabajo", "qué skill uso", o cuando dos skills parezcan aplicar a la vez.
  Use at the start of any non-trivial task; also when asked about workflow,
  methodology, orchestration or which skill applies.
---

# Método de trabajo

Este stack combina varias skills de terceros. Esta skill es el árbitro: dice **qué se usa
cuándo** y qué gana cuando dos skills se solapan. Si hay duda entre esta skill y la de un
tercero sobre *proceso*, gana esta. Sobre *contenido técnico* (cómo escribir un test, cómo
elegir una paleta), gana la skill especializada.

## Principios

1. **Primero entender, luego diseñar, luego codear.** Nunca se escribe código de producción
   sin un plan aprobado para tareas que tocan más de un archivo o más de un módulo.
2. **Lo pequeño que funciona.** Ponytail manda en ejecución: la solución más corta correcta.
   Las abstracciones se justifican con duplicación real o un punto de variación real,
   nunca con "por si acaso".
3. **Todo queda documentado.** El diseño y los porqués viven en `docs/`; la historia en
   `docs/BITACORA.md`. Cuánto se comenta el código lo fija el **modo de comentarios** del
   proyecto en `AGENTS.md` (ver `documentacion`); si no está, se pregunta antes de codear.
4. **Módulos por contrato.** Un módulo no importa a otro; habla por su contrato. Ver
   `arquitectura-modular`.
5. **Commits atómicos, convencionales, con scope de módulo.** Ver `git-flujo`.
6. **El usuario decide; Claude propone y registra.** Toda decisión (de quien sea) queda en la
   bitácora, y las estructurales también en un ADR.

## Fases

### Fase 0 — Inicio de sesión (siempre, automático)

Antes de tocar nada:
- Leer `AGENTS.md` del proyecto (o `CLAUDE.md` en proyectos anteriores), incluido el modo de
  comentarios. `CLAUDE.md` y `GEMINI.md` importan `AGENTS.md`.
- Leer `docs/README.md` (índice) y las últimas 3 entradas de `docs/BITACORA.md`.
- Tener presentes las lecciones activas de `docs/LECCIONES.md` (el hook las inyecta; en otras
  herramientas, `metodo:lecciones`).
- Leer `docs/modulos/<modulo>.md` de cada módulo que se vaya a tocar.
- Si el plan tiene un "Estado para retomar", empezar por ahí.
- Si falta `docs/`, proponer `/metodo:init` antes de seguir.

### Fase 1 — Entender

Skill: `superpowers:brainstorming`.

Salida: un párrafo de entendimiento compartido y la lista de preguntas resueltas. No se
avanza mientras haya ambigüedad que cambie el diseño. Si el usuario pide "hazlo rápido",
se hace la versión mínima de esta fase (3 preguntas máximo), no se salta.

### Fase 2 — Diseñar

Se activa solo si la tarea crea un módulo, cambia un contrato, agrega una dependencia,
cambia estructura de datos o toca UI nueva. Un bugfix o cambio local salta a Fase 3.

| Qué se diseña | Skill | Salida |
|---|---|---|
| Estructura, módulos, contratos | `metodo:arquitectura-modular` | Lista de módulos, contratos y quién los consume |
| Decisión estructural (BD, framework, patrón de integración) | `c4-skills:adr-scribe` si está instalada; si no, plantilla `docs/adr/0000-plantilla.md` | ADR en `docs/adr/` |
| Diagrama de contexto/contenedores | `c4-skills:c4-model` si está instalada | Mermaid en `docs/arquitectura.md` |
| Necesidad de un patrón | `metodo:patrones-diseno` | Patrón elegido y por qué, en el doc del módulo |
| Auth, datos personales, entrada externa, pagos, LLM | `metodo:seguridad` | Amenazas y controles en `docs/seguridad.md` |
| UI nueva — opciones | `ui-ux-pro-max` | 2–3 direcciones candidatas |
| UI nueva — compromiso | `frontend-design` (landing, marketing, sitio) o `interface-design` (dashboard, admin, app de producto) | Dirección visual elegida, tokens |
| Animación | `emil-design-eng` (opcional) | Decisión de qué se anima y cómo |

Regla de reparto en diseño visual: **ui-ux-pro-max propone, frontend-design o interface-design
deciden, impeccable audita después.** Nunca los tres deciden.

Regla de reparto frontend-design vs interface-design: por tipo de superficie, no por gusto.
Landing, sitio, marketing, portafolio → frontend-design. Dashboard, panel, settings, app de
producto, herramienta interna → interface-design. Un proyecto con ambas superficies usa ambas,
cada una en su superficie, y los tokens compartidos se guardan en `.interface-design/system.md`.

### Fase 3 — Planear

Skill: `superpowers:writing-plans`.

El plan se guarda en `docs/planes/<fecha>-<tema>.md`. Cada tarea del plan nombra el módulo,
el contrato que toca (si alguno), el test que la valida, el doc que actualiza y su puntaje de
`metodo:balanceador` (agente, modelo, esfuerzo, paralelo o en serie). Cada lección activa
que aplique al módulo se vuelve un paso o un test del plan. Un plan grande lo puede
redactar `metodo:planificador`.

El usuario aprueba el plan.

### Fase 4 — Ejecutar

Skills activas a la vez: `superpowers:executing-plans` (o `subagent-driven-development`),
`superpowers:test-driven-development`, `ponytail` (modo full), y las reglas de código de
`metodo:seguridad` siempre.

Con dos o más tareas, **`metodo:balanceador` reparte**: el hilo principal orquesta, cada
tarea va al agente, modelo y esfuerzo que marca su puntaje (`metodo:implementador` por
defecto) y las independientes van en paralelo. Los subagentes no commitean; el orquestador
integra, vuelve a correr los tests y commitea. Tareas de puntaje 2 o menos se hacen en el hilo
principal. Antes de cada ronda, el balanceador mira el uso del plan (§7): no se empieza lo
que no alcanza a terminar, y al llegar al umbral se deja el "Estado para retomar".

Ciclo por tarea del plan:
1. Test que falla.
2. Código mínimo que lo pasa (ponytail).
3. Actualizar `docs/modulos/<modulo>.md` si cambió comportamiento, API o contrato.
4. Commit (`git-flujo`). Un commit por tarea del plan, no por archivo.

Reglas:
- Comentarios según el modo del proyecto (`sin-comentarios`, `minimos`, `completos`). Si no
  está definido en `AGENTS.md`, se pregunta antes del primer código y se guarda.
- Si en medio de la ejecución aparece una decisión no prevista, se **detiene**, se anota en
  la bitácora como decisión, y si es estructural se abre ADR. No se improvisa en silencio.
- Si aparece un error que se pudo prever o un imprevisto que obliga a replanear, además de
  resolverlo se registra la lección (`metodo:lecciones`).
- Si una tarea del plan resulta mal definida, se vuelve a Fase 3 para esa tarea, no se
  adivina.

### Fase 5 — Verificar

Agentes (vía `metodo:balanceador`): `metodo:revisor` tras cada tarea delegada; el revisor de
`ecc-agents` del lenguaje si está instalado; `metodo:auditor-seguridad` si toca auth, datos,
entrada externa, pagos, dependencias o LLM; `ecc-agents:e2e-runner` si hay flujos de UI.

Skills: `superpowers:verification-before-completion`, `ponytail:ponytail-review`,
`impeccable` (modo audit/critique) si hubo UI, `superpowers:requesting-code-review` para
cambios grandes, `metodo:seguridad` (checklist) y `/security-review` de Claude Code si el
cambio toca auth, datos, entrada externa, dependencias o LLM.

Checklist mínimo:
- Tests verdes, ejecutados de verdad (no "deberían pasar").
- Sin secretos en el diff; dependencias nuevas auditadas.
- Ningún módulo importa a otro fuera de su contrato (`check_imports.py` de
  `metodo:arquitectura-modular`, o la regla de lint del proyecto).
- Cada módulo tocado tiene su `docs/modulos/<modulo>.md` al día.
- Comentarios nuevos coherentes con el modo del proyecto y al día con el código.
- Lint y formato limpios.

### Fase 6 — Cerrar

Skills: `metodo:documentacion` (bitácora; la puede escribir `metodo:documentador`),
`superpowers:finishing-a-development-branch`.

- Entrada en `docs/BITACORA.md`: qué se hizo, decisiones tomadas y por quién, imprevistos,
  pendientes, en el nivel de detalle que pida lo que pasó (un aprendizaje o un proceso
  repetible va en `detallado`). Opcional: la línea **Consumo** del balanceador.
- Lecciones nuevas en `docs/LECCIONES.md`; al cerrar una rama, la retro de `metodo:lecciones`.
- ADRs nuevos enlazados desde `docs/README.md`.
- Rama cerrada según `git-flujo` (merge, PR o descarte, según decida el usuario).

## Tabla de arbitraje

Cuando dos skills se solapan, esto decide:

| Conflicto | Gana | Por qué |
|---|---|---|
| Superpowers quiere diseñar en texto vs c4-skills quiere diagrama | Las dos, en orden: brainstorming → c4-model | Son fases distintas |
| Ponytail dice "no abstraigas" vs patrones-diseno sugiere patrón | Ponytail, salvo que el patrón elimine duplicación existente o un punto de variación real ya presente | YAGNI |
| Ponytail quiere quitar validación, manejo de errores o chequeos de permisos por "bloat" | Seguridad | Un control de seguridad no es abstracción especulativa |
| Impeccable y interface-design quieren ambos definir tokens | interface-design define, impeccable audita | Reparto fijo |
| Una skill de terceros comenta (o deja de comentar) distinto al modo del proyecto | El modo de `AGENTS.md` | Regla del proyecto |
| ui-ux-pro-max incluye skills de brand, slides, banner | Ignorar salvo que el usuario las pida | Fuera del alcance del stack |
| Un agente de `ecc-agents` dice "PROACTIVELY" o "MUST BE USED" | `metodo:balanceador` decide si y cuándo se despacha | Un agente no se autoasigna trabajo |
| superpowers `subagent-driven-development` vs `metodo:balanceador` | superpowers define el ciclo implementar → revisar; el balanceador elige agente, modelo y esfuerzo de cada paso | Proceso vs reparto |
| `agent-browser` dice "prefer over any built-in browser" | Para E2E y QA del proyecto, agent-browser si está instalado. Para lo demás, la herramienta de navegador que el usuario prefiera | El usuario decide su navegador |
| Memoria entre sesiones (claude-mem u otra) vs `docs/BITACORA.md` | La bitácora | Versionada, revisable y la lee todo el equipo y toda herramienta |
| Memoria de la herramienta vs `docs/LECCIONES.md` sobre un error a evitar | Las lecciones | Mismo motivo; la memoria personal puede guardar una copia, no la versión buena |
| Terminar el plan vs uso del plan cerca del límite | `metodo:balanceador` §7 | No se empieza lo que no cabe; se deja estado para retomar. El usuario puede pedir seguir |

## Qué NO se hace

- No se empieza a codear "para ver cómo queda" en tareas que tocan contratos.
- No se instalan dependencias sin ADR corto (puede ser de 5 líneas) y entrada en bitácora.
- No se dejan TODOs en código. Van a `docs/BITACORA.md` sección Pendientes.
- No se reescribe un módulo entero cuando el plan decía cambiar una función.
