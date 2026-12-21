"""SDGC-355 (HU-027): acceso exclusivo al dashboard del autor."""

from rest_framework.permissions import BasePermission

from .permisos_consulta import rol_activo_solicitado
from .roles import AUTOR, nombres_de_roles


MENSAJE_SIN_ACCESO = (
    'Solo las cuentas activas que actúan con el rol AUTOR '
    'pueden consultar este dashboard.'
)


def puede_consultar_dashboard_autor(request):
    """Comprueba que la cuenta activa actúe expresamente como autor."""
    usuario = request.user

    if not usuario or not usuario.is_authenticated or not usuario.is_active:
        return False

    rol_activo = rol_activo_solicitado(request)

    if rol_activo != AUTOR:
        return False

    return AUTOR in nombres_de_roles(usuario)


class PuedeConsultarDashboardAutor(BasePermission):
    message = MENSAJE_SIN_ACCESO

    def has_permission(self, request, view):
        return puede_consultar_dashboard_autor(request)
