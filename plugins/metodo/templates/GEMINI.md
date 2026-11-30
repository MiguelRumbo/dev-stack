@./AGENTS.md

## Solo Gemini CLI y Antigravity

- Las skills de `metodo` se llaman `metodo-<skill>`: donde `AGENTS.md` dice `metodo:balanceador`,
  usa `metodo-balanceador`. Las de terceros van sin prefijo (`superpowers:writing-plans` →
  `writing-plans`).
- Subagentes: `metodo-explorador`, `metodo-planificador`, `metodo-implementador`,
  `metodo-revisor`, `metodo-auditor-seguridad`, `metodo-documentador`. Los reparte
  `metodo-balanceador`; cómo se lanzan en cada herramienta, en su `HERRAMIENTAS.md`.
- Aquí no corren los hooks de `metodo`: al terminar una tarea, revisa tú que
  `docs/BITACORA.md` y `docs/modulos/` estén al día.
