from collections import defaultdict

from django.db.models import Count

from .models import Articulo


def _agregar_porcentajes(resultados):
    """
    Calcula el porcentaje de cada grupo respecto al total
    de artículos habilitados de su conferencia.
    """
    totales_por_conferencia = defaultdict(int)

    for resultado in resultados:
        totales_por_conferencia[resultado['id_conferencia_id']] += (
            resultado['total']
        )

    indicadores = []

    for resultado in resultados:
        total_conferencia = totales_por_conferencia[
            resultado['id_conferencia_id']
        ]

        porcentaje = (
            round(resultado['total'] * 100 / total_conferencia, 2)
            if total_conferencia > 0
            else 0
        )

        indicadores.append({
            **resultado,
            'porcentaje': porcentaje,
        })

    return indicadores


def obtener_indicadores_por_linea():
    """
    Obtiene cantidades y porcentajes de artículos habilitados
    agrupados por conferencia y línea temática.
    """
    resultados = list(
        Articulo.objects
        .filter(habilitado=True)
        .values(
            'id_conferencia_id',
            'id_conferencia__nombre',
            'id_linea_id',
            'id_linea__nombre',
        )
        .annotate(total=Count('id_articulo'))
        .order_by(
            'id_conferencia_id',
            'id_linea__nombre',
        )
    )

    return _agregar_porcentajes(resultados)


def obtener_indicadores_por_estado():
    """
    Obtiene cantidades y porcentajes de artículos habilitados
    agrupados por conferencia y estado actual.
    """
    resultados = list(
        Articulo.objects
        .filter(habilitado=True)
        .values(
            'id_conferencia_id',
            'id_conferencia__nombre',
            'estado_articulo',
        )
        .annotate(total=Count('id_articulo'))
        .order_by(
            'id_conferencia_id',
            'estado_articulo',
        )
    )

    return _agregar_porcentajes(resultados)


def obtener_indicadores_articulos():
    """
    Reúne los indicadores de artículos por línea temática y estado.
    """
    return {
        'por_linea': obtener_indicadores_por_linea(),
        'por_estado': obtener_indicadores_por_estado(),
    }
