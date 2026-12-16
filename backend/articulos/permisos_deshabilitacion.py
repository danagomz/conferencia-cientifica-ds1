"""SDGC-168 (HU-013): quién puede deshabilitar un artículo.

Solo un miembro autorizado del comité científico (CA-090B):
- tiene el rol COMITE y la cuenta está activa;
- si el frontend envía el rol activo (cabecera X-Rol-Activo), ese rol debe ser COMITE: una cuenta
  con rol de comité y de autor que trabaja como autor no puede deshabilitar;
- no es autor del artículo que quiere deshabilitar (evita que alguien retire su propio trabajo
  o el de otro sin imparcialidad), igual que en la revisión final.
El administrador, los autores y los evaluadores sin rol de comité reciben 403.
"""
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from usuarios.permisos_consulta import roles_efectivos
from usuarios.roles import COMITE, nombres_de_roles

from .revisor_final import es_autor_del_articulo

MENSAJE_SOLO_COMITE = 'Solo un miembro del comité científico puede deshabilitar artículos.'
MENSAJE_ES_AUTOR = 'No puedes deshabilitar un artículo del que eres autor.'


def es_comite_autorizado(request):
    """True si la cuenta está activa y actúa con el rol de comité científico."""
    usuario = request.user
    if not usuario or not usuario.is_authenticated or not usuario.is_active:
        return False
    if COMITE not in nombres_de_roles(usuario):
        return False
    return COMITE in roles_efectivos(request)


class PuedeDeshabilitarArticulo(BasePermission):
    message = MENSAJE_SOLO_COMITE

    def has_permission(self, request, view):
        return es_comite_autorizado(request)


def validar_puede_deshabilitar(request, articulo):
    """Lanza PermissionDenied (403) si el usuario no puede deshabilitar este artículo."""
    if not es_comite_autorizado(request):
        raise PermissionDenied(MENSAJE_SOLO_COMITE)
    if es_autor_del_articulo(articulo, request.user):
        raise PermissionDenied(MENSAJE_ES_AUTOR)
