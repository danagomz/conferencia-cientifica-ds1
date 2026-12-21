"""SDGC-235 (HU-018): validar el plazo para entregar la versión corregida, sin ampliación automática.

La versión corregida solo se entrega mientras el plazo VERSIONES_CORREGIDAS de la conferencia
esté vigente (CA-124). El plazo lo define el administrador o el comité en la configuración de la
conferencia (HU-030).

Se rechaza (400, campo `plazo`) cuando:
- la conferencia no tiene configurado el plazo de versiones corregidas,
- el plazo aún no comenzó,
- el plazo ya venció.

No hay ampliación automática: no existe un periodo de gracia, un rechazo no mueve la fecha límite
y solo una persona con permiso de configuración puede cambiarla desde la conferencia. Esta pieza
únicamente lee el plazo y nunca lo modifica.

Esta pieza solo valida. El endpoint que recibe la versión corregida (SDGC-232) la llama antes de
guardar el archivo, junto con la validación del estado del artículo (SDGC-233).
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import Plazo

MENSAJE_SIN_PLAZO = (
    'La conferencia aún no tiene configurado el plazo para entregar versiones corregidas.'
)
MENSAJE_NO_INICIADO = 'El plazo para entregar la versión corregida aún no ha comenzado.'
MENSAJE_VENCIDO = 'El plazo para entregar la versión corregida ya venció.'


def plazo_version_corregida(articulo):
    """Plazo de versiones corregidas de la conferencia del artículo, o None si no existe."""
    return Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia, tipo_plazo=Plazo.VERSIONES_CORREGIDAS
    ).first()


def validar_plazo_version_corregida(articulo, ahora=None):
    """Lanza ValidationError si hoy no se puede entregar la versión corregida del artículo."""
    plazo = plazo_version_corregida(articulo)
    if plazo is None:
        raise ValidationError({'plazo': [MENSAJE_SIN_PLAZO]})

    ahora = ahora or timezone.now()
    if ahora < plazo.fecha_inicio:
        raise ValidationError({'plazo': [MENSAJE_NO_INICIADO]})
    if ahora > plazo.fecha_fin:
        raise ValidationError({'plazo': [MENSAJE_VENCIDO]})


def plazo_version_corregida_abierto(articulo, ahora=None):
    """True si hoy se puede entregar la versión corregida; útil para mostrar u ocultar la carga."""
    try:
        validar_plazo_version_corregida(articulo, ahora)
    except ValidationError:
        return False
    return True
