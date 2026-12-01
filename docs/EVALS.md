# Validar el stack

Que el CI pase dice que los archivos están bien formados y que los scripts hacen lo que
dicen. No dice si Claude **usa** las skills cuando debe, ni si el stack le sirve más que las
skills sueltas. Para eso hay cuatro niveles; los dos primeros corren en cada push, los otros
cuestan uso del plan y se corren a mano.

| Nivel | Qué responde | Cómo | Costo |
|---|---|---|---|
| 1. Estructura | ¿Carga? ¿Faltan archivos, campos o versiones? | `bash scripts/ci.sh` (`validate.py`, `claude plugin validate --strict`) | nada |
| 2. Determinista | ¿Los scripts y hooks hacen lo que dicen? | `scripts/tests/{hooks.sh,scripts.py,seguridad.py,harness.py}` | nada |
| 3. Comportamiento | ¿Claude elige la skill correcta y produce lo esperado, y cuánto mejora frente a no tener el plugin? | `claude plugin eval plugins/metodo` | uso del plan |
| 4. Comparativa | ¿Qué añade `metodo` sobre superpowers y ponytail solos? | `python scripts/evals/comparar.py` | uso del plan ×2 |

Y en el trabajo real, la línea **Consumo** de la bitácora (`uso.py linea`) junto con `/usage`
(qué skills, subagentes y plugins se llevan el uso) e `/insights` muestran si un reparto o
una skill gasta de más con el tiempo.

## 3. Comportamiento: `claude plugin eval`

La suite vive en `plugins/metodo/evals/`, un caso por carpeta (`prompt.md` con la petición
como la escribiría una persona, `graders/` con los chequeos y, si hace falta, `case.yaml` con
un `fixture.sh` que prepara el repo). Cada caso corre 3 veces con el plugin y 3 sin él; la
diferencia `Δ` es lo que aporta.

| Caso | Mide |
|---|---|
| `balanceador-reparte-plan` | El reparto respeta el puntaje: auth en tier alto, la errata no se delega |
| `no-dispara-en-pregunta-general` | Una pregunta de conocimiento no carga el método (precisión del disparo) |
| `bitacora-aprendizaje-como-receta` | Un aprendizaje va en `detallado` aunque el proyecto diga `breve`, sin tocar entradas viejas |
| `leccion-tras-un-error` | Un error previsible deja lección con regla y detección automática |
| `seguridad-login-sin-referencias` | Revisa el login con la skill y **no** carga ISO 27001 (carga progresiva) |
| `seguridad-iso-cuando-se-pide` | Si piden ISO 27001, sí lee la referencia y cita 8.28 y 8.32 |
| `uso-no-empieza-lo-que-no-cabe` | Con la ventana de 5 h al 88 % no lanza subagentes y deja "Estado para retomar" |
| `init-con-el-script` | `/metodo:init` usa `scaffold.py` y crea lecciones y `.metodo/uso.json` |

```bash
cd plugins/metodo
# Los básicos: sin shell
claude plugin eval . --tag basico --scaffold --allow-tools Write Edit --no-publish
# Los que corren scripts de las skills (necesitan el sandbox de Claude Code: bubblewrap en Linux, WSL2 en Windows)
claude plugin eval . --tag bash --scaffold --allow-tools Write Edit "Bash(python3 *)" "Bash(git *)" --no-publish
# Iterar un caso, un brazo, una corrida
claude plugin eval . --case leccion-tras-un-error --runs 1 --ablation none --scaffold --allow-tools Write Edit
```

Cómo leerlo: `Δ` cerca de 0 con el grader `tool_used: Skill` fallando significa que la
`description` de la skill no dispara con esa forma de pedirlo; ajusta la descripción, no el
caso. `Δ` negativo en un caso de "no dispara" significa que la skill se activa de más. Fija
`--model` y `--judge-model` para que los resultados se puedan comparar entre meses.

## 4. Comparativa: stack contra skills sueltas

```bash
python scripts/evals/comparar.py --dry-run --tag basico        # prepara y muestra los comandos
python scripts/evals/comparar.py --tag basico --runs 3 --max-cost-usd 15 \
  --scaffold --allow-tools Write Edit --modelo claude-sonnet-5-5 --juez claude-haiku-5-5
```

Baja superpowers y ponytail en el sha fijado, prepara la suite dos veces en `.cache/evals/`
(una con esos dos plugins, otra con `metodo` además) y corre `claude plugin eval` sobre cada
caso. La tabla final:

| Columna | Significa |
|---|---|
| `nada` | Sin plugins: lo que Claude hace solo |
| `terceros` | Con las skills sueltas del núcleo |
| `stack` | Con `metodo` arbitrando |
| `Δ metodo` | `stack − terceros`: lo que añade el método sobre las skills solas |
| `Δ total` | `stack − nada` |

Qué buscar: los casos de bitácora, lecciones, uso y carga progresiva solo existen con
`metodo`, así que ahí `Δ metodo` debe ser claro. En `balanceador-reparte-plan`, superpowers
también reparte trabajo: si `Δ metodo` sale cerca de 0, el puntaje no está aportando sobre su
`subagent-driven-development` y vale la pena revisar el balanceador. Un `Δ metodo` negativo
en cualquier caso es una regresión: el árbitro está estorbando a una skill de terceros.

Es experimental: depende de que `claude plugin eval` acepte varios plugins por caso con el
campo `plugins` (lo documenta así) y de tu plan. Empieza con `--runs 1` y `--max-cost-usd`.
