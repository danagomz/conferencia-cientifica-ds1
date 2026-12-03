"""SDGC-379 (HU-017, CA-120C): notificación por correo de la decisión del comité a los autores.

Al registrarse la decisión se envía un correo a cada autor del artículo y se guarda un registro
por destinatario (enviada o fallida). El registro también guarda cuándo el autor consultó la
decisión. El correo solo lleva el artículo, la decisión y sus fundamentos: nunca datos de los
jurados (SDGC-225).
"""
import logging

from django.core.mail import send_mail
from django.utils import timezone

from .models import DecisionComite, NotificacionDecision

logger = logging.getLogger(__name__)


def asunto_decision(articulo):
    return f'Decisión del comité sobre tu artículo "{articulo.titulo}"'


def cuerpo_decision(autor, decision):
    articulo = decision.id_articulo
    resultado = 'aceptado' if decision.decision == DecisionComite.DECISION_ACEPTADO else 'rechazado'
    return (
        f'Hola {autor.nombres},\n\n'
        f'El comité científico revisó el artículo "{articulo.titulo}" y quedó {resultado}.\n\n'
        f'Fundamentos de la decisión:\n{decision.fundamentos}\n\n'
        'Puedes consultar el detalle ingresando al Sistema de Gestión de Conferencias.'
    )


def notificar_decision(decision):
    """Envía la decisión a cada autor del artículo y guarda el registro de cada envío.

    Un correo que falla no detiene a los demás ni deshace la decisión: queda como FALLIDA.
    Devuelve la lista de notificaciones creadas.
    """
    articulo = decision.id_articulo
    asunto = asunto_decision(articulo)
    notificaciones = []
    destinatarios_vistos = set()

    for autor in articulo.autores.all().order_by('orden_autoria'):
        correo = (autor.email or '').strip().lower()
        if not correo or correo in destinatarios_vistos:
            continue
        destinatarios_vistos.add(correo)

        try:
            send_mail(asunto, cuerpo_decision(autor, decision), None, [autor.email],
                      fail_silently=False)
            estado = NotificacionDecision.ESTADO_ENVIADA
        except Exception:
            logger.exception('No se pudo enviar la decisión del comité a un autor.')
            estado = NotificacionDecision.ESTADO_FALLIDA

        notificaciones.append(NotificacionDecision.objects.create(
            id_decision=decision, id_autor=autor, destinatario=autor.email,
            asunto=asunto, estado_envio=estado,
        ))
    return notificaciones


def registrar_consulta(decision, usuario):
    """Marca como consultadas las notificaciones de la decisión que corresponden al usuario."""
    return NotificacionDecision.objects.filter(
        id_decision=decision, id_autor__id_usuario=usuario, fecha_consulta__isnull=True
    ).update(fecha_consulta=timezone.now())
