"""SDGC-390 (HU-023): validar cruces de autores entre salas."""

from rest_framework.exceptions import ValidationError

from .models import PresentacionAgenda
from .validaciones_agenda import hay_cruce

def identificadores_autores(articulo):
    """Obtiene identificadores de autores por usuario y correo normalizado."""
    identificadores = set()

    for autor in articulo.autores.all():
        if autor.id_usuario_id:
            identificadores.add(('usuario', autor.id_usuario_id))

        correo = (autor.email or '').strip().lower()
        if correo:
            identificadores.add(('email', correo))

    return identificadores


def problemas_de_conflicto_autores(
        articulo,
        sesion,
        hora_inicio,
        hora_fin,
        excluir_presentacion=None,
):
    """Detecta autores compartidos en presentaciones simultáneas de otras salas."""
    autores_propuestos = identificadores_autores(articulo)

    if not autores_propuestos:
        return []

    existentes = PresentacionAgenda.objects.filter(
        id_sesion__id_dia_id=sesion.id_dia_id,
    ).exclude(
        id_sesion__id_sala_id=sesion.id_sala_id,
    ).select_related(
        'id_articulo',
        'id_sesion__id_sala',
    ).prefetch_related(
        'id_articulo__autores',
    )

    if excluir_presentacion is not None:
        existentes = existentes.exclude(pk=excluir_presentacion.pk)

    problemas = []

    for otra in existentes:
        if not hay_cruce(
                hora_inicio,
                hora_fin,
                otra.hora_inicio,
                otra.hora_fin,
        ):
            continue

        autores_existentes = identificadores_autores(otra.id_articulo)

        if autores_propuestos & autores_existentes:
            problemas.append(
                f'El artículo «{articulo.titulo}» comparte autor con '
                f'«{otra.id_articulo.titulo}», programado simultáneamente '
                f'en la sala «{otra.id_sesion.id_sala.nombre}».'
            )

    return problemas


def validar_sin_conflicto_autores(
        articulo,
        sesion,
        hora_inicio,
        hora_fin,
        excluir_presentacion=None,
):
    """Lanza ValidationError si un autor tiene presentaciones simultáneas."""
    problemas = problemas_de_conflicto_autores(
        articulo,
        sesion,
        hora_inicio,
        hora_fin,
        excluir_presentacion,
    )

    if problemas:
        raise ValidationError({'autores': problemas})
