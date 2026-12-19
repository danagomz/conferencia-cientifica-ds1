# SDGC-365 - Métricas de evaluaciones asignadas, pendientes y completadas por conferencia

## 1. Objetivo

Identificar las métricas del proceso de revisión que se mostrarán en el indicador de la HU-029 («Consultar indicadores del proceso de revisión»), con los datos que el sistema ya guarda al asignar evaluadores (HU-015) y registrar evaluaciones (HU-016). Esta actividad solo define las métricas: las consultas se diseñan en SDGC-367, los cálculos se implementan en SDGC-369 y el acceso se valida en SDGC-374.

Las definiciones de este documento son del equipo (no vienen de las diapositivas del curso); se tomaron del comportamiento actual del código.

## 2. Datos existentes

### 2.1. `AsignacionEvaluador` (`backend/articulos/models.py`)

| Campo | Uso en las métricas |
|---|---|
| `id_asignacion` | Contar asignaciones. |
| `id_articulo` | Llegar a la conferencia del artículo y a su campo `habilitado`. |
| `id_evaluador` | No se muestra: el indicador es agregado y no identifica a evaluadores. |
| `estado_asignacion` | `ASIGNADA` (el evaluador aún no acepta) o `ACEPTADA` (aceptó evaluar). |

Hay una sola asignación por pareja artículo-evaluador (restricción `uq_evaluador_por_articulo`).

### 2.2. `Evaluacion` (`backend/articulos/models.py`)

| Campo | Uso en las métricas |
|---|---|
| `id_evaluacion` | Contar evaluaciones registradas. |
| `id_asignacion` | Relaciona la evaluación con su asignación (`related_name='evaluaciones'`). |
| `estado_evaluacion` | Único valor que escribe el sistema: `REGISTRADA`. |
| `decision` | `ACEPTAR` o `RECHAZAR`. |
| `id_version` | Una asignación puede tener una evaluación por versión del artículo (original y corregida). |

### 2.3. Conferencia y habilitación

La conferencia sale de `AsignacionEvaluador.id_articulo.id_conferencia`. Los artículos con `habilitado = False` se excluyen de todas las métricas, igual que en las demás consultas operativas (HU-013).

## 3. Definiciones

| Término | Definición |
|---|---|
| **Asignada** | Asignación de un artículo habilitado en estado `ASIGNADA` o `ACEPTADA`. |
| **Completada** | Asignación que tiene al menos una `Evaluacion` con estado `REGISTRADA`. |
| **Pendiente** | Asignación (`ASIGNADA` o `ACEPTADA`) sin ninguna evaluación registrada. Es la misma regla que usa HU-005 (SDGC-93) para bloquear la eliminación de un evaluador. |
| **Pendiente por aceptar** | Pendiente en estado `ASIGNADA`. |
| **Aceptada sin evaluar** | Pendiente en estado `ACEPTADA`. |

Como una asignación puede quedar con más de una evaluación (versión original y corregida), se separan dos conteos: *asignaciones completadas* (cada asignación cuenta una vez) y *evaluaciones registradas* (cuenta cada registro).

## 4. Métricas por conferencia

| Métrica | Cálculo | Criterio |
|---|---|---|
| `asignaciones_total` | Asignaciones de artículos habilitados de la conferencia. | CA-216 |
| `pendientes` | Asignaciones pendientes. | CA-221A |
| `pendientes_por_aceptar` | Pendientes en estado `ASIGNADA`. | CA-221A |
| `aceptadas_sin_evaluar` | Pendientes en estado `ACEPTADA`. | CA-221A |
| `completadas` | Asignaciones completadas. | CA-221B |
| `evaluaciones_registradas` | Evaluaciones `REGISTRADA` de esas asignaciones. | CA-221B |
| `decisiones.aceptar` / `decisiones.rechazar` | Evaluaciones registradas por decisión. | CA-216 |
| `articulos_con_asignaciones` | Artículos habilitados con al menos una asignación. | CA-216 |
| `avance_porcentaje` | completadas × 100 ÷ asignaciones_total, redondeado a 2 decimales; 0 si no hay asignaciones. | CA-217, CA-221C |
| `estado_avance` | Ver sección 5. | CA-221C |

Se cumple siempre `asignaciones_total = pendientes + completadas` y `pendientes = pendientes_por_aceptar + aceptadas_sin_evaluar`.

## 5. Estado general de avance (CA-221C)

| `estado_avance` | Condición |
|---|---|
| `SIN_ASIGNACIONES` | `asignaciones_total = 0`. Estado vacío (CA-221). |
| `SIN_INICIAR` | Hay asignaciones y `completadas = 0`. |
| `EN_CURSO` | `0 < completadas < asignaciones_total`. |
| `COMPLETADO` | `completadas = asignaciones_total`. |

## 6. Reglas de alcance

- Los resultados son por conferencia; sin conferencia se entrega una fila por cada una.
- Solo se cuentan artículos habilitados. Al deshabilitar un artículo sus asignaciones y evaluaciones dejan de contarse, pero no se borran (HU-013).
- Las cuentas desactivadas de evaluadores no cambian el conteo: la asignación y su evaluación siguen existiendo.
- No se expone el nombre ni el correo de ningún evaluador ni el contenido de las evaluaciones.
- Los valores se calculan en cada consulta, por lo que reflejan al instante nuevas asignaciones, aceptaciones y evaluaciones (CA-219).

## 7. Reutilización

- Pendiente se define igual que en `usuarios/bloqueos_eliminacion.py` (SDGC-93).
- La consulta base de asignaciones y evaluaciones del dashboard es `consultar_datos_revision_dashboard()` (SDGC-338, `articulos/queries.py`); SDGC-367 la reutiliza o la reemplaza por una consulta agregada, sin duplicar la lógica.
- El permiso de acceso es `PuedeConsultarDashboardAdministrativo` (SDGC-347).
