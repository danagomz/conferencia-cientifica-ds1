"""SDGC-266 (HU-021): validar la fecha límite para la revisión final.

El aval final solo se puede registrar mientras esté vigente el plazo de la etapa final de la
conferencia. El sistema no tiene un tipo de plazo exclusivo para la revisión final, así que se
usa el plazo DOCUMENTOS_FINALES (etapa de documentos finales para publicación). Si el equipo
crea después un tipo propio, solo hay que cambiar `TIPO_PLAZO_REVISION_FINAL`.

Se rechaza (400, campo `plazo`) cuando la conferencia no tiene el plazo configurado, cuando aún
no comienza o cuando ya venció. Los límites son inclusivos. Solo valida fechas: no modifica el
plazo ni lo amplía.
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import Plazo

TIPO_PLAZO_REVISION_FINAL = Plazo.DOCUMENTOS_FINALES

MENSAJE_SIN_PLAZO = (
    'La conferencia aún no tiene configurado el plazo para la revisión final.'
)
MENSAJE_NO_INICIADO = 'El plazo para la revisión final aún no ha comenzado.'
MENSAJE_VENCIDO = 'El plazo para la revisión final ya venció.'


def plazo_revision_final(articulo):
    """Plazo de la revisión final de la conferencia del artículo; None si no está configurado."""
    return Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia,
        tipo_plazo=TIPO_PLAZO_REVISION_FINAL,
    ).first()


def validar_plazo_revision_final(articulo, ahora=None):
    """Lanza ValidationError si no se puede registrar la revisión final en este momento."""
    plazo = plazo_revision_final(articulo)
    if plazo is None:
        raise ValidationError({'plazo': [MENSAJE_SIN_PLAZO]})

    ahora = ahora or timezone.now()
    if ahora < plazo.fecha_inicio:
        raise ValidationError({'plazo': [MENSAJE_NO_INICIADO]})
    if ahora > plazo.fecha_fin:
        raise ValidationError({'plazo': [MENSAJE_VENCIDO]})


def plazo_revision_final_abierto(articulo, ahora=None):
    """Indica si el plazo de la revisión final está vigente."""
    try:
        validar_plazo_revision_final(articulo, ahora)
    except ValidationError:
        return False
    return True
