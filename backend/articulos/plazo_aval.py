"""SDGC-245 (HU-019): validar la fecha límite para registrar avales.

Los avales de presentación solo se pueden registrar mientras esté vigente
el plazo AVALES configurado para la conferencia del artículo.

Se rechaza cuando:
- La conferencia no tiene configurado el plazo de avales.
- El plazo todavía no ha comenzado.
- El plazo ya venció.

Esta pieza únicamente valida las fechas. No modifica el plazo ni registra
el aval. La validación de quién puede emitirlo corresponde a otra regla.
"""

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import Plazo


MENSAJE_SIN_PLAZO = (
    'La conferencia aún no tiene configurado el plazo para registrar avales.'
)
MENSAJE_NO_INICIADO = 'El plazo para registrar avales aún no ha comenzado.'
MENSAJE_VENCIDO = 'El plazo para registrar avales ya venció.'


def plazo_aval(articulo):
    """Obtiene el plazo AVALES de la conferencia del artículo, o None si no existe."""
    return Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia,
        tipo_plazo=Plazo.AVALES,
    ).first()


def validar_plazo_aval(articulo, ahora=None):
    """Lanza ValidationError si no se puede registrar un aval en este momento."""
    plazo = plazo_aval(articulo)

    if plazo is None:
        raise ValidationError({'plazo': [MENSAJE_SIN_PLAZO]})

    ahora = ahora or timezone.now()

    if ahora < plazo.fecha_inicio:
        raise ValidationError({'plazo': [MENSAJE_NO_INICIADO]})

    if ahora > plazo.fecha_fin:
        raise ValidationError({'plazo': [MENSAJE_VENCIDO]})


def plazo_aval_abierto(articulo, ahora=None):
    """Indica si el plazo para registrar avales está vigente."""
    try:
        validar_plazo_aval(articulo, ahora)
    except ValidationError:
        return False

    return True