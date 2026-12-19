"""SDGC-336 (HU-026): datos de usuarios habilitados para los indicadores del dashboard.

`GET /api/dashboard/usuarios/` (administrador o comité, ver `permisos_dashboard`):

    {
      "id_conferencia": null | 3,
      "sin_datos": false,
      "usuarios": {
        "total_habilitados": 12,
        "desactivados": 1,
        "sin_rol": 0,
        "por_rol": [{"rol": "ADMIN", "nombre": "Administradores", "total": 1, "porcentaje": 8.33}, ...]
      },
      "participacion": null | {"autores": 4, "evaluadores": 3}
    }

- "Habilitado" es la misma regla del listado de usuarios: cuenta activa (`consultar_usuarios`). Los
  usuarios desactivados o eliminados no se cuentan, y se informa cuántos hay desactivados.
- Una cuenta con varios roles se cuenta en cada uno; por eso los porcentajes por rol (sobre el total
  de habilitados) pueden sumar más de 100.
- Con `?conferencia=<id>` se agrega la participación en esa conferencia: autores con artículos
  habilitados y evaluadores con asignaciones sobre artículos habilitados (cuentas activas).
- Sin usuarios habilitados `sin_datos` es true y todos los conteos son 0 (estado vacío, CA-198).
"""
from django.contrib.auth.models import User
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .permisos_dashboard import PuedeConsultarDashboardAdministrativo
from .queries import consultar_usuarios
from .roles import ADMIN, AUTOR, COMITE, ROLES_VALIDOS

NOMBRES_DE_ROLES = {
    ADMIN: 'Administradores',
    COMITE: 'Comité científico',
    AUTOR: 'Autores',
}


def _porcentaje(parte, total):
    return round(parte * 100 / total, 2) if total else 0


def usuarios_habilitados_por_rol():
    """{rol: cuentas habilitadas con ese rol}; incluye los tres roles aunque no tengan usuarios."""
    from .models import UsuarioRol

    filas = (
        UsuarioRol.objects
        .filter(usuario__is_active=True, rol__nombre_rol__in=ROLES_VALIDOS)
        .values('rol__nombre_rol')
        .annotate(total=Count('usuario', distinct=True))
    )
    conteos = {rol: 0 for rol in ROLES_VALIDOS}
    for fila in filas:
        conteos[fila['rol__nombre_rol']] = fila['total']
    return conteos


def participacion_en_conferencia(conferencia):
    """Autores y evaluadores (cuentas activas) con actividad en artículos habilitados."""
    from articulos.models import AsignacionEvaluador, AutorArticulo

    autores = (
        AutorArticulo.objects
        .filter(
            id_articulo__id_conferencia=conferencia,
            id_articulo__habilitado=True,
            id_usuario__is_active=True,
        )
        .values('id_usuario').distinct().count()
    )
    evaluadores = (
        AsignacionEvaluador.objects
        .filter(
            id_articulo__id_conferencia=conferencia,
            id_articulo__habilitado=True,
            id_evaluador__is_active=True,
        )
        .values('id_evaluador').distinct().count()
    )
    return {'autores': autores, 'evaluadores': evaluadores}


def indicadores_usuarios(conferencia=None):
    """Datos de usuarios habilitados para los indicadores del dashboard."""
    total = consultar_usuarios().count()
    conteos = usuarios_habilitados_por_rol()
    sin_rol = User.objects.filter(is_active=True, roles_asignados__isnull=True).count()
    return {
        'id_conferencia': conferencia.pk if conferencia else None,
        'sin_datos': total == 0,
        'usuarios': {
            'total_habilitados': total,
            'desactivados': User.objects.filter(is_active=False).count(),
            'sin_rol': sin_rol,
            'por_rol': [
                {
                    'rol': rol,
                    'nombre': NOMBRES_DE_ROLES[rol],
                    'total': conteos[rol],
                    'porcentaje': _porcentaje(conteos[rol], total),
                }
                for rol in ROLES_VALIDOS
            ],
        },
        'participacion': participacion_en_conferencia(conferencia) if conferencia else None,
    }


def _conferencia_solicitada(request):
    valor = request.query_params.get('conferencia')
    if valor in (None, ''):
        return None
    try:
        id_conferencia = int(valor)
    except (TypeError, ValueError):
        raise ValidationError({'conferencia': ['Debe ser el identificador numérico de la conferencia.']})
    from conferencias.models import Conferencia

    return get_object_or_404(Conferencia, pk=id_conferencia)


class IndicadoresUsuariosDashboardView(APIView):
    permission_classes = [PuedeConsultarDashboardAdministrativo]

    def get(self, request):
        return Response(indicadores_usuarios(_conferencia_solicitada(request)))
