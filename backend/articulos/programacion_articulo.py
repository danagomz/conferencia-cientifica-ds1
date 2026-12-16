"""SDGC-325 (HU-025): programación publicada de un artículo.

GET /api/articulos/<id>/programacion/

Devuelve cuándo y dónde se presenta el artículo según la agenda PUBLICADA de su conferencia.
Es la misma información de la agenda general (`/api/conferencias/<id>/agenda-publicada/`),
filtrada a este artículo: día, horario, sala, sesión y línea temática (CA-184 a CA-188A).

`estado_programacion` dice qué mostrar:
- PROGRAMADA:         trae `programacion` con los datos de la presentación.
- SIN_PROGRAMACION:   la agenda está publicada pero el artículo no tiene presentación (CA-188).
- AGENDA_NO_PUBLICADA: la agenda todavía no se publica; no se muestra ninguna programación.

Permisos como el detalle del artículo: administrador y comité ven cualquier artículo habilitado,
el autor solo los suyos. Un artículo deshabilitado no existe para nadie (404) y nunca devuelve
programación (restricción de la HU).
"""
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from conferencias.models import PresentacionAgenda

from .estados_programacion import ESTADOS_CON_PROGRAMACION
from .permisos_detalle import (
    MENSAJE_NO_ASOCIADO, MENSAJE_NO_DISPONIBLE, PuedeConsultarDetalleArticulo, puede_ver_articulo,
)
from .queries import consultar_articulos

PROGRAMADA = 'PROGRAMADA'
SIN_PROGRAMACION = 'SIN_PROGRAMACION'
AGENDA_NO_PUBLICADA = 'AGENDA_NO_PUBLICADA'

MENSAJE_AGENDA_NO_PUBLICADA = 'La agenda de la conferencia aún no ha sido publicada.'
MENSAJE_SIN_PROGRAMACION = 'Este artículo todavía no tiene una presentación programada.'


def _hora(valor):
    return valor.strftime('%H:%M') if valor else None


def presentacion_publicada(articulo):
    """La presentación del artículo en la agenda de su conferencia, o None."""
    return (
        PresentacionAgenda.objects
        .filter(
            id_articulo=articulo,
            id_articulo__habilitado=True,
            id_articulo__estado_articulo__in=ESTADOS_CON_PROGRAMACION,
            id_sesion__id_dia__id_conferencia=articulo.id_conferencia_id,
        )
        .select_related('id_sesion__id_dia', 'id_sesion__id_sala', 'id_sesion__id_linea')
        .first()
    )


def datos_de_programacion(presentacion):
    sesion = presentacion.id_sesion
    dia = sesion.id_dia
    return {
        'id_presentacion': presentacion.id_presentacion,
        'orden': presentacion.orden,
        'dia': {'id_dia': dia.id_dia, 'fecha': dia.fecha.isoformat(), 'orden': dia.orden},
        'hora_inicio': _hora(presentacion.hora_inicio),
        'hora_fin': _hora(presentacion.hora_fin),
        'sesion': {
            'id_sesion': sesion.id_sesion,
            'hora_inicio': _hora(sesion.hora_inicio),
            'hora_fin': _hora(sesion.hora_fin),
        },
        'sala': {'id_sala': sesion.id_sala_id, 'nombre': sesion.id_sala.nombre},
        'linea_tematica': {
            'id_linea': sesion.id_linea_id, 'nombre': sesion.id_linea.nombre,
        },
    }


def programacion_del_articulo(articulo):
    """Respuesta de programación de un artículo habilitado."""
    respuesta = {
        'id_articulo': articulo.pk,
        'titulo': articulo.titulo,
        'id_conferencia': articulo.id_conferencia_id,
        'estado_programacion': None,
        'mensaje': None,
        'programacion': None,
    }
    if not articulo.id_conferencia.agenda_publicada:
        respuesta.update(estado_programacion=AGENDA_NO_PUBLICADA, mensaje=MENSAJE_AGENDA_NO_PUBLICADA)
        return respuesta
    presentacion = presentacion_publicada(articulo)
    if presentacion is None:
        respuesta.update(estado_programacion=SIN_PROGRAMACION, mensaje=MENSAJE_SIN_PROGRAMACION)
        return respuesta
    respuesta.update(
        estado_programacion=PROGRAMADA, programacion=datos_de_programacion(presentacion),
    )
    return respuesta


class ProgramacionArticuloView(APIView):
    permission_classes = [PuedeConsultarDetalleArticulo]

    def get(self, request, pk):
        # Si no existe o está deshabilitado: 404 para todos, igual que el detalle.
        articulo = consultar_articulos().filter(pk=pk).select_related('id_conferencia').first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        if not puede_ver_articulo(request.user, articulo):
            raise PermissionDenied(MENSAJE_NO_ASOCIADO)
        return Response(programacion_del_articulo(articulo))
