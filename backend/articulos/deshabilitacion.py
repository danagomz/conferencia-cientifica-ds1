"""SDGC-166 (HU-013): cambio irreversible del estado del artículo a DESHABILITADO.

/api/articulos/<id>/deshabilitar/
- GET:  lo que la pantalla de confirmación necesita: la advertencia de irreversibilidad y si el
        artículo todavía se puede deshabilitar. No cambia nada.
- POST: deshabilita el artículo. Exige `confirmar: true` (CA-087); sin él responde 400 con la
        advertencia y no cambia nada.

Al deshabilitar se guarda `habilitado=False`, `estado_articulo=DESHABILITADO`, la fecha y el
usuario que lo hizo. No se borra ni se modifica ninguna versión, evaluación, aval ni autor
(CA-089). No existe ninguna operación que lo reactive (CA-090A): un artículo ya deshabilitado
responde 409 y solo se puede consultar con los datos que ya tiene.

Quién puede hacerlo lo define `articulos.permisos_deshabilitacion` (SDGC-168). La exclusión de
artículos deshabilitados de listados, agenda e indicadores es de SDGC-171.

Validaciones del POST, en este orden: permisos (403), artículo existente (404), todavía
habilitado (409), confirmación (400).
"""
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Articulo
from .permisos_deshabilitacion import PuedeDeshabilitarArticulo, validar_puede_deshabilitar

ESTADO_DESHABILITADO = 'DESHABILITADO'

ADVERTENCIA_IRREVERSIBLE = (
    'La deshabilitación no se puede revertir. El artículo dejará de aparecer en los listados, '
    'la agenda y los indicadores, pero su información, versiones y evaluaciones se conservan.'
)
MENSAJE_YA_DESHABILITADO = 'El artículo ya está deshabilitado y no se puede reactivar.'
MENSAJE_FALTA_CONFIRMACION = (
    'Debes confirmar la operación. La deshabilitación no se puede revertir.'
)
MENSAJE_DESHABILITADO = 'Artículo deshabilitado correctamente.'


class ArticuloYaDeshabilitado(APIException):
    """El artículo ya estaba deshabilitado (HTTP 409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = MENSAJE_YA_DESHABILITADO
    default_code = 'articulo_ya_deshabilitado'


def validar_habilitado(articulo):
    """Lanza ArticuloYaDeshabilitado (409) si el artículo ya está deshabilitado."""
    if not articulo.habilitado:
        raise ArticuloYaDeshabilitado()


@transaction.atomic
def deshabilitar_articulo(id_articulo, usuario):
    """Deshabilita el artículo y lo devuelve. Es irreversible y no toca el historial."""
    articulo = Articulo.objects.select_for_update().get(pk=id_articulo)
    validar_habilitado(articulo)
    articulo.habilitado = False
    articulo.estado_articulo = ESTADO_DESHABILITADO
    articulo.fecha_deshabilitacion = timezone.now()
    articulo.id_usuario_deshabilita = usuario
    articulo.save(update_fields=[
        'habilitado', 'estado_articulo', 'fecha_deshabilitacion', 'id_usuario_deshabilita',
    ])
    return articulo


def _datos_articulo(articulo):
    return {
        'id_articulo': articulo.pk,
        'titulo': articulo.titulo,
        'estado_articulo': articulo.estado_articulo,
        'habilitado': articulo.habilitado,
        'fecha_deshabilitacion': articulo.fecha_deshabilitacion,
    }


class DeshabilitarArticuloView(APIView):
    permission_classes = [PuedeDeshabilitarArticulo]

    def _articulo(self, request, pk):
        articulo = get_object_or_404(Articulo, pk=pk)
        validar_puede_deshabilitar(request, articulo)
        return articulo

    def get(self, request, pk):
        articulo = self._articulo(request, pk)
        return Response({
            **_datos_articulo(articulo),
            'puede_deshabilitar': articulo.habilitado,
            'advertencia': ADVERTENCIA_IRREVERSIBLE if articulo.habilitado else None,
            'mensaje': None if articulo.habilitado else MENSAJE_YA_DESHABILITADO,
        })

    def post(self, request, pk):
        articulo = self._articulo(request, pk)
        validar_habilitado(articulo)
        if request.data.get('confirmar') is not True:
            raise ValidationError({
                'confirmar': [MENSAJE_FALTA_CONFIRMACION],
                'advertencia': ADVERTENCIA_IRREVERSIBLE,
            })
        articulo = deshabilitar_articulo(articulo.pk, request.user)
        return Response({'mensaje': MENSAJE_DESHABILITADO, 'articulo': _datos_articulo(articulo)})
