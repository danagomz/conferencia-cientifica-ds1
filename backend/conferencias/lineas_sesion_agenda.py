"""SDGC-305 (HU-022): garantizar que cada sesión agrupe artículos de una sola línea temática.

Cada sesión de la agenda pertenece a una línea temática. Todos los artículos programados en ella
deben ser de esa misma línea. Solo valida: no mueve ni quita presentaciones.
"""
from rest_framework.exceptions import ValidationError

from .models import PresentacionAgenda


def problemas_linea_tematica_sesion(sesion):
    """Mensajes de los artículos de la sesión cuya línea no coincide con la de la sesión."""
    presentaciones = (
        PresentacionAgenda.objects.filter(id_sesion=sesion)
        .select_related('id_articulo__id_linea')
        .order_by('orden')
    )
    return [
        (
            f'El artículo «{p.id_articulo.titulo}» es de la línea «{p.id_articulo.id_linea.nombre}» '
            f'y no puede estar en una sesión de la línea «{sesion.id_linea.nombre}».'
        )
        for p in presentaciones
        if p.id_articulo.id_linea_id != sesion.id_linea_id
    ]


def validar_linea_tematica_sesion(sesion):
    """Lanza ValidationError (campo `sesion`) si la sesión mezcla líneas temáticas."""
    problemas = problemas_linea_tematica_sesion(sesion)
    if problemas:
        raise ValidationError({'sesion': problemas})


def articulo_cabe_en_sesion(articulo, sesion):
    """True si el artículo es de la línea temática de la sesión (útil antes de programarlo)."""
    return articulo.id_linea_id == sesion.id_linea_id
