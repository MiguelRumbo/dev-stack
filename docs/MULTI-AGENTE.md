# Usar el stack en Codex, Gemini CLI y Antigravity

Claude Code (terminal, escritorio, claude.ai) lee este marketplace tal cual. Las otras tres
herramientas usan otros manifiestos, otro formato de agentes y otros nombres, así que el stack
se **empaqueta** para cada una con un script. Nada de lo empaquetado se commitea: se genera
desde `marketplace.json` y los mismos sha fijados, así que no se desfasa.

Revisado el 2026-11-30 con Codex CLI 0.172.0 y Gemini CLI 0.71.1 (instalados y probados).
Antigravity no se pudo probar (su CLI `agy` no está en npm): sus paquetes siguen la
[referencia de plugins de Antigravity](https://antigravity.google/docs/build-plugins/) y
`scripts/tests/harness.py` revisa esa estructura.

## Instalar

Desde una copia de este repo (Git Bash en Windows):

```bash
git clone https://github.com/MiguelRumbo/dev-stack ~/dev-stack   # una vez
cd ~/dev-stack

bash scripts/install-agents.sh codex          # núcleo: metodo, superpowers, ponytail
bash scripts/install-agents.sh gemini --all   # todo el marketplace
bash scripts/install-agents.sh antigravity --only metodo,superpowers,ecc-agents
```

Para actualizar: `git pull` y volver a correr el mismo comando. Para ver qué se generaría sin
instalar nada: `python scripts/build-harness.py <herramienta> [--all | --only …]`; el resultado
queda en `~/.dev-stack/<herramienta>/`.

| Herramienta | Qué hace el instalador |
|---|---|
| **Codex** | Genera un marketplace local en `~/.dev-stack/codex`, lo registra (`codex plugin marketplace add`), instala los plugins (`codex plugin add <plugin>@dev-stack`) y copia los agentes a `~/.codex/agents/*.toml` |
| **Gemini CLI** | Genera una extensión por plugin y la instala con `gemini extensions install <carpeta>`. Gemini pregunta si confías en cada carpeta: responde que sí |
| **Antigravity** | Genera un plugin por plugin y lo instala con `agy plugin install <carpeta>` |

## Qué se convierte y cómo

| | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Manifiesto | `.claude-plugin/plugin.json` | `.codex-plugin/plugin.json` | `gemini-extension.json` | `plugin.json` |
| Skills de metodo | `metodo:balanceador` | `metodo:balanceador` | `metodo-balanceador` | `metodo-balanceador` |
| Agentes de metodo | `metodo:revisor` (`.md`) | `metodo-revisor` (`.toml` en `~/.codex/agents/`) | `metodo-revisor` (`.md`, `kind: local`) | `metodo-revisor` (`.md`, `model: flash`…) |
| Agentes de ECC | `ecc-agents:typescript-reviewer` | `typescript-reviewer` | `typescript-reviewer` | `typescript-reviewer` |
| Modelo y esfuerzo del agente | `model` + `effort` | `model_reasoning_effort` (el modelo lo pone tu cuenta) | heredado de la sesión | `flash_lite` / `flash` / `pro` |
| Contexto del método al iniciar | hook SessionStart | `AGENTS.md` del proyecto | `GEMINI.md` de la extensión | `rules/AGENTS.md` del plugin |
| Aviso de docs pendientes | hook Stop | — | — | — |
| Lecciones activas al iniciar | hook SessionStart | `AGENTS.md` dice leerlas | igual | igual |
| Uso del plan (balanceador §7) | status line de metodo + hook UserPromptSubmit | `uso.py estado` lee `rate_limits` del rollout | `uso.py` con `presupuesto_tokens` (sin % del plan) | manual con `presupuesto_tokens` |
| Scripts y referencias de las skills | `${CLAUDE_SKILL_DIR}` | `<carpeta de esta skill>` | igual | igual |
| Plantillas de `/metodo:init` | sí | sí | sí | sí |

En Gemini y Antigravity las skills no llevan prefijo de plugin, por eso las de `metodo` se
renombran (`init` chocaría con cualquier otra). El script reescribe las referencias
`metodo:<x>` dentro de skills y agentes para que apunten al nombre nuevo. La tabla completa de
herramientas equivalentes (lanzar subagentes, listas de tareas…) está en
`plugins/metodo/skills/balanceador/HERRAMIENTAS.md`, que viaja con el paquete.

**No se copian hooks** de ningún plugin empaquetado: el formato y los eventos de cada
herramienta son distintos y un hook mal traducido corre en cada sesión. Lo que hacían los de
`metodo` lo cubren `AGENTS.md` / `GEMINI.md` / `rules/AGENTS.md`.

## Plugins de terceros

| Plugin | Codex | Gemini CLI | Antigravity |
|---|---|---|---|
| superpowers | nativo (su repo, en el sha fijado) | nativo (copia en el sha fijado) | nativo (copia en el sha fijado) |
| ponytail | nativo | nativo | empaquetado |
| ui-ux-pro-max, impeccable, interface-design, c4-skills, agent-browser | empaquetado | empaquetado | empaquetado |

"Nativo" = el repo upstream ya trae el manifiesto de esa herramienta; se instala tal cual,
con sus hooks. "Empaquetado" = solo skills y agentes. Pierden en el camino:

- **impeccable**: su hook PostToolUse (revisión automática tras editar UI). Sus skills y sus 4
  agentes sí llegan; pide `/impeccable audit` a mano.
- **interface-design**: sus comandos de `.claude/commands`. La skill llega.
- **agent-browser**: nada, es una skill que llama a la CLI `agent-browser`. Hay que instalarla
  igual que en Claude Code.
- Una skill que llama scripts con `${CLAUDE_PLUGIN_ROOT}` (ui-ux-pro-max en uno de sus
  pasos) puede necesitar que le digas la ruta del plugin.

## En cada proyecto

`/metodo:init` (en Gemini y Antigravity, la skill `metodo-init`) crea:

- **`AGENTS.md`**: las instrucciones del proyecto, comunes a todas. Codex lo lee directo;
  Antigravity también (y suma `GEMINI.md`).
- **`CLAUDE.md`**: `@AGENTS.md` y lo propio de Claude Code.
- **`GEMINI.md`**: `@./AGENTS.md` y lo propio de Gemini CLI y Antigravity. Opcional.

Un proyecto viejo con todo en `CLAUDE.md` sigue funcionando en Claude Code. El hook de inicio
propone migrarlo a `AGENTS.md` con `/metodo:init` para que lo lean las otras.

Configuración recomendada (una vez por máquina):

- **Codex** (`~/.codex/config.toml`): `[agents] default_subagent_reasoning_effort = "medium"` y
  `max_concurrent_threads_per_session = 4`, para que un subagente sin tier no herede el
  esfuerzo más caro.
- **Gemini CLI** (`~/.gemini/settings.json`): `{"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}}`,
  para que lea `AGENTS.md` en proyectos sin `GEMINI.md`.
