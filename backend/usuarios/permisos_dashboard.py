"""SDGC-347 (HU-026): quién puede consultar el dashboard administrativo.

Solo el administrador y el comité científico (CA-189, CA-190, CA-195):
- la cuenta está activa y tiene el rol ADMIN o COMITE;
- si el frontend envía el rol activo (cabecera X-Rol-Activo), ese rol debe pertenecer a la cuenta y
  ser ADMIN o COMITE: una cuenta con rol de administrador y de autor que trabaja como autor no
  accede al dashboard (CA-196);
- sin cabecera se usan todos los roles de la cuenta (compatibilidad con clientes antiguos).

La clase `PuedeConsultarDashboardAdministrativo` se reutiliza en los demás servicios del dashboard
(indicadores de artículos, HU-028, y del proceso de revisión, HU-029).
"""
from rest_framework.permissions import BasePermission

from .permisos_consulta import rol_activo_solicitado
from .roles import ADMIN, COMITE, nombres_de_roles

ROLES_CON_DASHBOARD = {ADMIN, COMITE}
MENSAJE_SIN_ACCESO = (
    'Solo el administrador o el comité científico pueden consultar este dashboard.'
)


def puede_consultar_dashboard_administrativo(request):
    """True si la cuenta está activa y actúa como administrador o comité científico."""
    usuario = request.user
    if not usuario or not usuario.is_authenticated or not usuario.is_active:
        return False
    activo = rol_activo_solicitado(request)
    if usuario.is_superuser and (activo is None or activo in ROLES_CON_DASHBOARD):
        return True
    roles_cuenta = nombres_de_roles(usuario)
    roles_efectivos = {activo} & roles_cuenta if activo else roles_cuenta
    return bool(roles_efectivos & ROLES_CON_DASHBOARD)


class PuedeConsultarDashboardAdministrativo(BasePermission):
    message = MENSAJE_SIN_ACCESO

    def has_permission(self, request, view):
        return puede_consultar_dashboard_administrativo(request)
