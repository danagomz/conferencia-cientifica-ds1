
"""SDGC-316 (HU-024): consulta de la agenda general publicada.

GET /api/conferencias/<id_conferencia>/agenda-publicada/

Permite consultar la agenda publicada a cualquier usuario autenticado.
No expone información interna de evaluación ni artículos que no estén
habilitados o que hayan perdido el aval para presentación.
"""
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.estados_programacion import ESTADOS_CON_PROGRAMACION
from articulos.models import AutorArticulo

from .models import (
    Conferencia,
    DiaAgenda,
    DescansoAgenda,
    PresentacionAgenda,
    SesionAgenda,
)


def formato_hora(hora):
    """Devuelve la hora en formato HH:MM."""
    return hora.strftime('%H:%M') if hora else None


def consultar_agenda_publicada(id_conferencia):
    """Construye la agenda general sin información privada."""

    conferencia = get_object_or_404(
        Conferencia,
        id_conferencia=id_conferencia,
    )

    respuesta = {
        'id_conferencia': conferencia.id_conferencia,
        'nombre': conferencia.nombre,
        'edicion': conferencia.edicion,
        'estado': 'PUBLICADA' if conferencia.agenda_publicada else 'NO_PUBLICADA',
        'agenda_publicada': conferencia.agenda_publicada,
        'fecha_publicacion_agenda': conferencia.fecha_publicacion_agenda,
        'dias': [],
    }

    if not conferencia.agenda_publicada:
        respuesta['mensaje'] = 'La conferencia aún no tiene una agenda publicada.'
        return respuesta

    presentaciones = (
        PresentacionAgenda.objects
        .filter(
            id_articulo__habilitado=True,
            id_articulo__estado_articulo__in=ESTADOS_CON_PROGRAMACION,
        )
        .select_related('id_articulo')
        .prefetch_related(
            Prefetch(
                'id_articulo__autores',
                queryset=AutorArticulo.objects.order_by('orden_autoria'),
                to_attr='autores_agenda',
            )
        )
        .order_by('orden', 'hora_inicio', 'id_presentacion')
    )

    sesiones = (
        SesionAgenda.objects
        .select_related('id_sala', 'id_linea')
        .prefetch_related(
            Prefetch(
                'presentaciones',
                queryset=presentaciones,
                to_attr='presentaciones_visibles',
            )
        )
        .order_by('hora_inicio', 'id_sala_id', 'id_sesion')
    )

    dias = (
        DiaAgenda.objects
        .filter(id_conferencia=conferencia)
        .prefetch_related(
            Prefetch('sesiones', queryset=sesiones),
            Prefetch(
                'descansos',
                queryset=DescansoAgenda.objects.order_by('hora_inicio'),
            ),
        )
        .order_by('orden')
    )

    for dia in dias:
        sesiones_data = []

        for sesion in dia.sesiones.all():
            presentaciones_data = []

            for presentacion in sesion.presentaciones_visibles:
                articulo = presentacion.id_articulo

                autores = [
                    {
                        'nombre': f'{autor.nombres} {autor.apellidos}'.strip()
                    }
                    for autor in articulo.autores_agenda
                ]

                presentaciones_data.append({
                    'id_presentacion': presentacion.id_presentacion,
                    'orden': presentacion.orden,
                    'hora_inicio': formato_hora(presentacion.hora_inicio),
                    'hora_fin': formato_hora(presentacion.hora_fin),
                    'articulo': {
                        'id_articulo': articulo.id_articulo,
                        'titulo': articulo.titulo,
                        'autores': autores,
                    },
                })

            sesiones_data.append({
                'id_sesion': sesion.id_sesion,
                'hora_inicio': formato_hora(sesion.hora_inicio),
                'hora_fin': formato_hora(sesion.hora_fin),
                'sala': {
                    'id_sala': sesion.id_sala.id_sala,
                    'nombre': sesion.id_sala.nombre,
                },
                'linea_tematica': {
                    'id_linea': sesion.id_linea.id_linea,
                    'nombre': sesion.id_linea.nombre,
                },
                'presentaciones': presentaciones_data,
            })

        descansos_data = [
            {
                'id_descanso': descanso.id_descanso,
                'nombre': descanso.nombre,
                'hora_inicio': formato_hora(descanso.hora_inicio),
                'hora_fin': formato_hora(descanso.hora_fin),
            }
            for descanso in dia.descansos.all()
        ]

        respuesta['dias'].append({
            'id_dia': dia.id_dia,
            'fecha': dia.fecha,
            'orden': dia.orden,
            'descansos': descansos_data,
            'sesiones': sesiones_data,
        })

    return respuesta


class ConsultarAgendaPublicadaView(APIView):
    """Consulta la agenda general de una conferencia."""

    permission_classes = [IsAuthenticated]

    def get(self, request, id_conferencia):
        resultado = consultar_agenda_publicada(id_conferencia)
        return Response(resultado)
