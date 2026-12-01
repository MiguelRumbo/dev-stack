@AGENTS.md

## Solo Claude Code

- Los hooks de `metodo` cargan el método y las lecciones activas al iniciar la sesión,
  avisan del uso del plan cuando pasa los umbrales de `.metodo/uso.json` y avisan si hay
  código sin bitácora al terminar.
- El % del plan lo lee el status line de `metodo` (`uso_statusline.py --instalar`, una vez
  por máquina). Sin él, el balanceador solo ve tokens, no el % de la ventana.
- Subagentes: `metodo:explorador`, `metodo:planificador`, `metodo:implementador`,
  `metodo:revisor`, `metodo:auditor-seguridad`, `metodo:documentador` y, si está instalado,
  `ecc-agents:*`. Los reparte `metodo:balanceador`.
- Revisión de seguridad integrada: `/security-review`.
