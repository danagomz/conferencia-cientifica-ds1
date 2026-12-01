"""SDGC-220 (HU-016): validar la fecha límite de evaluación configurada para la conferencia.

La evaluación de un artículo solo se puede registrar mientras el plazo EVALUACION de su
conferencia esté vigente (CA-111). El plazo lo define el administrador o el comité en la
configuración de la conferencia (HU-030).

Se rechaza (400, campo `plazo`) cuando:
- la conferencia no tiene configurado el plazo de evaluación,
- el plazo aún no comenzó,
- el plazo ya venció.

Esta pieza solo valida. El endpoint que registra la evaluación (SDGC-214) la llama antes
de guardar.
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import Plazo

MENSAJE_SIN_PLAZO = 'La conferencia aún no tiene configurado el plazo de evaluación.'
MENSAJE_NO_INICIADO = 'El plazo de evaluación aún no ha comenzado.'
MENSAJE_VENCIDO = 'El plazo de evaluación ya venció.'


def plazo_evaluacion(articulo):
    """Plazo de evaluación de la conferencia del artículo, o None si no está configurado."""
    return Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia, tipo_plazo=Plazo.EVALUACION
    ).first()


def validar_plazo_evaluacion(articulo, ahora=None):
    """Lanza ValidationError si hoy no se puede registrar una evaluación del artículo."""
    plazo = plazo_evaluacion(articulo)
    if plazo is None:
        raise ValidationError({'plazo': [MENSAJE_SIN_PLAZO]})

    ahora = ahora or timezone.now()
    if ahora < plazo.fecha_inicio:
        raise ValidationError({'plazo': [MENSAJE_NO_INICIADO]})
    if ahora > plazo.fecha_fin:
        raise ValidationError({'plazo': [MENSAJE_VENCIDO]})


def plazo_evaluacion_abierto(articulo, ahora=None):
    """True si hoy se puede registrar una evaluación; útil para mostrar u ocultar acciones."""
    try:
        validar_plazo_evaluacion(articulo, ahora)
    except ValidationError:
        return False
    return True
