"""SDGC-233 (HU-018): validar que el artículo esté ACEPTADO por decisión registrada del comité.

Solo un artículo que el comité aceptó puede entregar una versión corregida (CA-121, CA-125).
Se exige la decisión registrada (HU-017, SDGC-221) y no solo el estado del artículo, para que
ese estado no se pueda alcanzar por otro camino.

Se rechaza (400, campo `articulo`) cuando:
- el comité aún no registró la decisión del artículo,
- la decisión registrada es RECHAZADO,
- el estado del artículo no coincide con una decisión ACEPTADO.

Esta pieza solo valida. El endpoint que recibe la versión corregida (SDGC-232) la llama antes de
guardar el archivo, junto con la validación del plazo (SDGC-235).
"""
from rest_framework.exceptions import ValidationError

from .models import DecisionComite

MENSAJE_SIN_DECISION = 'El comité aún no ha registrado la decisión de este artículo.'
MENSAJE_NO_ACEPTADO = (
    'Solo un artículo aceptado por el comité puede entregar una versión corregida.'
)


def validar_articulo_aceptado(articulo):
    """Lanza ValidationError si el artículo no tiene una decisión ACEPTADO registrada."""
    decision = DecisionComite.objects.filter(id_articulo=articulo).first()
    if decision is None:
        raise ValidationError({'articulo': [MENSAJE_SIN_DECISION]})

    aceptado = (
        decision.decision == DecisionComite.DECISION_ACEPTADO
        and articulo.estado_articulo == DecisionComite.DECISION_ACEPTADO
    )
    if not aceptado:
        raise ValidationError({'articulo': [MENSAJE_NO_ACEPTADO]})


def articulo_aceptado(articulo):
    """True si el artículo puede entregar una versión corregida; útil para mostrar la carga."""
    try:
        validar_articulo_aceptado(articulo)
    except ValidationError:
        return False
    return True
