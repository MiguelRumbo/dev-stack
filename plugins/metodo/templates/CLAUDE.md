@AGENTS.md

## Solo Claude Code

- Los hooks de `metodo` cargan el método al iniciar la sesión y avisan si hay código sin
  bitácora al terminar.
- Subagentes: `metodo:explorador`, `metodo:planificador`, `metodo:implementador`,
  `metodo:revisor`, `metodo:auditor-seguridad`, `metodo:documentador` y, si está instalado,
  `ecc-agents:*`. Los reparte `metodo:balanceador`.
- Revisión de seguridad integrada: `/security-review`.
