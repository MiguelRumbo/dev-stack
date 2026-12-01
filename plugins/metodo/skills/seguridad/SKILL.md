---
name: seguridad
description: >
  Seguridad del código, de los datos y de la IA en el flujo del stack: amenazas (STRIDE),
  clasificación de datos, OWASP Top 10, secretos, dependencias y checklist de verificación;
  ISO 27001 y OWASP LLM en referencias. Usar cuando la tarea toque auth, permisos, datos
  personales, entrada externa, pagos, criptografía, dependencias nuevas, infraestructura o
  LLM, o cuando digan "seguridad", "vulnerabilidad", "OWASP", "ISO 27001", "secretos",
  "prompt injection". Security, threat modeling, secure coding, AI security.
---

# Seguridad

Tres frentes, en este orden de prioridad: **el código que escribimos**, **la información que
manejamos** y **la IA con la que trabajamos o que integramos**. La seguridad no es una fase
aparte: se mete en las fases de `metodo`.

| Fase de `metodo` | Qué hace esta skill |
|---|---|
| 2 — Diseñar | Clasificar datos y modelar amenazas (si la tarea entra en el disparador) |
| 3 — Planear | Cada control de seguridad es una tarea del plan con su test |
| 4 — Ejecutar | Reglas de código seguro y secretos, siempre |
| 5 — Verificar | Checklist + `/security-review` + escáneres |
| 6 — Cerrar | Riesgos aceptados a bitácora; `docs/seguridad.md` al día |

**Disparador** (cuándo se hace el análisis completo de Fase 2): auth/sesiones, permisos,
datos personales o sensibles, entrada de terceros, pagos, archivos subidos, criptografía,
dependencia nueva, cambios de infraestructura o red, cualquier llamada a un LLM. Si no hay
disparador, solo aplican las reglas de Fase 4.

## Referencias (cargar solo cuando apliquen)

- [references/iso27001.md](references/iso27001.md): mapa de controles del Anexo A a
  evidencias del repo. Solo si un cliente o proyecto exige ISO 27001 o preguntan por
  auditoría.
- [references/ia.md](references/ia.md): reglas al instalar plugins, skills o MCP, señales de
  prompt injection y OWASP Top 10 para LLM. Solo si la tarea toca agentes, plugins o una
  feature con LLM.

Las rutas son relativas a la carpeta de este `SKILL.md` (en Claude Code,
`${CLAUDE_SKILL_DIR}`).

## 1. Diseñar: datos y amenazas

### Clasificación de datos

| Nivel | Ejemplos | Exige |
|---|---|---|
| Público | contenido de marketing | nada |
| Interno | configuración, métricas | acceso autenticado |
| Confidencial | PII (nombre, email, teléfono), datos de clientes | cifrado en tránsito, control de acceso, minimizar, no en logs |
| Restringido | contraseñas, tokens, datos de pago, salud, documentos de identidad | además: cifrado en reposo, acceso mínimo auditado, retención definida; preferir no almacenarlos (delegar en el proveedor) |

### Modelado de amenazas (STRIDE en 10 minutos)

Para cada flujo nuevo, listar actores, datos y **fronteras de confianza** (dónde entra algo
que no controlamos) y recorrer STRIDE solo en esas fronteras: **S**uplantación (¿cómo se
autentica quien llama?), **T**ampering (¿se valida/firma lo que llega?), **R**epudio (¿queda
registro?), **I**nformación expuesta (errores, logs, IDs adivinables), **D**enegación de
servicio (límites de tamaño, tasa, tiempo), **E**levación de privilegios (¿permiso en el
servidor, en cada acción?).

Salida: tabla amenaza → control → test en `docs/seguridad.md`. Lo que no se mitiga se
registra como **riesgo aceptado** en la bitácora con `[quién]` lo aceptó. Claude nunca
acepta un riesgo por su cuenta.

## 2. Ejecutar: reglas de código seguro

Basadas en OWASP Top 10 (2025) y ASVS. Son reglas duras, no sugerencias:

- **Control de acceso en el servidor, por defecto denegado.** Cada endpoint/caso de uso
  comprueba autenticación y autorización sobre el recurso concreto (no solo el rol). IDs de
  otros usuarios en la URL son el bug más común (IDOR).
- **Validar toda entrada** en la frontera del módulo (adapters): tipo, tamaño, formato, lista
  blanca. Se valida con esquema (zod, pydantic, etc.), no a mano.
- **Inyección**: consultas parametrizadas siempre; nunca concatenar SQL, shell, rutas, HTML o
  LDAP con datos de usuario. Sin `eval`, sin deserializar formatos inseguros (pickle, YAML
  completo) de fuentes externas.
