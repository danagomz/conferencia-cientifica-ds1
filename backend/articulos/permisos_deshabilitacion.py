"""Permisos para deshabilitar artículos (HU-013).

Versión inicial de SDGC-166: sesión iniciada con rol de comité científico. SDGC-168 la completa
con la regla de miembro autorizado.
"""
from rest_framework.permissions import BasePermission

from usuarios.roles import COMITE, nombres_de_roles

MENSAJE_SOLO_COMITE = 'Solo un miembro del comité científico puede deshabilitar artículos.'


class PuedeDeshabilitarArticulo(BasePermission):
    message = MENSAJE_SOLO_COMITE

    def has_permission(self, request, view):
        usuario = request.user
        if not usuario or not usuario.is_authenticated or not usuario.is_active:
            return False
        return COMITE in nombres_de_roles(usuario)


def validar_puede_deshabilitar(request, articulo):
    """Reglas sobre el artículo concreto. SDGC-168 agrega aquí las restricciones adicionales."""
    return None
