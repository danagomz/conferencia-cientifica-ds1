"""SDGC-254 (HU-020): validar que el artículo esté habilitado para la entrega final.

Solo un artículo con aval para presentación puede entregar su versión final y el documento de
derechos (CA-137, CA-141). Se exige el aval registrado (dos avales favorables de evaluadores
distintos sobre una misma versión corregida, HU-019) y no solo el estado del artículo, para que
ese estado no se pueda alcanzar por otro camino.

Se rechaza (400, campo `articulo`) cuando:
- el artículo no tiene aval para presentación,
- el artículo tiene el aval pero su estado no es el habilitado para la etapa final.

Esta pieza solo valida. El endpoint que recibe los documentos finales (SDGC-253) la llama antes de
guardar los archivos, junto con la validación del plazo (SDGC-255).
"""
from django.db.models import Count
from rest_framework.exceptions import ValidationError

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .models import Aval

# Estados del artículo en los que se permite la entrega final.
ESTADOS_HABILITADOS_ENTREGA_FINAL = (ESTADO_CON_AVAL_PRESENTACION,)

AVALES_FAVORABLES_REQUERIDOS = 2

MENSAJE_SIN_AVAL = 'El artículo aún no tiene el aval para presentación.'
MENSAJE_ESTADO_NO_HABILITADO = (
    'El artículo no está en el estado habilitado para entregar la versión final.'
)


def tiene_aval_para_presentacion(articulo):
    """True si alguna versión del artículo tiene los avales favorables requeridos.

    Cuenta evaluadores distintos con aval FAVORABLE de presentación sobre la misma versión.
    """
    return (
        Aval.objects.filter(
            id_version__id_articulo=articulo,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
        )
        .values('id_version')
        .annotate(evaluadores=Count('id_usuario_emite', distinct=True))
        .filter(evaluadores__gte=AVALES_FAVORABLES_REQUERIDOS)
        .exists()
    )


def validar_articulo_habilitado_entrega_final(articulo):
    """Lanza ValidationError si el artículo no puede entregar su versión final."""
    if not tiene_aval_para_presentacion(articulo):
        raise ValidationError({'articulo': [MENSAJE_SIN_AVAL]})

    if articulo.estado_articulo not in ESTADOS_HABILITADOS_ENTREGA_FINAL:
        raise ValidationError({'articulo': [MENSAJE_ESTADO_NO_HABILITADO]})


def articulo_habilitado_entrega_final(articulo):
    """True si el artículo puede entregar su versión final; útil para mostrar la entrega."""
    try:
        validar_articulo_habilitado_entrega_final(articulo)
    except ValidationError:
        return False
    return True
