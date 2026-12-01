---
name: documentacion
description: >
  Reglas de documentación del proyecto: docs/ con un .md por módulo, índice, ADRs, planes,
  la bitácora (docs/BITACORA.md) con su nivel de detalle (breve, normal o detallado: un
  aprendizaje o un proceso repetible se cuenta como receta) y el modo de comentarios en
  código. Usar al terminar una tarea, al crear o cambiar un módulo, antes del primer código
  si falta el modo de comentarios, al final de cada sesión, o cuando digan "documenta",
  "bitácora", "anota esto", "registra la decisión", "qué hicimos", "comentarios",
  "docstrings". Documentation rules, comments policy, module docs, work log.
---

# Documentación

## Regla principal

**La documentación de diseño, contexto e historia vive en `docs/`.** Cuánto se explica
*dentro* del código lo decide cada proyecto con su **modo de comentarios**.

## Modo de comentarios

| Modo | En el código | En `docs/` | Cuándo conviene |
|---|---|---|---|
| `sin-comentarios` | Nada. Nombres que se explican solos. | Todo: comportamiento, porqués, decisiones | Proyectos donde Claude escribe casi todo y el contexto se lee desde `docs/` |
| `minimos` | Solo el **porqué** que el código no puede decir (workaround, invariante, límite externo, enlace a ADR/issue) y docstrings de la API pública | Lo demás | Equipo mixto; punto medio recomendado si no hay preferencia |
| `completos` | Docstrings en toda función/clase/módulo público con el estándar del lenguaje (JSDoc/TSDoc, PEP 257, rustdoc, KDoc, XML doc) y comentarios en lógica no trivial | Arquitectura, contratos, decisiones; enlaza al código en vez de repetirlo | Librerías y SDK, equipos que lo exigen, código que se entrega a un cliente que mantendrá sin `docs/`, proyectos de aprendizaje |

Reglas en **todos** los modos:
- Primero se mejora el nombre; el comentario nunca sustituye un mal nombre.
- Un comentario explica el **porqué** o el **contrato**, nunca repite el **qué** (`i++ // suma 1`).
- Un comentario desactualizado es un bug: se corrige en el mismo commit que el código.
- Directivas de herramientas (`// eslint-disable-next-line`, `# type: ignore`, `# nosec`) y
  cabeceras de licencia siempre están permitidas.
- `TODO`, `FIXME`, `HACK` no se quedan en código: van a `docs/BITACORA.md` → Pendientes.
  En `completos` se permite `TODO(<enlace a issue>)` si el proyecto usa issues.
- Las decisiones con alternativas descartadas van a `docs/adr/`, no a un comentario.

### Cómo se elige y dónde se guarda

1. **Leer** `AGENTS.md` del proyecto (o `CLAUDE.md` en proyectos anteriores): línea
   `- **Comentarios en código:** <modo>`.
2. Si no está, **preguntar una sola vez** antes de escribir el primer código del proyecto (con
   AskUserQuestion si está disponible). Recomendar según lo que ya hay: si el código existente
   tiene docstrings, `completos`; si no hay comentarios, `sin-comentarios`; si no hay código,
   `minimos`.
3. **Guardar** la respuesta en `AGENTS.md` (sección "Método de trabajo"), que es la memoria
   versionada del proyecto y la leen todas las herramientas (Claude Code, Codex, Gemini CLI,
   Antigravity) y todo el equipo. Si el proyecto aún no tiene `AGENTS.md`, va en `CLAUDE.md`.
   Si el usuario no quiere tocar esos archivos, guardarla en la memoria de la herramienta para
   ese proyecto y decírselo.
4. Anotar la decisión en `docs/BITACORA.md` con `[quién]`.
5. Cambiar de modo después es una decisión nueva: se actualiza `AGENTS.md` y se anota en la
   bitácora. No se reescriben comentarios de código existente salvo que el usuario lo pida.

## Estructura de `docs/`

```
docs/
  README.md              # índice: qué hay, enlaces, estado de cada módulo
  arquitectura.md        # visión general: módulos, kernel, diagrama C4 L1/L2 (Mermaid)
  BITACORA.md            # bitácora de trabajo, cronológica, append-only
  seguridad.md           # datos, amenazas, controles, riesgos aceptados (metodo:seguridad)
  adr/
    0000-plantilla.md
    0001-<titulo>.md
  modulos/
    _plantilla.md
    <modulo>.md          # uno por módulo o feature importante
  planes/
    <fecha>-<tema>.md    # planes de superpowers:writing-plans
  guias/                 # opcional: setup local, despliegue, cómo probar
```

Un `.md` por módulo evita el documento único gigante. El índice (`README.md`) es la única
vista global y debe caber en una pantalla.

## `docs/modulos/<modulo>.md`

Secciones fijas (ver `_plantilla.md`):

1. **Propósito** — 2 líneas. Qué problema resuelve, para quién.
2. **Contrato** — qué expone (servicios, tipos, eventos) y versión. Enlace al archivo.
3. **Dependencias** — qué necesita del kernel y de qué contratos ajenos consume.
4. **Cómo apagarlo** — flag y comportamiento cuando está apagado.
5. **Flujo principal** — pasos del caso de uso central, en prosa o lista. Opcional: Mermaid.
6. **Decisiones de diseño** — patrones aplicados y por qué, con fecha y quién decidió.
7. **Cómo probarlo** — comando, fixtures, qué cubre.
8. **Pendientes y riesgos** — enlazan a la bitácora.

