"""SDGC-312 (HU-022): consulta de la propuesta de agenda completa.

GET /api/conferencias/<id_conferencia>/agenda/  (administrador o comité científico)

Devuelve la agenda tal como está guardada (propuesta o publicada), para que el comité la revise:
días con sus descansos y sesiones (sala, línea temática, tipo de presentación y horario),
presentaciones ordenadas con su artículo y autores, los artículos con aval que quedaron sin
ubicar y los problemas que detecta SDGC-306. Esta consulta no modifica nada.
"""
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.models import AutorArticulo
from articulos.queries import consultar_articulos
from usuarios.permissions import EsAdminOComite

from .models import Conferencia, DiaAgenda, PresentacionAgenda
from .validaciones_agenda import problemas_agenda

MOTIVO_PENDIENTE = 'No tiene un espacio asignado en la agenda.'


def _hora(valor):
    return valor.strftime('%H:%M')


def _autores(articulo):
    return [
        {
            'nombre': f'{autor.nombres} {autor.apellidos}'.strip(),
            'email': autor.email,
            'institucion': autor.institucion,
        }
        for autor in articulo.autores.all()
    ]


def _presentacion(presentacion):
    articulo = presentacion.id_articulo
    return {
        'id_presentacion': presentacion.id_presentacion,
        'orden': presentacion.orden,
        'hora_inicio': _hora(presentacion.hora_inicio),
        'hora_fin': _hora(presentacion.hora_fin),
        'articulo': {
            'id': articulo.id_articulo,
            'titulo': articulo.titulo,
            'autores': _autores(articulo),
        },
    }


def _sesion(sesion, presentaciones):
    return {
        'id_sesion': sesion.id_sesion,
        'hora_inicio': _hora(sesion.hora_inicio),
        'hora_fin': _hora(sesion.hora_fin),
        'sala': {'id': sesion.id_sala_id, 'nombre': sesion.id_sala.nombre},
        'linea_tematica': {'id': sesion.id_linea_id, 'nombre': sesion.id_linea.nombre},
        'tipo_presentacion': {
            'id': sesion.id_tipo_presentacion_id,
            'nombre': sesion.id_tipo_presentacion.nombre,
            'duracion_minutos': sesion.id_tipo_presentacion.duracion_minutos,
        },
        'presentaciones': [_presentacion(p) for p in presentaciones],
    }


def armar_agenda(conferencia):
    """Agenda guardada de la conferencia, lista para serializar."""
    id_conferencia = conferencia.pk

    autores = AutorArticulo.objects.order_by('orden_autoria')
    presentaciones = (
        PresentacionAgenda.objects
        .filter(
            id_sesion__id_dia__id_conferencia_id=id_conferencia,
            id_articulo__habilitado=True,
        )
        .select_related('id_articulo')
        .prefetch_related(
            Prefetch('id_articulo__autores', queryset=autores)
        )
        .order_by('orden', 'hora_inicio', 'id_presentacion')
    )
    por_sesion = {}
    ids_programados = set()
    for presentacion in presentaciones:
        por_sesion.setdefault(presentacion.id_sesion_id, []).append(presentacion)
        ids_programados.add(presentacion.id_articulo_id)

    dias = (
        DiaAgenda.objects
        .filter(id_conferencia_id=id_conferencia)
        .prefetch_related('descansos', 'sesiones__id_sala', 'sesiones__id_linea',
                          'sesiones__id_tipo_presentacion')
        .order_by('orden')
    )
    resultado_dias = []
    for dia in dias:
        sesiones = sorted(
            dia.sesiones.all(), key=lambda s: (s.hora_inicio, s.id_sala_id, s.id_sesion),
        )
        resultado_dias.append({
            'id_dia': dia.id_dia,
            'fecha': dia.fecha.isoformat(),
            'orden': dia.orden,
            'descansos': [
                {
                    'id_descanso': descanso.id_descanso,
                    'nombre': descanso.nombre,
                    'hora_inicio': _hora(descanso.hora_inicio),
                    'hora_fin': _hora(descanso.hora_fin),
                }
                for descanso in sorted(dia.descansos.all(), key=lambda d: d.hora_inicio)
            ],
            'sesiones': [_sesion(s, por_sesion.get(s.id_sesion, [])) for s in sesiones],
        })

    pendientes = [
        {'id': articulo.id_articulo, 'titulo': articulo.titulo, 'motivo': MOTIVO_PENDIENTE}
        for articulo in consultar_articulos()
        .filter(id_conferencia_id=id_conferencia, estado_articulo=ESTADO_CON_AVAL_PRESENTACION)
        .exclude(id_articulo__in=ids_programados)
        .order_by('id_articulo')
    ]
    problemas = problemas_agenda(id_conferencia)

    return {
        'id_conferencia': id_conferencia,
        'agenda_publicada': conferencia.agenda_publicada,
        'fecha_publicacion_agenda': conferencia.fecha_publicacion_agenda,
        'total_presentaciones': len(ids_programados),
        'total_pendientes': len(pendientes),
        'dias': resultado_dias,
        'articulos_pendientes': pendientes,
        'problemas': problemas,
        'lista_para_publicar': bool(ids_programados) and not problemas
        and not conferencia.agenda_publicada,
    }


class ConsultarAgendaView(APIView):
    """Consulta de la agenda guardada de una conferencia."""

    permission_classes = [IsAuthenticated, EsAdminOComite]

    def get(self, request, id_conferencia):
        conferencia = get_object_or_404(Conferencia, id_conferencia=id_conferencia)
        return Response(armar_agenda(conferencia))
