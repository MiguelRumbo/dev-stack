# Plantillas de entrada de bitácora

`scripts/entrada.py` copia estas plantillas al final de `docs/BITACORA.md`. Los marcadores
`<!-- plantilla:… -->` delimitan cada una; no los borres.

## Cómo elegir el nivel

El nivel del proyecto (`Detalle de bitácora` en `AGENTS.md`) es el **mínimo**. Una entrada
sube a `detallado` aunque el proyecto diga `breve` cuando:

- se **aprendió** algo nuevo (técnica, herramienta, receta, comportamiento de una librería);
- es un **proceso que alguien va a repetir** (setup, despliegue, migración, release);
- hubo un **incidente** o un bug que costó más de ~30 minutos;
- se tomó una **decisión con alternativas** que no son obvias.

La diferencia es la de "hoy hice un pastel" contra "hoy aprendí esta receta": la primera dice
que pasó algo; la segunda deja escrito cómo repetirlo, con ingredientes, pasos, tiempos y lo
que salió mal. Si en seis meses tú u otra persona tendría que volver a descubrirlo, va en
detallado.

En ningún nivel se omiten las decisiones con `[quién]` ni los pendientes.

## Breve

Para rutina: cambios pequeños, sin decisiones nuevas ni aprendizaje.

<!-- plantilla:breve -->
```markdown
## {{FECHA}} — {{TEMA}}

**Hecho:** <módulo>: <qué cambió> (<commit>).
**Decisiones:** [<quién>] <decisión> · o "—"
**Pendientes:** - [ ] <pendiente> · o "—"
```
<!-- /plantilla:breve -->

## Normal

El formato por defecto de una sesión de trabajo.

<!-- plantilla:normal -->
```markdown
## {{FECHA}} — {{TEMA}}

**Contexto:** <una línea sobre qué se quería lograr>.

**Hecho:**
- <módulo>: <qué cambió> (<commit o rango>)

**Decisiones:**
- [<quién>] <decisión>. → <ADR o doc de módulo>

**Descartado:**
- <opción>: <por qué no>

**Imprevistos:** <lo que no estaba previsto y cómo se resolvió> · o "—" (si deja lección → L-000N)

**Pendientes:**
- [ ] <pendiente>

**Consumo:** <línea de `uso.py linea`, opcional>

**Siguiente paso sugerido:** <…>
```
<!-- /plantilla:normal -->

## Detallado

Para aprendizaje, procesos repetibles, incidentes y decisiones difíciles. Es la receta.

<!-- plantilla:detallado -->
```markdown
## {{FECHA}} — {{TEMA}}

**Contexto:** <qué se quería lograr y por qué ahora>.

**Punto de partida:** <cómo estaba antes: versiones, estado, síntoma o error exacto>.

**Proceso:** (lo bastante preciso para repetirlo sin ayuda)
1. <paso> — `<comando o acción exacta>` → <resultado observado>
2. <paso> — …

**Por qué así:** <razón de cada elección no obvia; qué se probó antes y no funcionó>.

**Verificación:** <cómo se comprobó: tests, comandos y su salida real>.

**Hecho:**
- <módulo>: <qué cambió> (<commits>)

**Decisiones:**
- [<quién>] <decisión>. → <ADR o doc de módulo>

**Descartado:**
- <opción>: <por qué no>

**Imprevistos:** <qué no estaba previsto, cómo se detectó y cómo se resolvió> → L-000N

**Cómo repetirlo:** <lista corta para la próxima vez o para otra persona>.

**Pendientes:**
- [ ] <pendiente>

**Consumo:** <línea de `uso.py linea`, opcional>

**Siguiente paso sugerido:** <…>
```
<!-- /plantilla:detallado -->