Se actualiza **en el mismo commit** que cambia el comportamiento. Un commit que cambia el
contrato sin tocar este archivo está incompleto.

## `docs/BITACORA.md`

Bitácora cronológica. **Append-only**: no se editan entradas pasadas; si algo cambió, se
agrega una entrada nueva que lo diga.

### Nivel de detalle

Una persona usa su bitácora para relatar lo que hizo, a veces en una línea y a veces con todo
el proceso. No es lo mismo "hoy hice un pastel" que "hoy aprendí esta receta" con
ingredientes, pasos, tiempos y lo que salió mal. El proyecto fija el **mínimo** en
`AGENTS.md` (`- **Detalle de bitácora:** breve | normal | detallado`; si falta, `normal`) y cada
entrada sube cuando hace falta:

| Nivel | Para qué | Qué lleva |
|---|---|---|
| `breve` | Rutina: cambios pequeños, sin decisiones nuevas | Hecho, decisiones con `[quién]`, pendientes |
| `normal` | Una sesión de trabajo típica | Contexto, hecho, decisiones, descartado, imprevistos, pendientes, siguiente paso |
| `detallado` | Aprendizaje, procesos repetibles, incidentes, decisiones difíciles | Lo de `normal` más punto de partida, **proceso paso a paso** con comandos y resultados, por qué así, verificación y cómo repetirlo |

Sube a `detallado` aunque el proyecto diga `breve` cuando se **aprendió** algo nuevo, es un
**proceso que alguien va a repetir** (setup, despliegue, migración, release), hubo un
**incidente** o un bug que costó más de ~30 minutos, o se tomó una decisión con alternativas
no obvias. La prueba: si en seis meses alguien tendría que volver a descubrirlo, va en
detallado. En ningún nivel se omiten las decisiones con `[quién]` ni los pendientes.

Plantillas: [references/plantillas-bitacora.md](references/plantillas-bitacora.md). Para
añadir el esqueleto al final de la bitácora con la fecha de hoy:
`python3 "${CLAUDE_SKILL_DIR}/scripts/entrada.py" --tema "<tema>" [--nivel detallado]`.

**Imprevistos y lecciones.** Toda entrada `normal` o `detallada` lleva **Imprevistos** (o
"—"). Si un imprevisto o un error se pudo prever y deja una regla, se registra en
`docs/LECCIONES.md` con `metodo:lecciones` y la entrada enlaza `L-000N`.

**Consumo** (opcional): la línea de `metodo:balanceador` §7 (`uso.py linea`) con tokens,
caché y % del plan de la sesión. Sirve para comparar repartos con el tiempo.

Reglas:
- Toda decisión lleva quién la tomó entre corchetes: el nombre de la persona o `[Claude]`.
  Si Claude propuso y la persona aprobó: `[Claude→nombre]`. El nombre sale de
  `git config user.name`; si está vacío, se pregunta una vez y se usa el mismo siempre.
- Las decisiones estructurales enlazan a su ADR. Las locales, al doc del módulo.
- Una entrada por sesión de trabajo como mínimo. Si la sesión es larga y cambia de tema, una
  entrada por tema.
- Se escribe al **cerrar** (Fase 6 de `metodo`), pero las decisiones se van anotando en
  cuanto ocurren, aunque la entrada se complete al final.
- Al inicio de sesión se leen las últimas 3 entradas. Si la bitácora supera ~2000 líneas,
  `python3 "${CLAUDE_SKILL_DIR}/scripts/archivar_bitacora.py"` muestra qué movería a
  `docs/bitacora/<año>-Q<n>.md` (por trimestre, sin editar ninguna entrada) y con `--aplicar`
  lo hace; `BITACORA.md` queda con su cabecera, las últimas entradas y el índice.

## ADRs (`docs/adr/`)

Formato MADR corto (compatible con `c4-skills:adr-scribe` si está instalada):

```markdown
# 0003 — Título en forma de decisión

- Estado: propuesto | aceptado | reemplazado por 0007
- Fecha: 2026-11-09
- Decisores: <nombre> (Claude propuso)

## Contexto y problema
## Opciones consideradas
## Decisión
## Consecuencias
- Positivas
- Negativas (obligatorio; un ADR sin negativas está incompleto)
```

Cuándo hay ADR: nueva dependencia, cambio de contrato, elección de framework/BD/proveedor,
patrón que cruza módulos, cualquier cosa que cueste más de un día deshacer.

## Qué documenta Claude sin que se lo pidan

- Al crear un módulo: su `.md`, línea en `README.md`, entrada en bitácora.
- Al cambiar un contrato: `.md` del módulo, ADR, bitácora.
- Al tomar cualquier decisión en Fase 4 que no estaba en el plan: bitácora inmediatamente.
- Al cerrar sesión: entrada de bitácora completa, en el nivel que pida lo que pasó.
- Al descartar una opción que el usuario propuso: bitácora, sección Descartado, con el motivo.
- Tras un error que se pudo prever o un imprevisto que obligó a replanear: lección en
  `docs/LECCIONES.md` (`metodo:lecciones`), enlazada desde Imprevistos.

## Qué NO se documenta

- Lo obvio desde el código bien nombrado (en ningún modo).
- En `docs/`, lo que ya dice un docstring (modo `completos`): se enlaza, no se copia.
- Cómo funciona una librería externa (se enlaza a su doc).
- Historias de "intenté X y falló" en una entrada `breve`. En `detallado` sí van, porque son
  parte de la receta; y si dejan regla, van además a `docs/LECCIONES.md`.
