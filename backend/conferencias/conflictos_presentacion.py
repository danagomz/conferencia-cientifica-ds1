"""SDGC-302 (HU-023): validar ausencia de duplicidad de presentación y conflicto dentro de una sala.

Al editar la agenda:
- un artículo no puede quedar programado más de una vez (se ignora la presentación que se está
  moviendo, porque cambia de lugar y no se duplica),
- una presentación no puede cruzarse con otra de la misma sala y día, aunque sean de sesiones
  distintas, y
- tampoco puede quedar en una sesión que se cruza con otra sesión de la misma sala.

La duplicidad y el cruce de sala devuelven mensajes distintos para que la pantalla los muestre
por separado. Solo valida (no guarda) y se conecta al guardado de cambios (SDGC-304).
"""
from rest_framework.exceptions import ValidationError

from .models import PresentacionAgenda, SesionAgenda
from .validaciones_agenda import hay_cruce


def problemas_de_duplicidad(articulo, excluir_presentacion=None):
    """Mensaje si el artículo ya está programado en otra presentación."""
    existentes = PresentacionAgenda.objects.filter(id_articulo=articulo)
    if excluir_presentacion is not None:
        existentes = existentes.exclude(pk=excluir_presentacion.pk)
    return [
        f'«{articulo.titulo}» ya está programado el {p.id_sesion.id_dia.fecha} de '
        f'{p.hora_inicio:%H:%M} a {p.hora_fin:%H:%M} en la sala «{p.id_sesion.id_sala.nombre}».'
        for p in existentes.select_related('id_sesion__id_dia', 'id_sesion__id_sala')
    ]


def problemas_de_conflicto_en_sala(sesion, hora_inicio, hora_fin, excluir_presentacion=None):
    """Cruces con otras presentaciones o sesiones de la misma sala y día."""
    problemas = []
    sala = sesion.id_sala

    presentaciones = PresentacionAgenda.objects.filter(
        id_sesion__id_sala_id=sesion.id_sala_id, id_sesion__id_dia_id=sesion.id_dia_id,
    ).select_related('id_articulo')
    if excluir_presentacion is not None:
        presentaciones = presentaciones.exclude(pk=excluir_presentacion.pk)
    for otra in presentaciones:
        if hay_cruce(hora_inicio, hora_fin, otra.hora_inicio, otra.hora_fin):
            problemas.append(
                f'Hay un conflicto en la sala «{sala.nombre}» con «{otra.id_articulo.titulo}» '
                f'({otra.hora_inicio:%H:%M}-{otra.hora_fin:%H:%M}).'
            )

    otras_sesiones = SesionAgenda.objects.filter(
        id_sala_id=sesion.id_sala_id, id_dia_id=sesion.id_dia_id,
    ).exclude(pk=sesion.pk)
    for otra in otras_sesiones:
        if hay_cruce(sesion.hora_inicio, sesion.hora_fin, otra.hora_inicio, otra.hora_fin):
            problemas.append(
                f'La sesión elegida se cruza con otra sesión de la sala «{sala.nombre}» '
                f'({otra.hora_inicio:%H:%M}-{otra.hora_fin:%H:%M}).'
            )
    return problemas


def validar_sin_conflictos(articulo, sesion, hora_inicio, hora_fin, excluir_presentacion=None):
    """Lanza ValidationError con `articulo` (duplicidad) y/o `sala` (conflicto) según corresponda."""
    errores = {}
    duplicidad = problemas_de_duplicidad(articulo, excluir_presentacion)
    if duplicidad:
        errores['articulo'] = duplicidad
    conflicto = problemas_de_conflicto_en_sala(sesion, hora_inicio, hora_fin, excluir_presentacion)
    if conflicto:
        errores['sala'] = conflicto
    if errores:
        raise ValidationError(errores)
