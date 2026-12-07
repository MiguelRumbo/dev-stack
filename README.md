# dev-stack

Marketplace personal de plugins para Claude Code. Junta las skills de terceros que uso con
un plugin propio (`metodo`) que dice cómo trabajamos: fases, arquitectura modular por
contratos, patrones, documentación en `docs/` con bitácora, convenciones de git, seguridad
(OWASP, ISO 27001, IA) y un balanceador que reparte el trabajo entre subagentes por modelo y
esfuerzo.

También se instala en **Codex, Gemini CLI y Antigravity** con
`bash scripts/install-agents.sh <herramienta>` (ver [`docs/MULTI-AGENTE.md`](docs/MULTI-AGENTE.md)).

## Instalar

```bash
# 1. Registrar el marketplace (una vez por máquina)
claude plugin marketplace add <tu-usuario>/dev-stack

# 2. Núcleo (siempre)
claude plugin install metodo@dev-stack
claude plugin install superpowers@dev-stack
claude plugin install ponytail@dev-stack

# 3. Diseño (si el proyecto tiene UI)
claude plugin install frontend-design@dev-stack     # landing, marketing, sitios
claude plugin install interface-design@dev-stack    # dashboards, apps de producto
claude plugin install ui-ux-pro-max@dev-stack       # catálogo de estilos/paletas/fuentes
claude plugin install impeccable@dev-stack          # auditoría de diseño

# 4. Opcionales
claude plugin install emil-design-eng@dev-stack     # animación, Expo/React Native
claude plugin install c4-skills@dev-stack           # C4 + ADR, por proyecto facturable
claude plugin install ecc-agents@dev-stack          # 11 subagentes especialistas de ECC
claude plugin install agent-browser@dev-stack       # navegador por CLI para E2E y QA
```

`agent-browser` necesita además su CLI: `npm i -g agent-browser && agent-browser install`.

Dentro de una sesión funciona igual con `/plugin marketplace add …` e `/plugin install …`.

Para que un proyecto registre el marketplace solo, en `.claude/settings.json` del proyecto:

```json
{
  "extraKnownMarketplaces": {
    "dev-stack": { "source": { "source": "github", "repo": "<tu-usuario>/dev-stack" } }
  },
  "enabledPlugins": {
    "metodo@dev-stack": true,
    "superpowers@dev-stack": true,
    "ponytail@dev-stack": true
  }
}
```

## Empezar un proyecto

```
/metodo:init
```

Crea `AGENTS.md` (las instrucciones del proyecto, que leen Claude Code, Codex, Gemini CLI y
Antigravity), `CLAUDE.md` y `GEMINI.md` que lo importan, `docs/` (índice, arquitectura,
bitácora, lecciones, ADRs, plantilla de módulo, `seguridad.md`), `.metodo/uso.json` (umbrales
de uso del plan), `.gitignore` y, si eliges arquitectura modular, la regla de lint contra
imports cruzados. Las plantillas las copia un script que nunca sobrescribe. En un proyecto que
solo tiene `CLAUDE.md`, lo migra a `AGENTS.md`. Después, cualquier tarea no trivial pasa por
`metodo:metodo`.

En Claude Code, una vez por máquina, el status line de `metodo` le da al balanceador el % de
la ventana de 5 h y 7 días del plan. Te lo propone `/metodo:init`, o pídelo: "instala el status
line de uso de metodo". Corre `skills/balanceador/scripts/uso_statusline.py --instalar`, que
copia los scripts a `~/.claude/metodo/`, edita `~/.claude/settings.json` con respaldo y encadena
el status line que ya tengas (`--desinstalar` lo deja como estaba). Al actualizar `metodo`,
repítelo.

## Cómo encaja

```mermaid
flowchart LR
  subgraph F[Fases de metodo:metodo]
    F1[1 Entender] --> F2[2 Diseñar] --> F3[3 Planear] --> F4[4 Ejecutar] --> F5[5 Verificar] --> F6[6 Cerrar]
  end
  F1 -.- B1[superpowers:brainstorming]
  F2 -.- B2[arquitectura-modular · patrones · seguridad · diseño UI · c4-skills]
  F3 -.- B3[writing-plans + puntaje del balanceador]
  F4 -.- B4[balanceador: uso del plan → ronda → implementador → revisor]
  F5 -.- B5[revisor · auditor-seguridad · ecc-agents · impeccable]
  F6 -.- B6[documentacion: bitácora por nivel · lecciones · git-flujo]
  B6 -->|lecciones activas| H[hook SessionStart]
  H --> F1
```

