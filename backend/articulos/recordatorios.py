"""SDGC-287 (HU-033): generación y envío de los recordatorios a evaluadores.

`generar_y_enviar_recordatorios` recorre las asignaciones a las que corresponde recordatorio
(SDGC-290), y envía un correo al evaluador cuando el plazo de evaluación está próximo a vencer
(CA-255, CA-256, CA-258). Cada intento queda registrado en RecordatorioEvaluador.

Política de envío definida en SDGC-383 (docs/politica-recordatorios-evaluadores.md). Se puede
cambiar con las variables de entorno, sin tocar el código:
- RECORDATORIO_ANTICIPACION_DIAS (2): se recuerda cuando faltan esos días o menos para el cierre.
- RECORDATORIO_INTERVALO_HORAS (24): no se repite un recordatorio ya enviado dentro de ese tiempo
  (CA-261A). Un envío fallido no cuenta: se reintenta en la siguiente ejecución.
- RECORDATORIO_MAXIMO_POR_EVALUACION (2): recordatorios enviados como máximo a una asignación
  para una misma fecha límite. Si el comité cambia la fecha límite, el conteo empieza de nuevo.
Con estos valores, cada evaluación pendiente recibe como máximo dos recordatorios: cuando faltan
48 horas y cuando faltan 24 horas para el cierre del plazo de evaluación.

El correo sale por el servicio de correo configurado en el backend (SDGC-288): en el servidor es
la API de Brevo (usuarios.correo_brevo.BrevoEmailBackend), igual que el PIN y la decisión del comité.

Esta pieza no se programa sola: el mecanismo que la ejecuta periódicamente es SDGC-279.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from conferencias.models import Plazo

from .control_recordatorios import asignaciones_con_recordatorio
from .mensaje_recordatorio import asunto_recordatorio, cuerpo_recordatorio
from .models import RecordatorioEvaluador

logger = logging.getLogger(__name__)

ANTICIPACION_DIAS_POR_DEFECTO = 2
INTERVALO_HORAS_POR_DEFECTO = 24
MAXIMO_POR_EVALUACION_POR_DEFECTO = 2


def anticipacion():
    dias = getattr(settings, 'RECORDATORIO_ANTICIPACION_DIAS', ANTICIPACION_DIAS_POR_DEFECTO)
    return timedelta(days=dias)


def intervalo_minimo():
    horas = getattr(settings, 'RECORDATORIO_INTERVALO_HORAS', INTERVALO_HORAS_POR_DEFECTO)
    return timedelta(hours=horas)


def maximo_por_evaluacion():
    return getattr(settings, 'RECORDATORIO_MAXIMO_POR_EVALUACION', MAXIMO_POR_EVALUACION_POR_DEFECTO)


def recordatorios_enviados(asignacion, fecha_limite):
    """Cantidad de recordatorios enviados a la asignación para esa fecha límite (SDGC-383)."""
    return RecordatorioEvaluador.objects.filter(
        id_asignacion=asignacion,
        estado_envio=RecordatorioEvaluador.ESTADO_ENVIADO,
        fecha_limite=fecha_limite,
    ).count()


def ya_recordado(asignacion, ahora, intervalo):
    """True si ya se envió un recordatorio de la asignación dentro del intervalo mínimo."""
    return RecordatorioEvaluador.objects.filter(
        id_asignacion=asignacion,
        estado_envio=RecordatorioEvaluador.ESTADO_ENVIADO,
        fecha_envio__gt=ahora - intervalo,
    ).exists()


def enviar_recordatorio(asignacion, fecha_limite, ahora):
    """Envía el correo y guarda el registro. Un fallo queda como FALLIDO y no detiene el proceso."""
    evaluador = asignacion.id_evaluador
    asunto = asunto_recordatorio(asignacion.id_articulo)
    try:
        send_mail(asunto, cuerpo_recordatorio(asignacion, fecha_limite), None,
                  [evaluador.email], fail_silently=False)
        estado = RecordatorioEvaluador.ESTADO_ENVIADO
    except Exception:
        logger.exception('No se pudo enviar el recordatorio de evaluación a un evaluador.')
        estado = RecordatorioEvaluador.ESTADO_FALLIDO

    return RecordatorioEvaluador.objects.create(
        id_asignacion=asignacion, destinatario=evaluador.email, asunto=asunto,
        estado_envio=estado, fecha_envio=ahora, fecha_limite=fecha_limite,
    )


def generar_y_enviar_recordatorios(ahora=None):
    """Envía los recordatorios que corresponden en este momento y devuelve un resumen."""
    ahora = ahora or timezone.now()
    margen = anticipacion()
    intervalo = intervalo_minimo()
    maximo = maximo_por_evaluacion()
    resumen = {'revisadas': 0, 'enviados': 0, 'fallidos': 0, 'lejanos': 0, 'repetidos': 0}
    plazos = {}

    for asignacion in asignaciones_con_recordatorio(ahora):
        resumen['revisadas'] += 1
        id_conferencia = asignacion.id_articulo.id_conferencia_id
        if id_conferencia not in plazos:
            plazos[id_conferencia] = Plazo.objects.get(
                id_conferencia=id_conferencia, tipo_plazo=Plazo.EVALUACION
            ).fecha_fin
        fecha_limite = plazos[id_conferencia]

        if fecha_limite - ahora > margen:
            resumen['lejanos'] += 1
            continue
        if ya_recordado(asignacion, ahora, intervalo):
            resumen['repetidos'] += 1
            continue
        if recordatorios_enviados(asignacion, fecha_limite) >= maximo:
            resumen['repetidos'] += 1
            continue

        recordatorio = enviar_recordatorio(asignacion, fecha_limite, ahora)
        if recordatorio.estado_envio == RecordatorioEvaluador.ESTADO_ENVIADO:
            resumen['enviados'] += 1
        else:
            resumen['fallidos'] += 1
    return resumen
