from django.urls import path

from .views import (
    ArticuloContextoView,
    ArticuloCrearView,
    ArticuloDetalleView,
    ArticuloFiltrosView,
    ArticuloVersionCrearView,
    ArticulosPropiosView,
    AsignarEvaluadoresView,
    IndicadoresDashboardAutorView,
)
from .programacion_articulo import ProgramacionArticuloView
from .servicio_indicadores import IndicadoresArticulosDashboardView
from .servicio_revision import IndicadoresRevisionDashboardView
from .seleccion_evaluadores import CandidatosEvaluadoresView
from .asignaciones_evaluador import MisAsignacionesView
from .decision_comite import DecisionComiteView, DecisionParaAutorView, NotificacionesDecisionView
from .aval_presentacion import AvalPresentacionView
from .consulta_avales_comite import AvalesComiteView
from .evaluaciones import AceptarEvaluacionView, EvaluacionesArticuloView
from .descarga_pdf_version import DescargarPdfVersionView
from .entrega_final import EntregaFinalView
from .ejecucion_recordatorios import EjecutarRecordatoriosView
from .articulos_disponibles_agenda import ArticulosDisponiblesAgendaView
from .revision_final import RevisionFinalView
from .deshabilitacion import DeshabilitarArticuloView

urlpatterns = [
    path('dashboard/articulos/', IndicadoresArticulosDashboardView.as_view(), name='dashboard-indicadores-articulos'),
    path('dashboard/revision/', IndicadoresRevisionDashboardView.as_view(), name='dashboard-indicadores-revision'),
    path('articulos/contexto/', ArticuloContextoView.as_view(), name='articulo-contexto'),
    path('articulos/filtros/', ArticuloFiltrosView.as_view(), name='articulo-filtros'),
    path('articulos/propios/', ArticulosPropiosView.as_view(), name='articulos-propios'),
    path('articulos/<int:pk>/', ArticuloDetalleView.as_view(), name='articulo-detalle'),
    path('articulos/', ArticuloCrearView.as_view(), name='articulo-crear'),
    path(
        'articulos/<int:pk>/versiones/',
        ArticuloVersionCrearView.as_view(),
        name='articulo-version-crear',
    ),
    path(
        'dashboard/autor/',
        IndicadoresDashboardAutorView.as_view(),
        name='dashboard-indicadores-autor',
    ),
    path(
        'articulos/<int:pk>/evaluadores/candidatos/',
        CandidatosEvaluadoresView.as_view(),
        name='articulo-candidatos-evaluadores',
    ),
    path(
        'articulos/<int:pk>/evaluadores/',
        AsignarEvaluadoresView.as_view(),
        name='articulo-asignar-evaluadores',
    ),
    path(
        'articulos/<int:pk>/evaluaciones/',
        EvaluacionesArticuloView.as_view(),
        name='articulo-evaluaciones',
    ),
    path(
        'articulos/<int:pk>/evaluaciones/aceptar/',
        AceptarEvaluacionView.as_view(),
        name='articulo-evaluaciones-aceptar',
    ),
    path('evaluador/asignaciones/', MisAsignacionesView.as_view(), name='evaluador-asignaciones'),
    path(
        'articulos/<int:pk>/decision-comite/',
        DecisionComiteView.as_view(),
        name='articulo-decision-comite',
    ),
    path(
        'articulos/<int:pk>/decision-comite/notificaciones/',
        NotificacionesDecisionView.as_view(),
        name='articulo-decision-notificaciones',
    ),
    path(
        'articulos/<int:pk>/decision/',
        DecisionParaAutorView.as_view(),
        name='articulo-decision-autor',
    ),

    path(
        'articulos/<int:pk>/versiones/<int:id_version>/pdf/',
        DescargarPdfVersionView.as_view(),
        name='articulo-version-pdf',
    ),
    path(
        'articulos/<int:pk>/aval/',
        AvalPresentacionView.as_view(),
        name='articulo-aval-presentacion',
    ),
    path(
        'articulos/<int:pk>/entrega-final/',
        EntregaFinalView.as_view(),
        name='articulo-entrega-final',
    ),
    path(
        'articulos/<int:pk>/avales/',
        AvalesComiteView.as_view(),
        name='articulo-avales-comite',
    ),
    path(
        'articulos/<int:pk>/revision-final/',
        RevisionFinalView.as_view(),
        name='articulo-revision-final',
    ),
    path(
        'articulos/<int:pk>/deshabilitar/',
        DeshabilitarArticuloView.as_view(),
        name='articulo-deshabilitar',
    ),
    path(
        'articulos/<int:pk>/programacion/',
        ProgramacionArticuloView.as_view(),
        name='articulo-programacion',
    ),
    path(
        'recordatorios/ejecutar/',
        EjecutarRecordatoriosView.as_view(),
        name='recordatorios-ejecutar',
    ),
    path(
        'conferencias/<int:id_conferencia>/articulos-disponibles-agenda/',
        ArticulosDisponiblesAgendaView.as_view(),
        name='articulos-disponibles-agenda',
    ),
]