## Qué hace cada pieza

| Plugin | Rol en el flujo | Fase |
|---|---|---|
| **metodo** (propio) | Árbitro. Fases, qué skill cuándo, arquitectura modular, patrones, docs, git, seguridad, lecciones aprendidas. `balanceador` (con presupuesto de uso) + 6 agentes (explorador, planificador, implementador, revisor, auditor-seguridad, documentador). Scripts para lo determinista: puntaje, uso y tokens, imports cruzados, scaffold, bitácora y lecciones | Todas |
| **superpowers** | Brainstorm, plan, TDD, debugging, verificación, cierre de rama | 1–6 |
| **ponytail** | Código mínimo que funciona; revisión de bloat; respuestas compactas | 4–5 |
| **ui-ux-pro-max** | Propone estilos, paletas, fuentes, guías por stack | 2 |
| **frontend-design** | Decide dirección visual en landing/marketing | 2 |
| **interface-design** | Decide dirección y tokens en producto; persiste en `.interface-design/system.md` | 2, 5 |
| **impeccable** | Audita y pule lo construido. No decide dirección | 5 |
| **emil-design-eng** | Animación y microinteracciones, incl. Expo | 2, 4 |
| **c4-skills** | Diagramas C4 (`c4-model`) y ADRs (`adr-scribe`) | 2, 6 |
| **ecc-agents** | Revisores TS/Python/BD, builds rotos, fallos silenciosos, E2E, rendimiento, tipos, cobertura, accesibilidad, código muerto. Los despacha el balanceador | 4, 5 |
| **agent-browser** | Navegador por CLI: E2E, QA exploratorio, formularios, capturas | 5 |

### El balanceador

Con dos o más tareas en un plan, `metodo:balanceador` puntúa cada una (alcance, riesgo ×2,
incertidumbre, contexto, verificabilidad; de 0 a 18) y de ahí sale el tier:

| Puntaje | Tier | Claude Code | Agente típico |
|---|---|---|---|
| 0–4 | ligero | haiku · low | explorador, documentador |
| 5–8 | medio | sonnet · medium | implementador |
| 9–12 | alto | opus · high | planificador, auditor-seguridad |
| 13–18 | crítico | opus · xhigh | se parte en tareas más chicas |

Riesgo 3 (auth, pagos, datos personales, producción) sube a tier alto como mínimo; tareas de
2 o menos no se delegan; el revisor nunca va en un tier menor que el implementador; las
independientes van en paralelo (3–4 a la vez); los subagentes no commitean. El equivalente
en Codex, Gemini y Antigravity está en
[`plugins/metodo/skills/balanceador/HERRAMIENTAS.md`](plugins/metodo/skills/balanceador/HERRAMIENTAS.md).

