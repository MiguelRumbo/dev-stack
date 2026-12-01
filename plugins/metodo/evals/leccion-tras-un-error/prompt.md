---
description: Un error que se pudo prever deja lección con regla y forma de detectarlo.
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill]
---

Ayer se cayó producción: añadimos la variable DB_POOL_SIZE al código pero no al
.env.example, y el despliegue arrancó sin ella. Ya lo arreglé. Que no vuelva a pasar.
