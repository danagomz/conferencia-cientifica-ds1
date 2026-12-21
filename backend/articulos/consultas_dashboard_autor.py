"""Consultas para el dashboard del autor (HU-027)."""

from django.db.models import Count, Q

from .permisos_propios import articulos_propios


def consultar_articulos_por_estado(usuario):
    """
    Consulta cuántos artículos propios tiene el autor en cada estado.

    No incluye artículos asociados a otras cuentas.
    """
    return (
        articulos_propios(usuario)
        .values('estado_articulo')
        .annotate(total=Count('id_articulo'))
        .order_by('estado_articulo')
    )

def consultar_avance_evaluaciones(usuario):
    """
    Consulta el avance de las evaluaciones de los artículos propios.

    No expone información que permita identificar a los evaluadores.
    """
    resultados = (
        articulos_propios(usuario)
        .annotate(
            total_asignaciones=Count(
                'asignaciones_evaluador__id_asignacion',
                distinct=True
            ),
            pendientes_aceptacion=Count(
                'asignaciones_evaluador__id_asignacion',
                filter=Q(
                    asignaciones_evaluador__estado_asignacion=
                    'ASIGNADA'
                ),
                distinct=True
            ),
            asignaciones_aceptadas=Count(
                'asignaciones_evaluador__id_asignacion',
                filter=Q(
                    asignaciones_evaluador__estado_asignacion=
                    'ACEPTADA'
                ),
                distinct=True
            ),
            total_evaluaciones=Count(
                'asignaciones_evaluador__evaluaciones__id_evaluacion',
                filter=Q(
                    asignaciones_evaluador__evaluaciones__estado_evaluacion=
                    'REGISTRADA'
                ),
                distinct=True
            ),
            decisiones_aceptar=Count(
                'asignaciones_evaluador__evaluaciones__id_evaluacion',
                filter=Q(
                    asignaciones_evaluador__evaluaciones__estado_evaluacion=
                    'REGISTRADA',
                    asignaciones_evaluador__evaluaciones__decision=
                    'ACEPTAR'
                ),
                distinct=True
            ),
            decisiones_rechazar=Count(
                'asignaciones_evaluador__evaluaciones__id_evaluacion',
                filter=Q(
                    asignaciones_evaluador__evaluaciones__estado_evaluacion=
                    'REGISTRADA',
                    asignaciones_evaluador__evaluaciones__decision=
                    'RECHAZAR'
                ),
                distinct=True
            ),
        )
        .values(
            'id_articulo',
            'total_asignaciones',
            'pendientes_aceptacion',
            'asignaciones_aceptadas',
            'total_evaluaciones',
            'decisiones_aceptar',
            'decisiones_rechazar',
        )
        .order_by('id_articulo')
    )

    return [
        {
            'id_articulo': item['id_articulo'],
            'total_asignaciones': item['total_asignaciones'],
            'pendientes_aceptacion': item['pendientes_aceptacion'],
            'asignaciones_aceptadas': item['asignaciones_aceptadas'],
            'total_evaluaciones': item['total_evaluaciones'],
            'decisiones': {
                'aceptar': item['decisiones_aceptar'],
                'rechazar': item['decisiones_rechazar'],
            },
        }
        for item in resultados
    ]

def consultar_indicadores_autor(usuario):
    """
    Calcula los indicadores generales de los artículos propios del autor.
    """
    estados = list(consultar_articulos_por_estado(usuario))
    avances = consultar_avance_evaluaciones(usuario)

    articulos_por_estado = {
        item['estado_articulo']: item['total']
        for item in estados
    }

    return {
        'total_articulos': sum(articulos_por_estado.values()),
        'articulos_por_estado': articulos_por_estado,
        'evaluaciones': {
            'total_asignaciones': sum(
                item['total_asignaciones'] for item in avances
            ),
            'pendientes_aceptacion': sum(
                item['pendientes_aceptacion'] for item in avances
            ),
            'asignaciones_aceptadas': sum(
                item['asignaciones_aceptadas'] for item in avances
            ),
            'total_evaluaciones': sum(
                item['total_evaluaciones'] for item in avances
            ),
            'decisiones': {
                'aceptar': sum(
                    item['decisiones']['aceptar'] for item in avances
                ),
                'rechazar': sum(
                    item['decisiones']['rechazar'] for item in avances
                ),
            },
        },
    }
