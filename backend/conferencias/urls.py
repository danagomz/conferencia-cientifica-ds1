from django.urls import path

from .views import ConferenciaListCreateView, ConferenciaDetailView
from .views_lineas import LineaTematicaDetailView, LineaTematicaListCreateView
from .views_plazos import PlazoDetailView, PlazoListCreateView
from .configuracion_agenda import ConfiguracionAgendaView, RegenerarSesionesAgendaView
from .consultar_agenda import ConsultarAgendaView
from .consultar_agenda_publicada import ConsultarAgendaPublicadaView
from .generar_agenda import GenerarAgendaView
from .publicar_agenda import PublicarAgendaView
from .views_formato_transferencia import FormatoTransferenciaView
from .views_agenda import (
    ConsultarAgendaEdicionView,
    ActualizarPresentacionAgendaView,
)


urlpatterns = [
    path(
        'conferencias/',
        ConferenciaListCreateView.as_view(),
        name='conferencia-list-create'
    ),
    path(
        'conferencias/<int:id_conferencia>/',
        ConferenciaDetailView.as_view(),
        name='conferencia-detail'
    ),
    path(
        'conferencias/<int:id_conferencia>/lineas-tematicas/',
        LineaTematicaListCreateView.as_view(),
        name='linea-tematica-list-create'
    ),
    path(
        'conferencias/<int:id_conferencia>/lineas-tematicas/<int:id_linea>/',
        LineaTematicaDetailView.as_view(),
        name='linea-tematica-detail'
    ),
    path(
        'conferencias/<int:id_conferencia>/plazos/',
        PlazoListCreateView.as_view(),
        name='plazo-list-create'
    ),
    path(
        'conferencias/<int:id_conferencia>/plazos/<int:id_plazo>/',
        PlazoDetailView.as_view(),
        name='plazo-detail'
    ),
    path(
        'conferencias/<int:id_conferencia>/agenda/',
        ConsultarAgendaView.as_view(),
        name='consultar-agenda',
    ),
    path(
        'conferencias/<int:id_conferencia>/agenda-publicada/',
        ConsultarAgendaPublicadaView.as_view(),
        name='consultar-agenda-publicada',
    ),
    path(
        'conferencias/<int:id_conferencia>/configuracion-agenda/',
        ConfiguracionAgendaView.as_view(),
        name='configuracion-agenda',
    ),
    path(
        'conferencias/<int:id_conferencia>/configuracion-agenda/regenerar-sesiones/',
        RegenerarSesionesAgendaView.as_view(),
        name='regenerar-sesiones-agenda',
    ),
    path(
        'conferencias/<int:id_conferencia>/generar-agenda/',
        GenerarAgendaView.as_view(),
        name='generar-agenda',
    ),
    path(
        'conferencias/<int:id_conferencia>/publicar-agenda/',
        PublicarAgendaView.as_view(),
        name='publicar-agenda',
    ),
    path(
        'conferencias/<int:id_conferencia>/formato-transferencia/',
        FormatoTransferenciaView.as_view(),
        name='formato-transferencia'
    ),
    path(
        'conferencias/<int:id_conferencia>/agenda/edicion/',
        ConsultarAgendaEdicionView.as_view(),
        name='consultar-agenda-edicion',
    ),
    path(
        'conferencias/<int:id_conferencia>/agenda/presentaciones/<int:id_presentacion>/',
        ActualizarPresentacionAgendaView.as_view(),
        name='actualizar-presentacion-agenda',
    ),
]
