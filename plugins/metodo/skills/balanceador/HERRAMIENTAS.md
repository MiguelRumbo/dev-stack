# Despachar subagentes en cada herramienta

Las skills del stack hablan de acciones ("lanza un subagente", "pregunta al usuario"). Así se
hacen en cada herramienta. Si tu lista real de herramientas no coincide con esta tabla, manda
tu lista real.

## Nombres

| | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Skill del stack | `metodo:balanceador` | `metodo:balanceador` | `metodo-balanceador` | `metodo-balanceador` |
| Agente del stack | `metodo:implementador` | `metodo-implementador` | `metodo-implementador` | `metodo-implementador` |
| Agente de ECC | `ecc-agents:typescript-reviewer` | `typescript-reviewer` | `typescript-reviewer` | `typescript-reviewer` |
| Skill de un tercero | `superpowers:writing-plans` | `superpowers:writing-plans` | `writing-plans` | `writing-plans` |

`scripts/install-agents.sh` instala los paquetes de Codex, Gemini y Antigravity con esos
nombres. En Gemini y Antigravity las skills no llevan prefijo de plugin, así que las de
`metodo` se instalan como `metodo-<skill>` para no chocar con otras (`init`, `seguridad`).
Las referencias `metodo:<skill>` de las skills se leen como `metodo-<skill>` allí.

## Lanzar un subagente

| | Cómo | Modelo y esfuerzo |
|---|---|---|
| **Claude Code** | Herramienta `Agent` con `subagent_type` = nombre del agente | El agente trae `model` y `effort` en su archivo. El parámetro `model` de la llamada (alias `haiku`, `sonnet`, `opus`) manda sobre el archivo |
| **Codex** | `spawn_agent` con `agent_type` = nombre del agente y `fork_turns: "none"` (contexto limpio) | Pasa siempre `reasoning_effort` del tier. Si pasas `model`, pasa también `reasoning_effort`: si no, vuelve al del modelo. Usa solo modelos de tu lista permitida |
| **Gemini CLI** | La herramienta con el nombre del agente, o `@nombre-del-agente` en el prompt | Heredan el modelo de la sesión. Los subagentes de Gemini no pueden lanzar otros |
| **Antigravity** | `invoke_subagent` con el nombre del agente | El archivo del agente trae `model` (`flash_lite`, `flash`, `pro`) |

En Codex, sin `agent_type` el subagente arranca como `default` o `worker` y no trae las
instrucciones del agente.

## Otras acciones

| Acción | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Cargar una skill | `Skill` | se carga sola por descripción o por nombre | `activate_skill` | se carga sola por descripción |
| Lista de tareas | `TaskCreate` / `TodoWrite` | `update_plan` | `write_todos` | artefacto de tarea (`write_to_file` con `IsArtifact: true`, tipo `task`) |
| Preguntar al usuario | `AskUserQuestion` | pregunta en texto | pregunta en texto | pregunta en texto |
| Archivo de instrucciones del proyecto | `CLAUDE.md` → importa `AGENTS.md` | `AGENTS.md` | `GEMINI.md` → importa `AGENTS.md` | `AGENTS.md` y `GEMINI.md` (suma ambos) |
| Hooks de metodo (inicio de sesión, aviso de docs) | sí | no: el contexto llega por `AGENTS.md` | no: el contexto llega por el `GEMINI.md` de la extensión | no: el contexto llega por `rules/AGENTS.md` del plugin |
| Revisión de seguridad integrada | `/security-review` | — (usa `metodo-auditor-seguridad`) | — | — |
| Uso del plan y tokens (§7) | `scripts/uso.py estado --sesion <id>` (con el status line de metodo) | `scripts/uso.py estado --proveedor codex` | `scripts/uso.py estado --proveedor gemini` (sin % del plan) | manual: `presupuesto_tokens` |
| Id de la sesión | `${CLAUDE_SESSION_ID}` en la skill | no hace falta: toma el rollout más reciente del proyecto | no hace falta | — |

## Configuración recomendada

Codex (`~/.codex/config.toml`), para que un subagente sin tier explícito no herede el modelo
más caro:

```toml
[agents]
default_subagent_reasoning_effort = "medium"
max_concurrent_threads_per_session = 4
```

Gemini CLI (`~/.gemini/settings.json`), para leer también `AGENTS.md` en proyectos que no
tengan `GEMINI.md`:

```json
{ "context": { "fileName": ["AGENTS.md", "GEMINI.md"] } }
```
