"""Consultas para el dashboard del autor (HU-027)."""

from django.db.models import Count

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
