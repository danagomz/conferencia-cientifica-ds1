# SDGC-359 - Identificación de datos para indicadores de artículos

## 1. Objetivo

Identificar los datos y campos existentes en el modelo de datos necesarios para construir los indicadores de artículos por línea temática y por estado, de acuerdo con la HU-028.

Esta actividad corresponde únicamente a la identificación de datos. El diseño de consultas estadísticas y los cálculos se desarrollarán en SDGC-360 y SDGC-361, respectivamente.

## 2. Modelos involucrados

### 2.1. Modelo Articulo

Ubicación: `backend/articulos/models.py`

Campos identificados:

| Campo | Descripción | Uso en los indicadores |
|---|---|---|
| `id_articulo` | Identificador único del artículo. | Contabilizar artículos. |
| `id_conferencia` | Relación con la conferencia. | Identificar la conferencia a la que pertenece el artículo. |
| `id_linea` | Relación con la línea temática. | Clasificar artículos por línea temática. |
| `estado_articulo` | Estado actual del artículo. | Clasificar artículos por estado. |
| `habilitado` | Indica si el artículo está habilitado. | Excluir artículos deshabilitados de los indicadores operativos. |

El campo `estado_articulo` es un `CharField(max_length=30)` sin opciones `choices`. Por tanto, no existe una lista cerrada de estados definida en el modelo.

### 2.2. Modelo LineaTematica

Ubicación: `backend/conferencias/models.py`

Campos identificados:

| Campo | Descripción | Uso en los indicadores |
|---|---|---|
| `id_linea` | Identificador único de la línea temática. | Identificar cada línea. |
| `id_conferencia` | Relación con la conferencia. | Identificar a qué conferencia pertenece la línea. |
| `nombre` | Nombre de la línea temática. | Presentar y clasificar los indicadores por línea. |
| `habilitada` | Indica si la línea está habilitada. | Información de estado de la línea. |

El modelo tiene una restricción que impide repetir el nombre de una línea temática dentro de la misma conferencia.

## 3. Estados identificados en el código

Se encontraron los siguientes valores asignados en el código de producción:

| Estado | Ubicación |
|---|---|
| `REGISTRADO` | `articulos/serializers.py` |
| `ACEPTADO` | `articulos/models.py`, clase `DecisionComite` |
| `RECHAZADO` | `articulos/models.py`, clase `DecisionComite` |
| `CON AVAL PARA PRESENTACIÓN` | `articulos/estado_aval.py` |
| `CON AVAL PARA PUBLICACIÓN` | `articulos/estado_aval_publicacion.py` |

También se encontraron referencias a `EN_REVISION` y `EN EVALUACIÓN` en archivos de pruebas. No se confirmó en esta revisión su asignación en el código de producción.

Debido a que el campo no tiene opciones restringidas, los indicadores deben considerar los valores reales almacenados y no limitarse a una lista parcial de estados.

## 4. Datos necesarios por indicador

### 4.1. Cantidad de artículos por línea temática

Se necesitan los siguientes datos:

- Identificador del artículo: `Articulo.id_articulo`.
- Identificador de la conferencia: `Articulo.id_conferencia`.
- Identificador de la línea temática: `Articulo.id_linea`.
- Nombre de la línea temática: `LineaTematica.nombre`.
- Estado de habilitación del artículo: `Articulo.habilitado`.

Estos datos permiten identificar la conferencia, clasificar sus artículos por línea temática y contabilizar únicamente los artículos habilitados.

### 4.2. Cantidad de artículos por estado

Se necesitan los siguientes datos:

- Identificador del artículo: `Articulo.id_articulo`.
- Identificador de la conferencia: `Articulo.id_conferencia`.
- Estado del artículo: `Articulo.estado_articulo`.
- Estado de habilitación del artículo: `Articulo.habilitado`.

Estos datos permiten clasificar y contabilizar los artículos de cada conferencia según su estado actual, excluyendo los deshabilitados.

## 5. Reglas y consideraciones identificadas

1. Los indicadores deben utilizar información real almacenada en la base de datos.
2. Los artículos con `habilitado=False` deben excluirse de los indicadores operativos.
3. Los artículos deben poder identificarse por conferencia.
4. Para el indicador por línea temática se utilizará la relación entre `Articulo` y `LineaTematica`.
5. Para el indicador por estado se utilizará el campo `estado_articulo`.
6. No se debe confundir `Articulo.habilitado` con `LineaTematica.habilitada`.
7. La HU-028 exige excluir artículos deshabilitados, pero no establece que deban excluirse las líneas temáticas deshabilitadas.
8. No se debe asumir que los estados están limitados a los valores encontrados en una lista parcial, dado que el modelo permite almacenar otros valores.

## 6. Resultado de la actividad

Se identificaron los modelos, campos y relaciones necesarios para construir los dos indicadores solicitados por la HU-028:

- Cantidad de artículos por línea temática.
- Cantidad de artículos por estado.

La identificación constituye el insumo para SDGC-360, correspondiente al diseño de las consultas estadísticas.

Los cálculos de cantidades y porcentajes corresponden a SDGC-361 y no forman parte de esta actividad.