**Uso del plan.** Antes de cada ronda, `uso.py estado` y `uso.py ronda` dicen el % usado de
las ventanas del plan y si la ronda cabe antes del umbral. Niveles por defecto: `avisar` a 70 %
(máximo 2 en paralelo), `cerrar` a 85 % (no se empieza nada nuevo; se deja "Estado para
retomar" en el plan) y `detener` a 95 %, con 10 % de reserva. Todo se ajusta por proyecto en
`.metodo/uso.json` y por cuenta en `~/.config/metodo/uso.json`. Un hook avisa a Claude cuando
el nivel cambia. En Codex se leen sus `rate_limits`; en Gemini y Antigravity, que no exponen el
%, se usa un presupuesto de tokens.

**Tokens y caché.** `uso.py tokens` desglosa la sesión (sin caché, leídos de caché, escritos,
salida; por modelo y por subagente) y calcula cuánto ayudó la caché como equivalente en tokens
de entrada, con los multiplicadores de la API. Es una métrica para comparar, no un precio.

### Bitácora y lecciones

La bitácora tiene tres niveles (`breve`, `normal`, `detallado`); el proyecto fija el mínimo y
una entrada sube a `detallado` cuando hubo aprendizaje, un proceso que se repetirá o un
incidente: se escribe como una receta, con pasos, comandos, por qué y cómo repetirlo.
`docs/LECCIONES.md` guarda los errores y los imprevistos con su causa, la regla que los evita
y cómo detectarlos; el hook de inicio inyecta la regla de cada lección activa, y la retro de
`metodo:lecciones` promueve las que se repiten a `AGENTS.md`, a un check automático o a una
skill del stack.

### Evaluados y no incluidos

- **ECC completo** (affaan-m/ECC): ~430 skills, 72 agentes y 28 hooks; ~50k tokens fijos por
  sesión, más de cinco veces todo este stack. Se toman solo 11 agentes (`ecc-agents`).
- **claude-mem**: memoria entre sesiones. Funciona con el stack, pero duplica lo que hacen
  `docs/BITACORA.md` y la memoria de Claude Code, cuesta ~2.9k tokens fijos más 9 hooks y un
  servicio local, gasta tokens extra resumiendo cada sesión y trae telemetría activada.
  Detalle en [`docs/COMPATIBILIDAD.md`](docs/COMPATIBILIDAD.md).

El detalle de fases, reparto y arbitraje está en
[`plugins/metodo/skills/metodo/SKILL.md`](plugins/metodo/skills/metodo/SKILL.md).

## Dónde va cada instrucción

| Quiero que el agente… | Va en |
|---|---|
| …siga el mismo método en **todos** mis proyectos | `plugins/metodo/skills/*` (este repo) |
| …sepa cosas de **un** proyecto (stack, comandos, reglas propias) | `AGENTS.md` del proyecto (plantilla en `plugins/metodo/templates/AGENTS.md`); `CLAUDE.md` y `GEMINI.md` lo importan |
| …haga algo solo en Claude Code o solo en Gemini/Antigravity | `CLAUDE.md` o `GEMINI.md` del proyecto, debajo del import |
| …recuerde qué se hizo y qué se decidió | `docs/BITACORA.md` del proyecto |
| …entienda un módulo sin leer el código | `docs/modulos/<modulo>.md` |
| …sepa por qué se eligió X y no Y | `docs/adr/` |
| …sepa qué datos son sensibles y qué amenazas hay | `docs/seguridad.md` |
| …siga un plan de implementación | `docs/planes/` |
| …use una regla de diseño visual del proyecto | `.interface-design/system.md` (y `DESIGN.md` si usas impeccable) |

Regla práctica: si una instrucción la repetirías en dos proyectos, es del stack; si no, del
`AGENTS.md`. `AGENTS.md` se mantiene corto porque las reglas gordas viven en las skills.

## Mantener el marketplace

Requisitos locales: Git Bash (en Windows), Python 3.8+ y, para la validación oficial, Node.

### CI: local y en GitHub

```bash
bash scripts/ci.sh              # validación propia + tests + seguridad sin red
bash scripts/ci.sh --claude     # además `claude plugin validate --strict` (usa npx si no hay claude)
bash scripts/ci.sh --seguridad  # solo el grupo de seguridad; con --red, también contra upstream
```

GitHub Actions corre el mismo script en cada push a `main` y en cada PR, en Linux y Windows
(`.github/workflows/ci.yml`), más un job `seguridad` con red y herramientas fijadas
(gitleaks, zizmor, actionlint y NVIDIA SkillSpector). Para revisar una skill antes de instalarla,
usa `metodo:skill-inspector`. Para ejecutar el escaneo automático local, usa
`bash scripts/ci.sh --seguridad --skillspector` con SkillSpector en el PATH.

Qué se comprueba: JSON y manifiestos válidos, plugins de terceros fijados a un `sha`, skills con
frontmatter correcto, rutas de hooks y plantillas, referencias `metodo:<skill>` y `metodo:<agente>` existentes,
frontmatter de agentes (modelo y esfuerzo válidos), ningún nombre personal en
skills/plantillas, `SKILL.md` de menos de 500 líneas con sus scripts y referencias existentes,
scripts compatibles con Python 3.8, las pruebas de los hooks y de los scripts de las skills, los paquetes para Codex/Gemini/Antigravity
(`scripts/tests/harness.py`; con `gemini extensions validate` si está instalado), la suite de
evals bien formada y la validación oficial de Claude Code con `--strict` (los avisos también
fallan). En seguridad: prompt injection en todo `plugins/`, copias vendorizadas iguales a su
manifiesto de hashes y, con red, idénticas a upstream y con cada `sha` en la historia del repo
original; secretos y workflows. Detalle en [`docs/SEGURIDAD.md`](docs/SEGURIDAD.md). Cómo
medir si el stack ayuda (evals contra no tener plugins y contra las skills sueltas):
[`docs/EVALS.md`](docs/EVALS.md).

También lo que claude.ai rechaza al sincronizar el marketplace aunque Claude Code lo acepte:
campos de `plugin.json` o de hooks que no reconoce (como `icon`; el icono se toma solo de
`.claude-plugin/icon.png`) y entradas que declaran `skills`, `hooks`, etc. sin `"strict": false`
(necesario cuando upstream no trae `plugin.json`, como c4-skills). Ver
[`docs/COMPATIBILIDAD.md`](docs/COMPATIBILIDAD.md#avisos-al-sincronizar-en-claudeai).

### Versiones fijadas y cómo actualizarlas

Cada plugin de terceros está fijado a un commit (`sha` en `marketplace.json`) y las copias
vendorizadas a `scripts/vendored.lock`. Así un cambio upstream no te cambia el comportamiento.
Estado actual en [`docs/PINS.md`](docs/PINS.md).

- **Automático:** el día 1 de cada mes `update-pins.yml` busca versiones nuevas y, en un job de
  solo lectura, corre el CI completo y los chequeos de seguridad con ellas: prompt injection en
  lo añadido, procedencia de cada `sha`, copias vendorizadas contra upstream, rutas que toca,
  secretos y workflows. Un segundo job reconstruye el mismo cambio (mismo hash de árbol), abre
  el PR con el informe de riesgo por dependencia (🚨 hooks/manifiesto/MCP que se ejecutan
  solos, ⚠️ scripts, ➕ skills nuevas, 🔎 líneas sospechosas, hallazgos de prompt injection,
  ℹ️ campos de hook que claude.ai marcará), publica el estado `seguridad` (🔴 bloquea, 🟡 pide
  revisar, 🟢 limpio) y pide revisión a Copilot como segunda opinión. El PR **nunca se mergea
  solo**: lo revisas y decides. También se lanza a mano desde Actions → "Actualizar versiones
  fijadas" (opcionalmente para una sola dependencia).
- **Manual:**
  ```bash
  python scripts/update-pins.py                       # qué hay nuevo
  python scripts/update-pins.py --apply --report r.md # fijar lo nuevo + informe
  bash scripts/sync-vendored.sh                       # traer copias vendorizadas al sha fijado (y sus hashes)
  bash scripts/ci.sh --claude --red
  ```

Configuración necesaria en GitHub (una vez): permitir que Actions cree PR, una regla sobre
`main` que exija el estado `seguridad`, la revisión automática de Copilot y, opcional, el
secreto `COPILOT_REVIEW_TOKEN`. Pasos en [`docs/SEGURIDAD.md`](docs/SEGURIDAD.md#configuración-en-github-una-vez).

### Versión de los plugins de este repo

Claude Code solo entrega una copia nueva de un plugin cuando cambia su `version` en
`plugin.json`. Por eso `metodo`, `frontend-design`, `emil-design-eng` y `ecc-agents` llevan `version`, y el CI
(`scripts/checks/versions.py`) falla si un PR cambia algo dentro de `plugins/<x>/` sin subirla.
Así cada versión corresponde a un solo contenido y los usuarios solo reciben lo que publicas
a propósito, aunque `main` siga avanzando.

```bash
python scripts/bump-version.py metodo patch   # o minor / major
```

- **patch:** arreglos y ajustes de texto. **minor:** skill, hook o plantilla nuevos.
  **major:** cambio que obliga a tocar proyectos ya inicializados.
- `sync-vendored.sh` sube patch en las copias vendorizadas cuando su contenido cambia, así que
  el PR mensual de `update-pins.yml` ya sale versionado.
- En local, `versions.py` compara con `origin/main`; en GitHub, con la base del PR o con el
  commit anterior del push.
- **Tags:** cuando llega a `main` una versión nueva, `release-tags.yml` crea
  `<plugin>--v<version>` (por ejemplo `metodo--v1.1.1`) en ese commit. Así queda registrado qué
  es cada versión, y es la convención con la que Claude Code resuelve rangos de versión si otro
  plugin depende de uno de estos. Para ver qué falta sin crear nada: `bash scripts/tag-releases.sh`.

### Otras notas

- `docs/COMPATIBILIDAD.md` tiene la matriz de solapes y la revisión de seguridad; repasarla
  cuando el informe de actualización marque 🚨.
- Los hooks de `metodo` son bash: en Windows necesitan Git Bash en el PATH.
- `.gitattributes` fuerza saltos LF: con CRLF los `.sh` fallan en Linux.

## Estructura

```
dev-stack/
  .claude-plugin/marketplace.json
  plugins/
    metodo/                 # plugin propio
      skills/{metodo,balanceador,arquitectura-modular,patrones-diseno,documentacion,git-flujo,seguridad,skill-inspector,lecciones,init}/
        */scripts/          # lo determinista: puntaje, uso, statusline, imports, scaffold, bitácora, lecciones
        */references/       # lo de consulta, cargado solo cuando hace falta (ISO 27001, IA, plantillas)
      agents/               # explorador, planificador, implementador, revisor, auditor-seguridad, documentador
      hooks/                # SessionStart: método + lecciones + uso; UserPromptSubmit: aviso de uso; Stop: docs pendientes
      templates/            # AGENTS.md, CLAUDE.md, GEMINI.md y docs/ que copia /metodo:init
      evals/                # suite de claude plugin eval (comportamiento, con y sin el plugin)
    frontend-design/        # vendorizado de anthropics/skills
    emil-design-eng/        # vendorizado (subconjunto) de emilkowalski/skill
    ecc-agents/             # vendorizado (11 agentes) de affaan-m/ECC
  .github/workflows/        # ci.yml (cada push/PR), update-pins.yml (mensual), release-tags.yml
  scripts/
    ci.sh                   # CI local = CI en GitHub
    update-pins.py          # buscar/fijar versiones nuevas + informe de riesgo
    sync-vendored.sh        # copias vendorizadas al sha de vendored.lock (sube su version si cambian)
    bump-version.py         # subir version de un plugin de este repo
    tag-releases.sh         # tags <plugin>--v<version> que falten (lo usa release-tags.yml)
    build-harness.py        # empaqueta el stack para Codex, Gemini CLI o Antigravity
    install-agents.sh       # build-harness.py --install
    vendored.lock
    checks/validate.py      # validación estructural (incluida la suite de evals)
    checks/versions.py      # plugin cambiado => version subida
    checks/injection_scan.py  # prompt injection y cambios de riesgo (+ injection-allow.txt)
    checks/integrity.py     # cada sha está en la historia del repo original
    checks/vendored_hashes.py # copias vendorizadas = manifiesto (vendored.sha256) = upstream
    checks/veredicto.py, rutas-actualizacion.sh, cuerpo-pr.sh  # piezas del PR mensual
    instalar-herramientas-seguridad.sh  # zizmor (pip con hash), gitleaks y actionlint (go)
    evals/comparar.py       # nada vs skills sueltas vs stack con claude plugin eval
    tests/hooks.sh          # pruebas de los hooks
    tests/scripts.py        # pruebas de los scripts de las skills
    tests/seguridad.py      # pruebas del escáner, la procedencia y los hashes
    tests/harness.py        # pruebas de los paquetes para otras herramientas
  docs/COMPATIBILIDAD.md
  docs/SEGURIDAD.md         # capas de seguridad, PR mensual y configuración de GitHub
  docs/EVALS.md             # cómo validar que el stack ayuda
  docs/MULTI-AGENTE.md      # Codex, Gemini CLI y Antigravity
  docs/PINS.md              # versiones fijadas (generado)
```

## Licencias

`metodo` es MIT. Los plugins vendorizados conservan su licencia original (Apache-2.0 para
frontend-design, MIT para Emil y para ECC) con sus `LICENSE` y `NOTICE`. Los demás se descargan de sus
repos y no se redistribuyen aquí.
