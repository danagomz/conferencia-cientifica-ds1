"""SDGC-243 (HU-019): validar que el usuario sea uno de los evaluadores originales del artículo.

Evaluador original es quien fue asignado al artículo y registró su evaluación de la versión
ORIGINAL; son los tres jurados que sustentaron la decisión del comité (SDGC-380). Solo ellos
pueden avalar la versión corregida. Un evaluador asignado que no llegó a evaluar la versión
original, o alguien que no fue asignado, no puede avalar.

Esta pieza solo comprueba quién es el usuario; no registra ningún aval.
"""
from rest_framework.exceptions import PermissionDenied

from .models import AsignacionEvaluador, Evaluacion

TIPO_VERSION_ORIGINAL = 'ORIGINAL'

MENSAJE_NO_ES_EVALUADOR = 'Solo los evaluadores originales de este artículo pueden dar su aval.'
MENSAJE_SIN_EVALUACION_ORIGINAL = (
    'Solo quienes evaluaron la versión original del artículo pueden dar su aval.'
)


def asignaciones_de_evaluadores_originales(articulo):
    """Asignaciones del artículo cuyo evaluador registró su evaluación de la versión original."""
    con_evaluacion = Evaluacion.objects.filter(
        id_version__id_articulo=articulo, id_version__tipo_version=TIPO_VERSION_ORIGINAL
    ).values('id_asignacion')
    return AsignacionEvaluador.objects.filter(
        id_articulo=articulo, id_asignacion__in=con_evaluacion
    )


def asignacion_de_evaluador_original(articulo, usuario):
    """Asignación del usuario como evaluador original del artículo; None si no lo es."""
    return asignaciones_de_evaluadores_originales(articulo).filter(id_evaluador=usuario).first()


def es_evaluador_original(articulo, usuario):
    return asignacion_de_evaluador_original(articulo, usuario) is not None


def validar_evaluador_original(articulo, usuario):
    """Devuelve la asignación del evaluador original; lanza PermissionDenied si no lo es."""
    asignacion = asignacion_de_evaluador_original(articulo, usuario)
    if asignacion is not None:
        return asignacion

    fue_asignado = AsignacionEvaluador.objects.filter(
        id_articulo=articulo, id_evaluador=usuario
    ).exists()
    raise PermissionDenied(
        MENSAJE_SIN_EVALUACION_ORIGINAL if fue_asignado else MENSAJE_NO_ES_EVALUADOR
    )
