"""SDGC-255 (HU-020): validar el plazo de entrega final, sin prórroga automática.

La versión final y el documento de derechos solo se pueden entregar mientras esté vigente el plazo
DOCUMENTOS_FINALES configurado para la conferencia del artículo (CA-142).

Se rechaza (400, campo `plazo`) cuando:
- la conferencia no tiene configurado el plazo de documentos finales,
- el plazo todavía no ha comenzado,
- el plazo ya venció.

Los límites del plazo son inclusivos. Esta pieza solo valida las fechas: no modifica el plazo ni lo
amplía, así que un plazo vencido se mantiene vencido hasta que el administrador lo cambie.
El endpoint de entrega final (SDGC-253) la llama antes de guardar los archivos.
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import Plazo

MENSAJE_SIN_PLAZO = (
    'La conferencia aún no tiene configurado el plazo para entregar la versión final.'
)
MENSAJE_NO_INICIADO = 'El plazo para entregar la versión final aún no ha comenzado.'
MENSAJE_VENCIDO = 'El plazo para entregar la versión final ya venció.'


def plazo_entrega_final(articulo):
    """Plazo DOCUMENTOS_FINALES de la conferencia del artículo; None si no está configurado."""
    return Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia,
        tipo_plazo=Plazo.DOCUMENTOS_FINALES,
    ).first()


def validar_plazo_entrega_final(articulo, ahora=None):
    """Lanza ValidationError si no se puede entregar la versión final en este momento."""
    plazo = plazo_entrega_final(articulo)
    if plazo is None:
        raise ValidationError({'plazo': [MENSAJE_SIN_PLAZO]})

    ahora = ahora or timezone.now()
    if ahora < plazo.fecha_inicio:
        raise ValidationError({'plazo': [MENSAJE_NO_INICIADO]})
    if ahora > plazo.fecha_fin:
        raise ValidationError({'plazo': [MENSAJE_VENCIDO]})


def plazo_entrega_final_abierto(articulo, ahora=None):
    """True si el plazo de entrega final está vigente; útil para mostrar la entrega."""
    try:
        validar_plazo_entrega_final(articulo, ahora)
    except ValidationError:
        return False
    return True
