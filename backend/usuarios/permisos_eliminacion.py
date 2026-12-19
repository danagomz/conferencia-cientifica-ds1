"""SDGC-411 (HU-005): permisos para eliminar usuarios y regla de administrador único.

- Solo el administrador y los miembros del comité científico eliminan cuentas (CA-033).
- El comité no elimina cuentas de administrador (misma regla que al crear y editar cuentas).
- Nadie elimina su propia cuenta desde esta operación.
- No se elimina al único administrador activo del sistema (CA-033C, restricción de la HU).
- Se respeta el rol activo (cabecera X-Rol-Activo), igual que en la consulta y edición de usuarios.
"""
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import BasePermission

from .permisos_consulta import PuedeConsultarUsuarios, rol_activo_solicitado, roles_efectivos
from .roles import ADMIN, COMITE, nombres_de_roles, roles_que_puede_asignar

MENSAJE_SIN_PERMISO = 'No tienes permiso para eliminar usuarios.'
MENSAJE_COMITE_NO_ELIMINA_ADMIN = 'El comité científico no puede eliminar cuentas de administrador.'
MENSAJE_CUENTA_PROPIA = 'No puedes eliminar tu propia cuenta.'
MENSAJE_UNICO_ADMINISTRADOR = 'No se puede eliminar al único administrador del sistema.'

CODIGO_UNICO_ADMINISTRADOR = 'UNICO_ADMINISTRADOR'


class EliminacionBloqueada(APIException):
    """La operación no puede continuar por una regla del sistema (HTTP 409).

    El cuerpo trae `codigo` (para que la pantalla elija el mensaje) y `mensaje`.
    """

    status_code = status.HTTP_409_CONFLICT
    default_detail = 'La eliminación está bloqueada.'
    default_code = 'eliminacion_bloqueada'

    def __init__(self, codigo, mensaje, **extra):
        super().__init__(mensaje)
        # El cuerpo se deja tal cual (números y listas incluidos) en lugar de convertirlo a texto.
        self.detail = {'codigo': codigo, 'mensaje': mensaje, **extra}


def puede_eliminar_usuarios(request):
    """True si el rol con el que se actúa permite eliminar usuarios."""
    usuario = request.user
    roles = roles_efectivos(request)
    if roles & {ADMIN, COMITE}:
        return True
    return usuario.is_superuser and rol_activo_solicitado(request) is None


def puede_gestionar_cuenta(request, objetivo):
    """True si quien actúa puede gestionar la cuenta `objetivo` (el comité no gestiona admins)."""
    roles = roles_efectivos(request)
    if ADMIN in roles:
        return True
    if COMITE in roles:
        gestionables = set(roles_que_puede_asignar(request.user)) | {COMITE}
        return not (nombres_de_roles(objetivo) - gestionables)
    return request.user.is_superuser and rol_activo_solicitado(request) is None


def es_unico_administrador(objetivo):
    """True si `objetivo` es administrador y no hay otro administrador activo."""
    if ADMIN not in nombres_de_roles(objetivo):
        return False
    otros = (
        User.objects
        .filter(is_active=True, roles_asignados__rol__nombre_rol=ADMIN)
        .exclude(pk=objetivo.pk)
        .distinct()
    )
    return not otros.exists()


def validar_permiso_eliminacion(request, objetivo):
    """Lanza PermissionDenied (403) o EliminacionBloqueada (409) si no se puede eliminar."""
    if not puede_eliminar_usuarios(request):
        raise PermissionDenied(MENSAJE_SIN_PERMISO)
    if not puede_gestionar_cuenta(request, objetivo):
        raise PermissionDenied(MENSAJE_COMITE_NO_ELIMINA_ADMIN)
    if objetivo.pk == request.user.pk:
        raise PermissionDenied(MENSAJE_CUENTA_PROPIA)
    if es_unico_administrador(objetivo):
        raise EliminacionBloqueada(CODIGO_UNICO_ADMINISTRADOR, MENSAJE_UNICO_ADMINISTRADOR)


class PuedeEliminarUsuario(BasePermission):
    """Vista: sesión iniciada, rol activo válido y rol con permiso para eliminar."""

    message = MENSAJE_SIN_PERMISO

    def has_permission(self, request, view):
        return (
            PuedeConsultarUsuarios().has_permission(request, view)
            and puede_eliminar_usuarios(request)
        )
