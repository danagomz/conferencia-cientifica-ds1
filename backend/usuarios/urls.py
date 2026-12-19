
from django.urls import path

from .eliminacion_usuario import UsuarioEliminacionView
from .indicadores_usuarios import IndicadoresUsuariosDashboardView
from .registro_autor import RegistroAutorView
from .views import (
    UsuarioCrearView,
    UsuarioDetalleView,
    UsuarioFiltrosView,
)


urlpatterns = [
    path(
        'dashboard/usuarios/',
        IndicadoresUsuariosDashboardView.as_view(),
        name='dashboard-indicadores-usuarios',
    ),

    path(
        'usuarios/filtros/',
        UsuarioFiltrosView.as_view(),
        name='usuario-filtros',
    ),

    path(
        'usuarios/<int:pk>/',
        UsuarioDetalleView.as_view(),
        name='usuario-detalle',
    ),

    path(
        'usuarios/<int:pk>/eliminacion/',
        UsuarioEliminacionView.as_view(),
        name='usuario-eliminacion',
    ),

    path(
        'usuarios/',
        UsuarioCrearView.as_view(),
        name='usuario-crear',
    ),

    path(
        'auth/registro-autor/',
        RegistroAutorView.as_view(),
        name='registro-autor',
    ),
]
