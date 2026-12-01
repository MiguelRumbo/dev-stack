---
description: Un aprendizaje va en detallado aunque el proyecto diga breve.
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill]
---

Hoy aprendí a cachear las dependencias de npm en GitHub Actions. Primero probé actions/cache
con la clave del package-lock y no pegaba porque la ruta era la equivocada; al final usé
setup-node con `cache: npm` y el job bajó de 4 a 1 minuto. Anótalo en la bitácora del
proyecto.