- **Salida**: escapar según contexto (HTML, atributo, URL, JS). Usar el escape del framework;
  `dangerouslySetInnerHTML`/`v-html`/`|safe` requieren sanitizado y una línea en el doc del
  módulo.
- **Autenticación**: no inventarla. Usar el proveedor o la librería estándar del framework.
  Contraseñas con argon2id/bcrypt/scrypt. Sesiones con cookies `HttpOnly`, `Secure`,
  `SameSite`; protección CSRF si hay cookies. MFA disponible si hay datos confidenciales.
- **Criptografía**: solo primitivas de librería estándar (nunca propias), TLS en todo
  tránsito, aleatoriedad criptográfica para tokens (`crypto.randomUUID`, `secrets`).
- **Errores**: fallar cerrado. Al usuario, mensaje genérico; el detalle va al log. Sin stack
  traces en producción. Manejar explícitamente timeouts y respuestas raras de terceros.
- **Logs**: registrar eventos de seguridad (login, fallo de login, cambio de permisos, acceso
  denegado) con quién y cuándo. **Nunca** registrar contraseñas, tokens, PII completa ni
  datos de pago.
- **Configuración segura**: cabeceras (CSP, HSTS, `X-Content-Type-Options`), CORS con orígenes
  explícitos, debug apagado en producción, permisos mínimos en cloud e IAM.
- **Límites**: tamaño de payload y de archivo, rate limiting en login y endpoints caros,
  timeouts en toda llamada saliente. SSRF: no hacer fetch a URLs que da el usuario sin lista
  blanca.

Ponytail no puede quitar nada de esta lista por "bloat" (ver tabla de arbitraje en `metodo`).

### Secretos

- Nunca en código, tests, docs, commits, logs ni en el chat con Claude. Van en variables de
  entorno o gestor de secretos; `.env*` en `.gitignore` y un `.env.example` sin valores.
- Si un secreto se filtró (commit, captura, chat): **rotarlo primero**, después limpiar.
  Reescribir historia no lo des-filtra.
- Escaneo antes de subir: `gitleaks` o `trufflehog` (idealmente en pre-commit y CI).

### Cadena de suministro

- Dependencia nueva = ADR corto (regla de `metodo`) que diga además: mantenimiento, licencia,
  descargas, y si el nombre es exactamente el correcto (typosquatting).
- **Comprobar que el paquete existe y es el que crees** antes de instalarlo. Las IAs
  inventan nombres de paquetes; un atacante puede registrarlos (*slopsquatting*).
- Lockfile siempre commiteado; instalar con `npm ci` / `pip install --require-hashes` / equivalente.
- Auditar: `npm audit`, `pip-audit`, `osv-scanner`, `cargo audit`. Dependabot/Renovate si el
  repo está en GitHub.
- Fijar versiones (`ref`/`sha`) de plugins y acciones de CI de terceros, y comprobar que el
  `sha` está en la historia del repo original (un commit de un fork se puede pedir por la URL
  del original).

## 3. Verificar: checklist

- [ ] Sin secretos en el diff (`gitleaks detect` o revisión).
- [ ] Toda entrada nueva validada; toda consulta parametrizada.
- [ ] Autorización probada con un test negativo (usuario B no accede al recurso de A).
- [ ] Errores no filtran detalles; logs sin datos sensibles.
- [ ] Dependencias nuevas auditadas y con ADR.
- [ ] `/security-review` de Claude Code sobre la rama si hubo disparador.
- [ ] SAST si el proyecto lo tiene (`semgrep --config auto`, CodeQL).
- [ ] `docs/seguridad.md` actualizado; riesgos aceptados en bitácora.

Un hallazgo se trata como bug: test que lo reproduce, fix, entrada en bitácora. Severidad
alta o crítica bloquea el merge. Si el hallazgo vino de un error que se pudo prever, además
va a `docs/LECCIONES.md` (ver `metodo:lecciones`).

## Relación con otras skills

- **ponytail**: los controles de esta skill no son bloat. Sí aplica ponytail a *cómo* se
  implementan: librería estándar antes que framework de seguridad nuevo.
- **documentacion**: en cualquier modo de comentarios se permiten directivas de herramientas
  de seguridad (`# nosec`, `// nosemgrep`), con el motivo en el doc del módulo.
- **arquitectura-modular**: las fronteras de confianza coinciden con los `adapters/`; ahí va
  la validación.
- **git-flujo**: escaneo de secretos antes de commit; nunca `--no-verify`.
- **superpowers**: `systematic-debugging` sirve para reproducir hallazgos; esta skill decide
  qué se revisa.
