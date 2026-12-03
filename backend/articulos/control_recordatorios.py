"""SDGC-290 (HU-033): control para no enviar recordatorios que no corresponden.

Un recordatorio solo se envía a un evaluador asignado que tiene la evaluación pendiente y cuyo
plazo de evaluación está vigente (CA-254, CA-259, CA-260). Esta pieza decide si a una asignación
le corresponde recordatorio; no envía nada ni registra envíos. El proceso que genera y envía los
recordatorios (SDGC-287) la usa para descartar las asignaciones que no corresponden.

No corresponde recordatorio cuando:
- el evaluador ya registró su evaluación del artículo,
- el plazo de evaluación de la conferencia no está configurado, aún no comienza o ya venció
  (los límites son inclusivos, igual que en SDGC-220),
- el artículo fue deshabilitado,
- el evaluador está inactivo o no tiene correo registrado.

Se recuerda tanto al evaluador que ya aceptó como al que aún no responde a su asignación:
ambos tienen la evaluación pendiente.
"""
from django.db.models import Q
from django.utils import timezone

from conferencias.models import Plazo

from .models import AsignacionEvaluador, Evaluacion

MOTIVO_EVALUACION_REGISTRADA = 'EVALUACION_REGISTRADA'
MOTIVO_SIN_PLAZO = 'SIN_PLAZO'
MOTIVO_PLAZO_NO_INICIADO = 'PLAZO_NO_INICIADO'
MOTIVO_PLAZO_VENCIDO = 'PLAZO_VENCIDO'
MOTIVO_ARTICULO_DESHABILITADO = 'ARTICULO_DESHABILITADO'
MOTIVO_EVALUADOR_INACTIVO = 'EVALUADOR_INACTIVO'
MOTIVO_SIN_CORREO = 'SIN_CORREO'


def motivo_sin_recordatorio(asignacion, ahora=None):
    """Motivo por el que NO corresponde recordatorio a la asignación; None si corresponde."""
    ahora = ahora or timezone.now()
    articulo = asignacion.id_articulo
    evaluador = asignacion.id_evaluador

    if Evaluacion.objects.filter(id_asignacion=asignacion).exists():
        return MOTIVO_EVALUACION_REGISTRADA

    plazo = Plazo.objects.filter(
        id_conferencia=articulo.id_conferencia, tipo_plazo=Plazo.EVALUACION
    ).first()
    if plazo is None:
        return MOTIVO_SIN_PLAZO
    if ahora < plazo.fecha_inicio:
        return MOTIVO_PLAZO_NO_INICIADO
    if ahora > plazo.fecha_fin:
        return MOTIVO_PLAZO_VENCIDO

    if not articulo.habilitado:
        return MOTIVO_ARTICULO_DESHABILITADO
    if not evaluador.is_active:
        return MOTIVO_EVALUADOR_INACTIVO
    if not (evaluador.email or '').strip():
        return MOTIVO_SIN_CORREO
    return None


def corresponde_recordatorio(asignacion, ahora=None):
    """True si a la asignación le corresponde recordatorio en este momento."""
    return motivo_sin_recordatorio(asignacion, ahora) is None


def asignaciones_con_recordatorio(ahora=None):
    """Asignaciones a las que corresponde recordatorio, en una sola consulta.

    Aplica las mismas reglas que `motivo_sin_recordatorio`.
    """
    ahora = ahora or timezone.now()
    plazos_vigentes = Plazo.objects.filter(
        tipo_plazo=Plazo.EVALUACION, fecha_inicio__lte=ahora, fecha_fin__gte=ahora
    ).values('id_conferencia')

    return (
        AsignacionEvaluador.objects.filter(
            id_articulo__id_conferencia__in=plazos_vigentes,
            id_articulo__habilitado=True,
            id_evaluador__is_active=True,
        )
        .exclude(Q(id_evaluador__email__isnull=True) | Q(id_evaluador__email__regex=r'^\s*$'))
        .exclude(evaluaciones__isnull=False)
        .select_related('id_articulo', 'id_evaluador')
        .order_by('id_asignacion')
    )
