"""SDGC-385 (HU-022): aprobación y publicación explícita de la agenda.

POST /api/conferencias/<id_conferencia>/publicar-agenda/  (administrador o comité científico)

Solo una persona autorizada, de forma explícita, publica la agenda; hasta entonces la agenda es
una propuesta y no se consulta públicamente. Antes de publicar se comprueba que:
- la agenda tenga presentaciones programadas,
- no tenga problemas de duración, descansos, salas, duplicados ni líneas temáticas (SDGC-305 y
  SDGC-306),
- todos los artículos programados sigan habilitados y con aval para presentación.

Publicar marca `agenda_publicada` y guarda la fecha en `fecha_publicacion_agenda`. Una agenda ya
publicada no se vuelve a publicar (409) ni se puede regenerar (ver generar_agenda).
"""
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.estados_programacion import ESTADOS_CON_PROGRAMACION
from usuarios.permissions import EsAdminOComite

from .models import Conferencia, PresentacionAgenda
from .servicio_generacion_agenda import AgendaPublicadaError
from .validaciones_agenda import problemas_agenda

MENSAJE_YA_PUBLICADA = 'La agenda ya fue publicada.'
MENSAJE_SIN_PRESENTACIONES = 'La agenda no tiene presentaciones programadas para publicar.'
MENSAJE_PUBLICADA = 'Agenda aprobada y publicada correctamente.'


def problemas_de_articulos_programados(id_conferencia):
    """Artículos programados que ya no están habilitados o perdieron el aval."""
    presentaciones = (
        PresentacionAgenda.objects
        .filter(id_sesion__id_dia__id_conferencia_id=id_conferencia)
        .select_related('id_articulo')
    )
    return [
        f'«{p.id_articulo.titulo}» ya no está habilitado para presentarse.'
        for p in presentaciones
        if not p.id_articulo.habilitado
        or p.id_articulo.estado_articulo not in ESTADOS_CON_PROGRAMACION
    ]


@transaction.atomic
def publicar_agenda(id_conferencia):
    """Publica la agenda de la conferencia; devuelve los datos de la publicación."""
    conferencia = Conferencia.objects.select_for_update().get(pk=id_conferencia)
    if conferencia.agenda_publicada:
        raise AgendaPublicadaError(MENSAJE_YA_PUBLICADA)

    total = PresentacionAgenda.objects.filter(
        id_sesion__id_dia__id_conferencia_id=id_conferencia
    ).count()
    if total == 0:
        raise ValidationError({'agenda': [MENSAJE_SIN_PRESENTACIONES]})

    problemas = problemas_agenda(id_conferencia) + problemas_de_articulos_programados(
        id_conferencia
    )
    if problemas:
        raise ValidationError({'agenda': problemas})

    conferencia.agenda_publicada = True
    conferencia.fecha_publicacion_agenda = timezone.now()
    conferencia.save(update_fields=['agenda_publicada', 'fecha_publicacion_agenda'])
    return {
        'mensaje': MENSAJE_PUBLICADA,
        'agenda_publicada': True,
        'fecha_publicacion_agenda': conferencia.fecha_publicacion_agenda,
        'total_presentaciones': total,
    }


class PublicarAgendaView(APIView):
    """Aprueba y publica la agenda de una conferencia."""

    permission_classes = [IsAuthenticated, EsAdminOComite]

    def post(self, request, id_conferencia):
        get_object_or_404(Conferencia, id_conferencia=id_conferencia)
        try:
            resultado = publicar_agenda(id_conferencia)
        except AgendaPublicadaError as error:
            return Response({'error': str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(resultado, status=status.HTTP_200_OK)
