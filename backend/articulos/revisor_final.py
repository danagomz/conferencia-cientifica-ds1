"""SDGC-265 (HU-021): validar que el usuario sea un miembro del comité autorizado como revisor final.

La revisión final de la versión entregada la hace un solo miembro del comité científico; no se
exigen los tres evaluadores originales. Regla de autorización (fácil de cambiar en esta pieza):
- el usuario está activo,
- tiene el rol COMITE,
- no es autor del artículo (evita que alguien avale su propio trabajo).

Esta pieza solo comprueba quién es el usuario; no registra ningún aval ni cambia el estado.
"""
from rest_framework.exceptions import PermissionDenied

from usuarios.roles import COMITE, nombres_de_roles

from .models import AutorArticulo

MENSAJE_NO_ES_COMITE = (
    'Solo un miembro del comité científico puede realizar la revisión final del artículo.'
)
MENSAJE_ES_AUTOR = 'No puede realizar la revisión final de un artículo del que es autor.'


def es_autor_del_articulo(articulo, usuario):
    return AutorArticulo.objects.filter(id_articulo=articulo, id_usuario=usuario).exists()


def es_revisor_final_autorizado(articulo, usuario):
    """True si el usuario puede hacer la revisión final del artículo."""
    if usuario is None or not usuario.is_authenticated or not usuario.is_active:
        return False
    if COMITE not in nombres_de_roles(usuario):
        return False
    return not es_autor_del_articulo(articulo, usuario)


def validar_revisor_final(articulo, usuario):
    """Lanza PermissionDenied (403) si el usuario no es revisor final autorizado."""
    if usuario is None or not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied(MENSAJE_NO_ES_COMITE)
    if COMITE not in nombres_de_roles(usuario):
        raise PermissionDenied(MENSAJE_NO_ES_COMITE)
    if es_autor_del_articulo(articulo, usuario):
        raise PermissionDenied(MENSAJE_ES_AUTOR)
