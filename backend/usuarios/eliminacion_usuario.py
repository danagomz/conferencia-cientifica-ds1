"""SDGC-92 (HU-005): eliminación o desactivación de usuarios preservando el historial.

DELETE /api/usuarios/<id>/            ejecuta la operación (administrador o comité autorizado)
GET    /api/usuarios/<id>/eliminacion/ indica qué pasaría, para la pantalla de confirmación

Reglas (en el orden en que se revisan):
1. Permisos y administrador único (SDGC-411) -> 403 o 409 UNICO_ADMINISTRADOR.
2. Evaluaciones pendientes (SDGC-93) -> 409 EVALUACIONES_PENDIENTES hasta reasignarlas.
3. Con historial (jurado, artículos, avales, decisiones...) la cuenta se DESACTIVA: queda
   `is_active=False`, no puede iniciar sesión ni aparece en los listados, y todos sus registros
   se conservan. Sin historial la cuenta se ELIMINA físicamente.
La confirmación (CA-029, CA-031) la pide la pantalla antes de llamar al DELETE.
"""
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .bloqueos_eliminacion import (
    debe_desactivarse, historial_del_usuario, validar_sin_evaluaciones_pendientes,
)
from .permisos_consulta import usuarios_visibles
from .permisos_eliminacion import (
    EliminacionBloqueada, PuedeEliminarUsuario, validar_permiso_eliminacion,
)

ACCION_ELIMINADO = 'ELIMINADO'
ACCION_DESACTIVADO = 'DESACTIVADO'
ACCION_ELIMINAR = 'ELIMINAR'
ACCION_DESACTIVAR = 'DESACTIVAR'

MENSAJE_ELIMINADO = 'La cuenta fue eliminada correctamente.'
MENSAJE_DESACTIVADO = (
    'La cuenta fue desactivada. Se conserva su historial y ya no puede iniciar sesión.'
)
MENSAJE_PREVISTO_ELIMINAR = 'La cuenta no tiene historial y se eliminará definitivamente.'
MENSAJE_PREVISTO_DESACTIVAR = (
    'La cuenta tiene historial, por eso se desactivará en lugar de eliminarse. '
    'Sus registros se conservan.'
)


def accion_prevista(objetivo):
    """ELIMINAR si la cuenta no tiene historial; DESACTIVAR si lo tiene."""
    return ACCION_DESACTIVAR if debe_desactivarse(objetivo) else ACCION_ELIMINAR


def validar_eliminacion(request, objetivo):
    """Todas las reglas previas. Lanza PermissionDenied (403) o EliminacionBloqueada (409)."""
    validar_permiso_eliminacion(request, objetivo)
    validar_sin_evaluaciones_pendientes(objetivo)


@transaction.atomic
def ejecutar_eliminacion(request, id_usuario):
    """Elimina o desactiva la cuenta y devuelve (acción, usuario)."""
    objetivo = User.objects.select_for_update().get(pk=id_usuario)
    # Se revisa de nuevo dentro de la transacción por si algo cambió desde la consulta.
    validar_eliminacion(request, objetivo)

    if debe_desactivarse(objetivo):
        return _desactivar(objetivo)

    try:
        with transaction.atomic():
            objetivo.delete()
    except ProtectedError:
        # Una relación protegida que no estaba en la lista de historial: se conserva la cuenta.
        return _desactivar(objetivo)
    return ACCION_ELIMINADO, None


def _desactivar(objetivo):
    objetivo.is_active = False
    objetivo.save(update_fields=['is_active'])
    return ACCION_DESACTIVADO, objetivo


class UsuarioEliminacionView(APIView):
    """GET /api/usuarios/<id>/eliminacion/ — qué ocurriría al eliminar (no cambia nada)."""

    permission_classes = [PuedeEliminarUsuario]

    def get(self, request, pk):
        objetivo = get_object_or_404(usuarios_visibles(request), pk=pk)
        respuesta = {
            'id_usuario': objetivo.pk,
            'nombre': objetivo.get_full_name(),
            'email': objetivo.email,
        }
        try:
            validar_eliminacion(request, objetivo)
        except EliminacionBloqueada as bloqueo:
            return Response({
                **respuesta, 'puede_continuar': False, 'accion_prevista': None,
                'mensaje': bloqueo.detail['mensaje'], 'bloqueo': bloqueo.detail,
            })
        accion = accion_prevista(objetivo)
        return Response({
            **respuesta, 'puede_continuar': True, 'accion_prevista': accion,
            'historial': historial_del_usuario(objetivo),
            'mensaje': (
                MENSAJE_PREVISTO_DESACTIVAR if accion == ACCION_DESACTIVAR
                else MENSAJE_PREVISTO_ELIMINAR
            ),
        })


def eliminar_usuario(request, pk, vista):
    """Cuerpo del DELETE de UsuarioDetalleView."""
    objetivo = vista.obtener_usuario_visible(request, pk)
    accion, _ = ejecutar_eliminacion(request, objetivo.pk)
    return Response(
        {
            'id_usuario': objetivo.pk, 'accion': accion,
            'mensaje': MENSAJE_ELIMINADO if accion == ACCION_ELIMINADO else MENSAJE_DESACTIVADO,
        },
        status=status.HTTP_200_OK,
    )
