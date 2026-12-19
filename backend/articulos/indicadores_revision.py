"""SDGC-369 (HU-029): cálculos del avance y las cantidades del proceso de revisión.

Parte de los conteos de `consultas_revision.conteos_revision_por_conferencia` (SDGC-367) y calcula,
por conferencia, lo definido en `docs/SDGC-365-metricas-revision.md`:

    {
      "id_conferencia": 3, "nombre": "...", "edicion": "...",
      "sin_datos": false,
      "estado_avance": "EN_CURSO",          # SIN_ASIGNACIONES | SIN_INICIAR | EN_CURSO | COMPLETADO
      "avance_porcentaje": 37.5,            # completadas / asignaciones_total
      "pendientes_porcentaje": 62.5,        # 100 - avance_porcentaje
      "asignaciones_total": 8, "completadas": 3, "pendientes": 5,
      "pendientes_por_aceptar": 2, "aceptadas_sin_evaluar": 3,
      "evaluaciones_registradas": 3,
      "decisiones": {"aceptar": 2, "rechazar": 1},
      "articulos_con_asignaciones": 4
    }

Siempre se cumple `asignaciones_total = completadas + pendientes`. Sin asignaciones el avance es 0 y
el estado es `SIN_ASIGNACIONES` (estado vacío, CA-221).
"""
from .consultas_revision import conteos_revision_por_conferencia

ESTADO_SIN_ASIGNACIONES = 'SIN_ASIGNACIONES'
ESTADO_SIN_INICIAR = 'SIN_INICIAR'
ESTADO_EN_CURSO = 'EN_CURSO'
ESTADO_COMPLETADO = 'COMPLETADO'


def porcentaje(parte, total):
    """Porcentaje redondeado a 2 decimales; 0 si no hay total."""
    return round(parte * 100 / total, 2) if total else 0


def estado_de_avance(asignaciones_total, completadas):
    if asignaciones_total == 0:
        return ESTADO_SIN_ASIGNACIONES
    if completadas == 0:
        return ESTADO_SIN_INICIAR
    if completadas == asignaciones_total:
        return ESTADO_COMPLETADO
    return ESTADO_EN_CURSO


def calcular_indicadores_revision(conteos):
    """Convierte la fila de conteos de una conferencia en sus indicadores."""
    total = conteos['asignaciones_total']
    completadas = conteos['completadas']
    pendientes = conteos['pendientes_por_aceptar'] + conteos['aceptadas_sin_evaluar']
    avance = porcentaje(completadas, total)
    return {
        'id_conferencia': conteos['id_conferencia'],
        'nombre': conteos['nombre'],
        'edicion': conteos['edicion'],
        'sin_datos': total == 0,
        'estado_avance': estado_de_avance(total, completadas),
        'avance_porcentaje': avance,
        'pendientes_porcentaje': round(100 - avance, 2) if total else 0,
        'asignaciones_total': total,
        'completadas': completadas,
        'pendientes': pendientes,
        'pendientes_por_aceptar': conteos['pendientes_por_aceptar'],
        'aceptadas_sin_evaluar': conteos['aceptadas_sin_evaluar'],
        'evaluaciones_registradas': conteos['evaluaciones_registradas'],
        'decisiones': {
            'aceptar': conteos['decisiones_aceptar'],
            'rechazar': conteos['decisiones_rechazar'],
        },
        'articulos_con_asignaciones': conteos['articulos_con_asignaciones'],
    }


def obtener_indicadores_revision(id_conferencia=None):
    """Indicadores de revisión de todas las conferencias, o solo de la indicada."""
    return [
        calcular_indicadores_revision(fila)
        for fila in conteos_revision_por_conferencia(id_conferencia)
    ]
