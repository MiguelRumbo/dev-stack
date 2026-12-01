# Bitácora de {{PROYECTO}}

Cronológica, append-only. Nuevas entradas al final. Toda decisión lleva `[quién]`.

Detalle mínimo del proyecto: **{{DETALLE_BITACORA}}** (`breve` · `normal` · `detallado`). Sube a
`detallado` cuando se aprendió algo, es un proceso que alguien va a repetir, hubo un incidente
o una decisión con alternativas: no es lo mismo "hoy hice un pastel" que "hoy aprendí esta
receta" con sus pasos. Plantillas en `metodo:documentacion`.

Los imprevistos que dejan regla van a `docs/LECCIONES.md` y se enlazan aquí (`L-000N`).
Cuando supere ~2000 líneas, archivar en `bitacora/<año>-Q<n>.md` y dejar aquí índice + últimas.

---

## {{FECHA}} — Inicialización del proyecto

**Contexto:** adoptar el stack `dev-stack` y preparar la estructura de documentación.

**Hecho:**
- docs: creados índice, arquitectura, bitácora, lecciones, plantilla de módulo y ADR 0001.
- AGENTS.md: creado con el método de trabajo (CLAUDE.md y GEMINI.md lo importan).
- .metodo/uso.json: umbrales de uso del plan para el balanceador.

**Decisiones:**
- [{{USUARIO}}] Arquitectura: <!-- modular por contratos | carpeta plana --> → ADR 0001
- [{{USUARIO}}] UI: <!-- ... -->
- [{{USUARIO}}] Comentarios en código: {{COMENTARIOS}}
- [{{USUARIO}}] Detalle de bitácora: {{DETALLE_BITACORA}}
- [{{USUARIO}}] Commits directos en main: <!-- ... -->

**Descartado:**
- —

**Imprevistos:** —

**Pendientes:**
- [ ] Rellenar sección "Stack técnico" de AGENTS.md
- [ ] Primer módulo

**Siguiente paso sugerido:** sesión de `metodo` Fase 1 para el primer módulo.
