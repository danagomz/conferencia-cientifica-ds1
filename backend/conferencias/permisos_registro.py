"""SDGC-405 (HU-034): quién puede registrar una conferencia, según el rol activo.

El frontend envía el rol con el que trabaja la persona en la cabecera X-Rol-Activo. Para registrar
una conferencia ese rol es obligatorio y debe cumplir tres condiciones:
- ser ADMIN o COMITE;
- pertenecer a la cuenta autenticada (un superusuario puede actuar como ADMIN o COMITE);
- la cuenta debe estar activa.

Una cuenta con varios roles (por ejemplo ADMIN y AUTOR) que trabaja como AUTOR no puede registrar,
aunque también tenga ADMIN. Sin cabecera, con un rol desconocido o con un rol ajeno, se responde 403.
La consulta (GET) sigue abierta a cualquier usuario con sesión.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated

from usuarios.permisos_consulta import rol_activo_solicitado
from usuarios.roles import ADMIN, COMITE, nombres_de_roles

ROLES_QUE_REGISTRAN = {ADMIN, COMITE}
MENSAJE_SIN_ACCESO = (
    'Solo el administrador o el comité científico pueden registrar conferencias. '
    'Indica un rol activo válido en la cabecera X-Rol-Activo.'
)


def puede_registrar_conferencia(request):
    """True si la cuenta está activa y actúa como administrador o comité con un rol propio."""
    usuario = request.user
    if not usuario or not usuario.is_authenticated or not usuario.is_active:
        return False
    activo = rol_activo_solicitado(request)
    if activo not in ROLES_QUE_REGISTRAN:
        return False
    if usuario.is_superuser:
        return True
    return activo in nombres_de_roles(usuario)


class PuedeRegistrarConferencia(BasePermission):
    """Consulta para cualquier sesión; registro solo con rol activo ADMIN o COMITE de la cuenta."""

    message = MENSAJE_SIN_ACCESO

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return IsAuthenticated().has_permission(request, view)
        return puede_registrar_conferencia(request)
