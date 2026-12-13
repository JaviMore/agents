# test-report T14
Fichero: monitor/tests/test_readme.py (ejecutar: `.agencia/bin/test monitor.tests.test_readme`)
- test_s7_readme_existe: monitor/README.md existe.
- test_s7_bloque_json_valido_con_todos_los_eventos: bloque json con `hooks`, 8 eventos apuntando a monitor/hook.py.
- test_s7_convive_con_guard: PreToolUse conserva guard.py con matcher Write|Edit|MultiEdit|NotebookEdit|Bash.
- test_s7_orden_de_arranque: contiene `python3 monitor/server.py`.
Rojo: 4 tests (1 failure + 3 errors) por falta de monitor/README.md. Resto de la suite sin cambios.
