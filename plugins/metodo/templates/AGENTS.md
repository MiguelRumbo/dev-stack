# {{PROYECTO}}

{{PROPOSITO}}

<!-- Archivo de instrucciones común a Claude Code, Codex, Gemini CLI y Antigravity.
     CLAUDE.md y GEMINI.md lo importan; lo propio de cada herramienta va en ellos. -->

## Lee esto primero

1. `docs/README.md` — índice y estado de los módulos.
2. Últimas 3 entradas de `docs/BITACORA.md` — qué se hizo y qué quedó pendiente.
3. Lecciones activas de `docs/LECCIONES.md` — errores que no se deben repetir.
4. `docs/modulos/<modulo>.md` de cada módulo que vayas a tocar.

## Método de trabajo

Este proyecto usa el stack `dev-stack`. La skill `metodo:metodo` manda sobre el proceso
(en Gemini CLI y Antigravity las skills del stack se llaman `metodo-<skill>`: `metodo-metodo`).
Resumen:

- **Fases:** entender → diseñar → planear → ejecutar → verificar → cerrar. No se codea sin
  plan aprobado si la tarea toca más de un archivo o algún contrato.
- **Código:** ponytail. La solución más corta que funciona. Sin abstracciones no pedidas.
- **Delegación:** con dos o más tareas en el plan, `metodo:balanceador` puntúa cada una y
  elige agente, modelo y esfuerzo. Los subagentes no commitean.
- **Uso del plan:** antes de cada ronda de subagentes, el balanceador mira el % usado y no
  empieza lo que no alcanza a terminar; umbrales en `.metodo/uso.json`.
- **Arquitectura:** {{ARQUITECTURA}}  <!-- "modular por contratos (ver docs/arquitectura.md)" o "carpeta plana; proyecto pequeño" -->
- **Comentarios en código:** {{COMENTARIOS}}  <!-- sin-comentarios | minimos | completos. Ver metodo:documentacion -->
- **Docs:** diseño, porqués e historia en `docs/`. Ver `metodo:documentacion`.
- **Un .md por módulo** en `docs/modulos/`. Se actualiza en el mismo commit que el cambio.
- **Bitácora:** `docs/BITACORA.md`, append-only, toda decisión con `[quién]`.
- **Detalle de bitácora:** {{DETALLE_BITACORA}}  <!-- breve | normal | detallado: es el mínimo; aprendizaje, procesos repetibles e incidentes van siempre en detallado -->
- **Lecciones:** `docs/LECCIONES.md`; un imprevisto o error que se pudo prever deja regla. Ver `metodo:lecciones`.
- **ADR** para: dependencias nuevas, cambios de contrato, elección de framework/BD/proveedor.
- **Commits:** Conventional Commits con scope de módulo, uno por tarea del plan, tests verdes
  ejecutados. Ver `metodo:git-flujo`.
- **Seguridad:** sin secretos en código ni en el chat; amenazas y controles en
  `docs/seguridad.md`. Ver `metodo:seguridad`.
- **Commit directo en main:** {{MAIN_DIRECTO}}  <!-- "solo docs(bitacora) y chore" o "nunca" -->

## Stack técnico

<!-- lenguaje, framework, gestor de paquetes, comandos: instalar, test, lint, dev, build -->

## UI

<!-- "no aplica" | "marketing → frontend-design" | "producto → interface-design" | "ambas" -->
<!-- Tokens compartidos en .interface-design/system.md -->

## Reglas propias del proyecto

<!-- cosas que solo aplican aquí -->
