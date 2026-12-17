"""SDGC-391 (HU-023): aviso por correo a los autores cuando cambia una agenda ya publicada.

Cuando el comité modifica una presentación de una agenda que ya fue publicada, los autores
del artículo afectado reciben un correo con la programación anterior y la nueva.

- Si cambia el día, la sala, la sesión o el horario: se avisa a los autores del artículo.
- Si se cambia el artículo de la presentación: se avisa a los autores del artículo que sale
  (ya no tiene esa presentación) y a los del artículo que entra (quedó programado).
- Si la agenda todavía no está publicada no se envía nada: los autores aún no la conocen.

Un correo que falla no deshace el cambio de la agenda ni detiene los demás envíos: queda en el
log y se cuenta como fallido. El correo no lleva datos de evaluación del artículo.
"""
import logging

from django.core.mail import send_mail

logger = logging.getLogger(__name__)

SIN_PROGRAMACION = 'Sin presentación programada'


def _hora(valor):
    return valor.strftime('%H:%M') if valor else '--:--'


def foto_presentacion(presentacion):
    """Guarda los datos de programación de una presentación para compararlos después."""
    sesion = presentacion.id_sesion
    dia = sesion.id_dia
    return {
        'id_articulo': presentacion.id_articulo_id,
        'fecha': dia.fecha,
        'orden_dia': dia.orden,
        'sala': sesion.id_sala.nombre,
        'id_sesion': sesion.pk,
        'hora_inicio': presentacion.hora_inicio,
        'hora_fin': presentacion.hora_fin,
    }


def describir_programacion(foto):
    """Texto legible de una programación, por ejemplo:
    'Día 1 (2027-03-01), 09:00 - 09:30, Sala 1'."""
    if foto is None:
        return SIN_PROGRAMACION
    return (
        f"Día {foto['orden_dia']} ({foto['fecha'].isoformat()}), "
        f"{_hora(foto['hora_inicio'])} - {_hora(foto['hora_fin'])}, "
        f"{foto['sala']}"
    )


def hubo_cambio_de_programacion(antes, despues):
    """True si cambió algo que el autor necesita saber (día, sala, sesión u horario)."""
    campos = ('fecha', 'sala', 'id_sesion', 'hora_inicio', 'hora_fin')
    return any(antes[campo] != despues[campo] for campo in campos)


def asunto_aviso(articulo):
    return f'Cambio en la agenda: tu artículo "{articulo.titulo}"'


def cuerpo_aviso(autor, articulo, conferencia, programacion_anterior, programacion_nueva):
    return (
        f'Hola {autor.nombres},\n\n'
        f'El comité científico modificó la agenda publicada de la conferencia '
        f'"{conferencia.nombre}" y el cambio afecta a tu artículo "{articulo.titulo}".\n\n'
        f'Programación anterior: {programacion_anterior}\n'
        f'Programación nueva: {programacion_nueva}\n\n'
        'Puedes consultar la agenda actualizada ingresando al Sistema de Gestión de Conferencias.'
    )


def _enviar_a_autores(articulo, conferencia, programacion_anterior, programacion_nueva, vistos):
    """Envía el aviso a cada autor del artículo (sin repetir correos). Devuelve (enviados, fallidos)."""
    enviados = 0
    fallidos = 0
    asunto = asunto_aviso(articulo)

    for autor in articulo.autores.all().order_by('orden_autoria'):
        correo = (autor.email or '').strip().lower()
        if not correo or (articulo.pk, correo) in vistos:
            continue
        vistos.add((articulo.pk, correo))

        cuerpo = cuerpo_aviso(
            autor, articulo, conferencia, programacion_anterior, programacion_nueva,
        )
        try:
            send_mail(asunto, cuerpo, None, [autor.email], fail_silently=False)
            enviados += 1
        except Exception:
            logger.exception('No se pudo enviar el aviso de cambio de agenda a un autor.')
            fallidos += 1

    return enviados, fallidos


def avisar_cambio_presentacion(conferencia, antes, despues, articulo_anterior, articulo_nuevo):
    """Avisa a los autores afectados por el cambio de una presentación de la agenda publicada.

    antes / despues: fotos tomadas con foto_presentacion() antes y después de guardar.
    Devuelve {'enviados': n, 'fallidos': m}. Si no hay que avisar, devuelve ceros.
    """
    resultado = {'enviados': 0, 'fallidos': 0}

    if not conferencia.agenda_publicada:
        return resultado

    vistos = set()
    avisos = []

    if articulo_anterior.pk != articulo_nuevo.pk:
        # El artículo anterior pierde la presentación y el nuevo la recibe.
        avisos.append((articulo_anterior, describir_programacion(antes), SIN_PROGRAMACION))
        avisos.append((articulo_nuevo, SIN_PROGRAMACION, describir_programacion(despues)))
    elif hubo_cambio_de_programacion(antes, despues):
        avisos.append((articulo_nuevo, describir_programacion(antes), describir_programacion(despues)))

    for articulo, programacion_anterior, programacion_nueva in avisos:
        enviados, fallidos = _enviar_a_autores(
            articulo, conferencia, programacion_anterior, programacion_nueva, vistos,
        )
        resultado['enviados'] += enviados
        resultado['fallidos'] += fallidos

    return resultado
