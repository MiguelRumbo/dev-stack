---
name: init
description: >
  Inicializa un proyecto con la estructura del stack: AGENTS.md (más CLAUDE.md y GEMINI.md
  que lo importan, para Claude Code, Codex, Gemini CLI y Antigravity), carpeta docs/ (índice,
  arquitectura, bitácora, ADRs, plantilla de módulo), .gitignore básico y, si el usuario
  quiere, regla de lint contra imports cruzados entre módulos. Usar en proyectos nuevos o
  al adoptar el stack en uno existente, cuando falte docs/ o AGENTS.md, al pasar un proyecto
  que solo tiene CLAUDE.md a AGENTS.md, o cuando el usuario
  diga "/metodo:init", "inicializa el proyecto", "prepara el repo", "adopta el stack".
---

# /metodo:init — preparar un proyecto

Las plantillas están en `templates/` del plugin: este archivo está en
`<plugin>/skills/init/SKILL.md`, así que `templates/` está dos niveles arriba. En Claude Code
también es `${CLAUDE_PLUGIN_ROOT}/templates/`.

## Pasos

1. **Detectar estado.** ¿Hay `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`? ¿Hay `docs/`? ¿Hay git?
   ¿Qué lenguaje/stack?
   (buscar `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `app.json` de Expo,
   `*.csproj`…). No sobrescribir nada existente sin preguntar.

2. **Preguntar lo mínimo** (una sola ronda, con AskUserQuestion si está disponible):
   - Nombre del proyecto y una línea de propósito.
   - ¿Arquitectura modular por contratos? (ver `arquitectura-modular` → regla de decisión;
     proponer la respuesta según el tamaño detectado).
   - ¿Tipo de UI? (ninguna / web marketing / app de producto / ambas / móvil).
   - ¿Puede Claude commitear directo en `main` para `docs(bitacora)` y `chore`? Sí/No.
   - ¿Modo de comentarios en código? `sin-comentarios` / `minimos` / `completos` (ver
     `documentacion`; recomendar según el código existente, o `minimos` si no hay).
   - ¿Detalle mínimo de la bitácora? `breve` / `normal` / `detallado` (recomendar `normal`;
     `detallado` si es un proyecto de aprendizaje o se entrega a otra persona).
   - ¿Instalar c4-skills para este proyecto? (recomendar sí si es para cliente/entregable).
   - ¿Maneja datos personales o exige algún marco (ISO 27001, RGPD, LFPDPPP)? Va a
     `docs/seguridad.md` → Cumplimiento.
   - ¿Con qué herramientas se va a trabajar? Claude Code / Codex / Gemini CLI / Antigravity
     (varias). Decide si se crea `GEMINI.md`; `AGENTS.md` y `CLAUDE.md` se crean siempre.

3. **Copiar y rellenar plantillas** con el script, que nunca sobrescribe lo que ya existe y
   avisa de los marcadores que queden sin rellenar:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/scaffold.py" --proyecto "<nombre>" --proposito "<una línea>" \
     --arquitectura "<modular por contratos (ver docs/arquitectura.md) | carpeta plana; proyecto pequeño>" \
     --comentarios <modo> --detalle-bitacora <nivel> --main-directo "<solo docs(bitacora) y chore | nunca>" \
     [--gemini] [--usuario "<nombre>"] [--dry-run]
   ```

   Fuera de Claude Code, `${CLAUDE_SKILL_DIR}` es la carpeta de este `SKILL.md`. Después,
   completa a mano lo que el script no sabe (decisiones de la primera entrada de bitácora,
   ADR 0001 con el porqué). Lo que copia:
   - `templates/AGENTS.md` → `./AGENTS.md`: las instrucciones del proyecto, comunes a todas
     las herramientas. Si ya existe, proponer **añadir** la sección "Método de trabajo".
   - `templates/CLAUDE.md` → `./CLAUDE.md`: importa `AGENTS.md` y añade lo propio de Claude
     Code. Si ya existe un `CLAUDE.md` con instrucciones, ver "Migrar CLAUDE.md" abajo.
   - `templates/GEMINI.md` → `./GEMINI.md`, solo si se usa Gemini CLI o Antigravity.
   - `templates/docs/README.md` → `docs/README.md`
   - `templates/docs/arquitectura.md` → `docs/arquitectura.md`
   - `templates/docs/BITACORA.md` → `docs/BITACORA.md` con la primera entrada: la
     inicialización, fecha de hoy, decisiones de este paso con `[{{USUARIO}}]`.
   - `templates/docs/adr/0000-plantilla.md` → `docs/adr/0000-plantilla.md`
   - `templates/docs/adr/0001-adoptar-stack.md` → `docs/adr/0001-adoptar-stack.md` rellenado
     con las respuestas (arquitectura modular sí/no y por qué).
   - `templates/docs/modulos/_plantilla.md` → `docs/modulos/_plantilla.md`
   - `templates/docs/seguridad.md` → `docs/seguridad.md`
   - `templates/docs/LECCIONES.md` → `docs/LECCIONES.md` (ver `metodo:lecciones`)
   - `templates/metodo/uso.json` → `.metodo/uso.json`: umbrales de uso del plan para
     `metodo:balanceador` §7.
   - Crea `docs/planes/.gitkeep`.
   Marcadores: `{{PROYECTO}}`, `{{PROPOSITO}}`, `{{FECHA}}`, `{{USUARIO}}`, `{{ARQUITECTURA}}`,
   `{{COMENTARIOS}}`, `{{DETALLE_BITACORA}}`, `{{MAIN_DIRECTO}}`. `{{USUARIO}}` =
   `git config user.name`; si está vacío, preguntarlo en la ronda del paso 2.

4. **`.gitignore`**: si no existe, el script crea uno mínimo (`.env*` con excepción
   `!.env.example`, `*.local`, `*.pem`, `*.key`); añade lo del stack detectado y
   `.interface-design/cache/` si aplica. Si ya existe, el script dice qué entradas le faltan:
   proponlas. Proponer (sin instalar) un pre-commit con `gitleaks`.

5. **Regla de lint de imports cruzados** (solo si eligió arquitectura modular):
   - JS/TS: proponer `eslint-plugin-import` con `import/no-restricted-paths` o
     `dependency-cruiser`. Escribir la config, no instalar sin aprobación (requiere ADR corto
     de dependencia según `metodo`).
   - Python: `import-linter` con contratos `independence` entre `src/modules/*`.
   - Otros: anotar en `docs/arquitectura.md` que la regla se vigila por revisión y con el
     script de `metodo:arquitectura-modular` (`check_imports.py`), que no instala nada.

6. **Esqueleto de código** (solo si eligió modular y el repo está vacío o casi): crear
   `src/kernel/` con registro mínimo, bus de eventos mínimo y config, en el lenguaje
   detectado, siguiendo ponytail: lo más corto que funcione. Nada de módulos de ejemplo
   salvo que el usuario lo pida.

7. **Cerrar**: mostrar árbol resultante, recordar los próximos pasos:
   - Si se usa Codex, Gemini CLI o Antigravity: `bash scripts/install-agents.sh <herramienta>`
     desde una copia de dev-stack (ver `docs/MULTI-AGENTE.md` de dev-stack).
   - `/plugin install c4-skills@dev-stack` si dijo que sí.
   - En Claude Code, si aún no está en esta máquina: proponer el status line de uso
     (`metodo:balanceador` §7). Edita `~/.claude/settings.json`, así que solo con un sí
     explícito del usuario.
   - Primera sesión de trabajo: `metodo` Fase 1.
   - Commit: `chore(docs): inicializar estructura del stack`.

## Migrar CLAUDE.md a AGENTS.md

Para proyectos que se iniciaron cuando todo vivía en `CLAUDE.md`:

1. Mostrar al usuario qué se va a mover y pedir confirmación.
2. Pasar a `AGENTS.md` todo lo que no es exclusivo de Claude Code (lee esto primero, método,
   stack técnico, UI, reglas del proyecto). Lo exclusivo (hooks, `/security-review`, permisos,
   nombres `metodo:<agente>`) se queda en `CLAUDE.md`.
3. Dejar `CLAUDE.md` con `@AGENTS.md` en la primera línea y lo exclusivo debajo.
4. Crear `GEMINI.md` desde la plantilla si se usa Gemini CLI o Antigravity.
5. Entrada en `docs/BITACORA.md`: "instrucciones movidas a AGENTS.md" con `[quién]`.

## Qué no hace

- No instala plugins (no tiene permiso); solo indica el comando.
- No borra ni mueve código existente.
- No crea módulos de negocio; eso es Fase 2 de `metodo`.
