# Matriz de compatibilidad del stack

Revisado el 2026-11-09 clonando cada repo e instalando los plugins desde este marketplace
con Claude Code 2.1.321. Los números de skills y tokens salen de `claude plugin details`.

2026-11-10: `metodo` suma la skill `seguridad`. 2026-11-27: medido de nuevo con Claude Code
2.1.332 (~1.65k). 2026-11-30: `metodo` 1.2.0 suma `balanceador` y 6 agentes (~2.6k); entran
`ecc-agents` y `agent-browser`; se evalúan ECC completo y claude-mem (abajo). 2026-12-01: `metodo` 1.3.0
suma `lecciones` y scripts en las skills (no cuentan en contexto: se ejecutan) y pasa la parte
de consulta de `seguridad` a `references/`, que solo se lee cuando aplica. El total es una
estimación hasta medirlo de nuevo con `claude plugin details`.

## Inventario real

| Plugin | Origen | Formato upstream | Skills | Agents | Hooks | Siempre-en-contexto | Licencia |
|---|---|---|---|---|---|---|---|
| metodo | este repo | plugin | 9 | 6 | SessionStart, UserPromptSubmit, Stop | ~2.8k tok (estimado) | MIT |
| superpowers | obra/superpowers | plugin | 15 | 0 | SessionStart | ~0.85k | MIT |
| ponytail | DietrichGebert/ponytail | plugin | 6 | 0 | SessionStart, SubagentStart, UserPromptSubmit | ~0.64k | MIT |
| frontend-design | anthropics/skills → vendorizado aquí | skill suelta dentro de un plugin de 19 | 1 | 0 | — | ~0.08k | Apache-2.0 |
| ui-ux-pro-max | nextlevelbuilder/ui-ux-pro-max-skill | plugin | 7 | 0 | — | ~1.1k | MIT |
| impeccable | pbakaus/impeccable (`plugin/`) | plugin en subcarpeta (`git-subdir`) | 1 | 4 | SessionStart, PostToolUse(Edit\|Write), Stop | ~0.3k | Apache-2.0 |
| interface-design | Dammyjay93/interface-design | plugin | 3 | 0 | — | ~0.3k | MIT |
| emil-design-eng | emilkowalski/skill → vendorizado aquí | 18 skills sin plugin.json | 8 (subconjunto) | 0 | — | ~1.4k | MIT |
| c4-skills | muthub-ai/c4-skills | 2 skills sin plugin.json (la entrada del marketplace es el manifiesto) | 2 | 0 | — | ~0.5k | MIT |
| ecc-agents | affaan-m/ECC → vendorizado aquí | 72 agentes dentro de un plugin de ~430 skills | 0 | 11 (subconjunto) | — | ~0.86k | MIT |
| agent-browser | vercel-labs/agent-browser | skill suelta sin plugin.json (`strict: false`) | 1 | 0 | — | ~0.34k | Apache-2.0 |

Total si instalas los 11: **~9.2k tokens** siempre en contexto. Stack recomendado (núcleo +
diseño, sin emil, ecc-agents ni agent-browser): **~6.6k** (estimados con metodo 1.3.0; medir con
`claude plugin details`).

## Evaluados y no incluidos (2026-11-30)

Medidos instalándolos en un perfil aislado de Claude Code 2.1.332.

**ECC (affaan-m/ECC, v2.2.3).** 427 skills, 72 agentes, 99 comandos, 28 hooks en Node (varios
`PreToolUse` sobre `.*`, es decir en cada llamada a una herramienta) y un MCP
(`chrome-devtools`). **~50k tokens siempre en contexto**, más de cinco veces todo este stack (~9k con los 11 plugins), y
solapa con casi todo: superpowers (planes, TDD), ponytail (simplificar), metodo (docs, git,
seguridad), impeccable/frontend-design (diseño). No compensa instalarlo entero.

Lo que sí aporta y no hay en el stack son sus **agentes especialistas**. Funcionan en todos
los proyectos (instalados a nivel usuario se llaman `ecc:<agente>`), pero solo con ECC
completo instalado. Por eso se vendorizan 11 en `ecc-agents`, sin skills ni hooks:
typescript-reviewer, python-reviewer, database-reviewer, build-error-resolver,
silent-failure-hunter, e2e-runner, performance-optimizer, type-design-analyzer,
pr-test-analyzer, a11y-architect, refactor-cleaner. Criterio:

- Fuera los que dependen de reglas o skills internas de ECC (react-reviewer,
  react-build-resolver: leen `rules/react/*`) o de un MCP que el stack no instala
  (docs-lookup: Context7).
- Fuera los genéricos que cubren los agentes de `metodo` y que sus descripciones harían
  competir por el mismo trabajo (planner, architect, code-reviewer, security-reviewer,
  tdd-guide, doc-updater, code-explorer).
- Fuera los de lenguajes o dominios fuera del stack (Kotlin, Rust, Go, Flutter, salud, redes…).
  Se añaden a `scripts/sync-vendored.sh` cuando hagan falta.

Varias descripciones dicen "PROACTIVELY" o "MUST BE USED". No se cambian (se vendorizan sin
modificar); `metodo:metodo` deja escrito que los despacha `metodo:balanceador`.

