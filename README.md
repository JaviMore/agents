# AgencIA

Equipo de agentes de Claude Code para crear software con **desarrollo guiado por specs** y TDD. Cada agente usa el modelo justo para su trabajo, tiene herramientas y carpetas limitadas, y su propia memoria.

## Instalación

```bash
./install.sh /ruta/a/tu/proyecto
```

Copia `template/` al proyecto sin sobrescribir lo que ya exista y añade el bloque de AgencIA a `CLAUDE.md`. Luego, en Claude Code: acepta la confianza del workspace, instala ponytail si no se instala solo, y lanza `/feature <idea>`.

Funciona con Python, Node, Rust y Go: `.agencia/bin/test` y `.agencia/bin/lint` detectan el stack, o usan los comandos que pongas en `.agencia/config.json`.

## El flujo

```
/feature <idea>
  specker ──► (si son varios módulos: 🚪 apruebas el mapa) ──► 🚪 apruebas la spec y sus supuestos
  analister ──► 🚪 apruebas las tareas (si son más de 3)
  por tarea: tester (rojo) ─► congelar tests ─► implementer (verde) ─► verify
  reviewer ──► vuelve a tester/implementer si hay "Debe arreglarse"
  giter ──► PR ──► 🚪 haces el merge
```

El orquestador es tu sesión principal con la skill `/feature`. Los agentes se pasan el trabajo por ficheros en `specs/NNN-slug/` y responden con un bloque `ESTADO:` corto, así cada uno arranca con poco contexto.

## Agentes

| Agente | Modelo | Herramientas | Puede escribir | Bash |
|---|---|---|---|---|
| specker | Opus | Read, Grep, Glob, WebSearch, WebFetch, Write, Edit | `spec.md`, mapas de capacidades, ADRs, memoria compartida | no |
| analister | Sonnet | Read, Grep, Glob, Write, Edit | `tasks.md` | no |
| tester | Sonnet | + Bash | tests, `test-report.md` | test, lint, lectura |
| implementer | Sonnet (Opus en el 3er intento) | + Bash, skill ponytail | todo menos tests, specs, manifiestos de dependencias y config | test, lint, lectura |
| reviewer | Opus | Read, Grep, Glob, Bash, skill ponytail-review | `review.md` | test, lint, verify, lectura |
| giter | Haiku | Read, Grep, Glob, Bash | `pr.md`, mensaje de commit | git y `gh pr` sin force push, sin merge, nunca a main |

Todos pueden escribir en su propia memoria (`.claude/agent-memory/<agente>/`). Ninguno puede tocar `.claude/`, `.agencia/` (salvo lo indicado), `CLAUDE.md` ni `.git/`.

## Cómo se hacen cumplir los límites

1. **`tools`** en cada agente: qué herramientas existen para él.
2. **`.claude/hooks/guard.py`** (hook PreToolUse): según `agent_type`, bloquea escrituras fuera de sus carpetas y cualquier comando Bash que no esté en sus grupos. No deja encadenar comandos, redirigir ni usar `$(...)`. La política está en `.claude/hooks/policy.json`.
3. **`.agencia/bin/snapshot-tests` y `verify`**: tras el tester se congelan los hashes de los tests; `verify` falla con `TESTS_MODIFICADOS` si alguien los tocó, y solo da OK si además pasan.
4. **`permissions.deny`** en `.claude/settings.json`: ni force push ni `gh pr merge`, tampoco en la sesión principal.

La sesión principal no tiene límites del guardia: eres tú (o el orquestador actuando tras tu aprobación, por ejemplo para añadir una dependencia).

## Memorias

- **Individual:** `memory: project` en cada agente → `.claude/agent-memory/<agente>/MEMORY.md`, versionada con el repo.
- **Compartida:** `CLAUDE.md` importa `.agencia/memory/shared.md` (stack, convenciones); la escriben specker y tú.
- **Por feature:** los ficheros de `specs/NNN-slug/`.
- **Decisiones:** ADRs en `docs/decisions/`.

## Tests del kit

```bash
python3 -m unittest discover tests
```
