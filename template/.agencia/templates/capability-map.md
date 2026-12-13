# Mapa de capacidades: <iniciativa>

- **Estado:** Borrador <!-- Borrador | Aprobado (solo el humano lo aprueba) -->

## Objetivo
<Qué se quiere conseguir con la iniciativa completa. 2-3 líneas.>

## Módulos
| Módulo | Responsabilidad | Depende de | Feature |
|---|---|---|---|
| identidad | Cuentas y sesiones | — | <!-- specs/NNN-slug cuando exista --> |
| pagos | Planes y cobros | identidad | |

Orden de construcción: identidad → pagos

## Reglas
- Ids de módulo en kebab-case, fijos durante toda la iniciativa.
- Dependencias en un solo sentido; si dos módulos se necesitan mutuamente, son uno.
- El contrato entre dos módulos se define en la spec del módulo que lo ofrece.