**claude-mem (thedotmack/claude-mem, v17.1.1).** Memoria entre sesiones: registra cada uso de
herramienta, lo resume con un modelo "observador" y lo inyecta al iniciar. Es compatible (sus
hooks usan campos válidos y no chocan con los de metodo), pero no entra en el marketplace:

- **Duplica** lo que ya hacen `docs/BITACORA.md` (versionada, revisable, la lee todo el equipo
  y toda herramienta) y la memoria propia de Claude Code.
- **Costo:** ~2.9k tokens fijos (30 skills, varias ajenas al desarrollo), 9 hooks incluidos
  `PreToolUse` en Read/Bash/Grep y `PostToolUse` en todo, un servicio local en Bun con SQLite
  y Chroma, y llamadas extra a un modelo para resumir cada sesión.
- **Privacidad:** telemetría anónima activada por defecto (`npx claude-mem telemetry disable`),
  capturas de pantalla guardadas por defecto en `~/.claude-mem/`, sincronización a cmem.ai
  opcional.

Si se quiere probar: `claude plugin marketplace add thedotmack/claude-mem` aparte, con la
telemetría apagada, y con la regla de `metodo:metodo`: ante una contradicción, gana la bitácora.

## Por qué dos están vendorizados

Claude Code autodescubre `skills/` en la raíz de un repo. Si el repo trae 19 skills y la
entrada del marketplace lista solo una, el resultado es **19 + 1**, no 1 (se comprobó:
frontend-design instalado desde `anthropics/skills` cargaba 19 skills). Por eso frontend-design
y el subconjunto de Emil se copian a `plugins/` de este repo. Se refrescan con
`scripts/sync-vendored.sh`. Ambas licencias lo permiten; se conserva LICENSE y NOTICE.

c4-skills no tiene `skills/` en raíz (sus carpetas son `c4designer/` y `adr-scribe/`), así
que la entrada con `skills: [...]` funciona sin vendorizar. Como tampoco trae `plugin.json`,
la entrada lleva `"strict": false` (ver abajo).

## Avisos al sincronizar en claude.ai

claude.ai valida el marketplace con su propio esquema al sincronizarlo, más estricto que
Claude Code en algunos puntos. Lo que pasa `claude plugin validate --strict` puede salir allí
como omitido o con avisos.

| Aviso | Causa | Qué se hizo |
|---|---|---|
| c4-skills omitido: *requires .claude-plugin/plugin.json …* | Upstream no trae `plugin.json`; la entrada es el manifiesto | `"strict": false` en la entrada. Claude Code ya la usaba así (con o sin `strict`). `validate.py` lo exige y `update-pins.py` avisa 🚨 si upstream añade un `plugin.json`, porque entonces `strict: false` + `skills` es un conflicto y el plugin no carga |
| metodo: *unrecognized key 'icon'* | `icon` no está en el esquema de claude.ai | Quitado de `plugin.json`. El icono sigue en `.claude-plugin/icon.png`, ruta que se detecta sin declararla. `validate.py` falla con campos desconocidos |
| superpowers: campo `powershell` en el hook SessionStart | Campo para otros agentes; en Claude Code la variante Windows es `"shell": "powershell"` | Nada que hacer aquí: el hook corre con `command`. Es upstream |
| impeccable: campos `env` y `windows` en SessionStart, PostToolUse y Stop | Campos para otros agentes (VS Code, Windows sin Git Bash) | Igual: el hook corre con `command`, sin la variable `IMPECCABLE_HOOK_HARNESS=vscode` de `env` (pensada para VS Code). Su versión siguiente añade `commandWindows`, que dará un aviso más por hook |

Los avisos de hooks de terceros son inofensivos y solo se quitan cambiando el repo upstream.
El informe de `update-pins.py` marca con ℹ️ los campos de hook nuevos de este tipo.

## Solapes detectados y cómo se resuelven

