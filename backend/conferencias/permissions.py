from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated

from usuarios.permissions import EsAdminOComite
from usuarios.roles import COMITE, nombres_de_roles


class EsAdminOComiteOLecturaAutenticada(BasePermission):
    """Cualquier usuario con sesión puede consultar; solo ADMIN o COMITE pueden modificar."""

    message = 'Solo el administrador o el comité científico pueden modificar esta configuración.'

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return IsAuthenticated().has_permission(request, view)
        return EsAdminOComite().has_permission(request, view)

class EsMiembroComiteActivo(BasePermission):
    """Solo miembros activos del comité científico pueden acceder."""

    message = 'Solo los miembros activos del comité científico pueden consultar esta agenda.'

    def has_permission(self, request, view):
        usuario = request.user

        if not usuario or not usuario.is_authenticated or not usuario.is_active:
            return False

        return COMITE in nombres_de_roles(usuario)
