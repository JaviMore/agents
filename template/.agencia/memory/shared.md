# Memoria compartida de los agentes

La leen todos los agentes. La escriben Specker y el humano. Si otro agente aprende algo que todos deberían saber, lo dice en su resumen y el orquestador lo propone al humano.

## Stack y comandos
- <lenguaje, framework, versión>
- Tests: `.agencia/bin/test` · Lint: `.agencia/bin/lint`

## Convenciones
- <nombres, estructura de carpetas, estilo de errores...>

## Límites
- **Siempre:** pasar `.agencia/bin/test` y `.agencia/bin/lint` antes de dar algo por terminado; validar entradas.
- **Preguntar antes:** dependencias nuevas, cambios de esquema de base de datos, cambios de CI o de configuración de despliegue.
- **Nunca:** commitear secretos, editar código de terceros (vendor, node_modules), borrar o saltar tests que fallan.

## Decisiones vigentes
- Ver `docs/decisions/`.