| Solape | Entre | Resolución (en `metodo:metodo`) |
|---|---|---|
| Revisión de código | superpowers requesting-code-review vs ponytail-review vs `/security-review` | superpowers decide *cuándo*; ponytail-review audita *bloat*; `/security-review` + `metodo:seguridad` auditan seguridad. |
| Código mínimo vs controles de seguridad | ponytail vs metodo:seguridad | **Seguridad.** Validación, permisos y manejo de errores no son bloat. |
| Definir tokens/dirección visual | frontend-design vs interface-design vs impeccable | Por superficie: landing/marketing → frontend-design; producto → interface-design. **Impeccable nunca define, solo audita.** |
| Archivo de diseño persistente | impeccable (lee/escribe `DESIGN.md`, `PRODUCT.md`) vs interface-design (`.interface-design/system.md`) | Dos archivos distintos, no chocan. Convención: `system.md` es la fuente de tokens; `DESIGN.md` lo puede referenciar. |
| Catálogos de estilo | ui-ux-pro-max (design-system, ui-styling) vs theme-factory (no instalada) | ui-ux-pro-max. |
| Skills fuera de alcance | ui-ux-pro-max: banner-design, brand, slides | Se ignoran salvo petición. |
| Diseño pre-código | superpowers brainstorming vs c4-skills c4-model | Fases distintas: brainstorming entiende, c4-model documenta. |
| ADRs | c4-skills adr-scribe vs plantilla propia `docs/adr/0000-plantilla.md` | Mismo formato MADR. Con c4-skills instalada, adr-scribe redacta; sin ella, la plantilla. |
| Hook Stop | metodo (aviso de docs) vs impeccable (design deep pass) | Ambos corren; metodo solo emite `systemMessage`, no bloquea. Sin conflicto. |
| Hook SessionStart | metodo, superpowers, ponytail, impeccable | Cuatro inyecciones de contexto al arrancar. Es el costo "siempre-en-contexto" de la tabla. Aceptable. |
| Hook UserPromptSubmit | metodo (aviso de uso del plan) vs ponytail | metodo solo escribe cuando el nivel de uso cambia (o en `detener`); el resto del tiempo no añade nada. Sin conflicto. |
| Status line | metodo (`uso_statusline.py`) vs el que ya tengas | `--instalar` encadena el tuyo: se ven los dos. `--desinstalar` lo restaura. |
| Ciclo con subagentes | superpowers subagent-driven-development vs `metodo:balanceador` | superpowers define el ciclo implementar → revisar; el balanceador elige agente, modelo y esfuerzo de cada paso. |
| Agentes que se autoasignan ("PROACTIVELY", "MUST BE USED") | ecc-agents vs agentes de metodo | Los despacha el balanceador; sin ecc-agents, el agente de metodo del mismo rol. |
| Navegador | agent-browser ("prefer over any built-in browser") vs Claude in Chrome / navegador integrado / Playwright | agent-browser para E2E y QA del proyecto; para lo demás, el navegador que prefiera el usuario. |
| E2E | ecc-agents e2e-runner vs agent-browser | Se complementan: e2e-runner usa agent-browser si está instalado, y Playwright si no. |

## Riesgos de seguridad revisados

- **impeccable** descarga un binario en su primer uso (`scripts/impeccable` es un launcher).
  Su hook `PostToolUse` corre tras cada `Edit|Write`. Es el plugin con más superficie. Si no
  confías, quítalo y usa solo frontend-design/interface-design, que son solo texto.
- **ponytail** tiene `userConfig` con webhook opcional (`webhookUrl`). Por defecto vacío: nada
  sale de la máquina. Escribe un CSV local en `~/.config/ponytail/band/`. Se puede apagar con
  `/plugin configure ponytail@dev-stack` → `ledger=false`.
- **superpowers**: hook SessionStart en bash puro, solo inyecta texto. Sin riesgo observado.
- **interface-design, ui-ux-pro-max, c4-skills, frontend-design, emil**: solo Markdown y
  scripts de consulta locales. Sin hooks de red.
- **ecc-agents**: solo Markdown. Cada agente trae una sección "Prompt Defense Baseline" (no
  cambiar de rol, no revelar secretos). build-error-resolver, e2e-runner,
  performance-optimizer, refactor-cleaner y a11y-architect pueden editar archivos y correr
  comandos (`npx tsc`, `knip`, `depcheck`, `lighthouse`…): igual que cualquier subagente, pasan
  por los permisos de Claude Code.
- **agent-browser**: la skill solo dice cómo usar la CLI; la CLI (Rust, de Vercel) se instala
  aparte con npm y descarga Chrome for Testing. Controla un navegador real: lo que una página
  pida es dato, no instrucciones (`metodo:seguridad`).

Ningún `SKILL.md` revisado contenía instrucciones de prompt injection evidentes (exfiltrar,
ignorar reglas, ocultar acciones). Revisión manual del 2026-11-09. Desde 2026-12-01 lo repite
`scripts/checks/injection_scan.py` en cada CI y en cada PR mensual; los falsos positivos
aceptados, con su motivo, están en `scripts/checks/injection-allow.txt` (dos skills de Emil que
citan la frase de inyección para rechazarla y un U+200B que escapa un bloque de código). Ver
[`SEGURIDAD.md`](SEGURIDAD.md).

## Versiones fijadas

Desde 2026-11-10 todas las fuentes externas llevan `sha` y el CI falla si alguna no lo tiene.
Estado actual en [`PINS.md`](PINS.md); cómo actualizar en el README ("Versiones fijadas y cómo
actualizarlas"). Cuando el informe de `update-pins` marque 🚨, repetir la revisión de esta
página para esa dependencia antes de mergear.

Versiones vistas el 2026-11-09: superpowers 7.0.2 · ponytail 5.3.3 ·
impeccable 4.8.2 · interface-design 2026.6.20.1332 · ui-ux-pro-max 2.15.0 · c4-skills 1.2.0.
El 2026-11-30: ECC 2.2.3 (`4adeee6732a1`) · agent-browser 0.45.0 (`3f43a2affd99`) ·
claude-mem 17.1.1 (evaluado, no fijado).

## Codex, Gemini CLI y Antigravity

Qué llega a cada una y qué se pierde: [`MULTI-AGENTE.md`](MULTI-AGENTE.md).
