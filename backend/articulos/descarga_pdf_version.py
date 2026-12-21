"""Entrega una URL temporal del PDF a los evaluadores asignados al artículo."""
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from storage3.utils import StorageException

from .models import Articulo, AsignacionEvaluador, VersionArticulo
from .storage import (
    URL_FIRMADA_EXPIRACION_SEGUNDOS,
    crear_url_firmada_pdf,
)

MENSAJE_ARTICULO_NO_DISPONIBLE = (
    'El artículo no existe o no está disponible.'
)
MENSAJE_VERSION_NO_DISPONIBLE = (
    'La versión no existe o no pertenece a este artículo.'
)
MENSAJE_NO_ASIGNADO = (
    'Solo los evaluadores asignados a este artículo pueden consultar sus versiones.'
)
MENSAJE_ERROR_PDF = (
    'No fue posible preparar la descarga del PDF. Inténtelo nuevamente.'
)


class DescargarPdfVersionView(APIView):
    """GET /api/articulos/<id>/versiones/<id_version>/pdf/."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, id_version):
        articulo = Articulo.objects.filter(
            pk=pk,
            habilitado=True,
        ).first()

        if articulo is None:
            raise NotFound(MENSAJE_ARTICULO_NO_DISPONIBLE)

        version = VersionArticulo.objects.filter(
            pk=id_version,
            id_articulo=articulo,
        ).first()

        if version is None:
            raise NotFound(MENSAJE_VERSION_NO_DISPONIBLE)

        asignado = AsignacionEvaluador.objects.filter(
            id_articulo=articulo,
            id_evaluador=request.user,
        ).exists()

        if not asignado:
            raise PermissionDenied(MENSAJE_NO_ASIGNADO)

        try:
            url = crear_url_firmada_pdf(
                version.archivo_pdf_path,
                URL_FIRMADA_EXPIRACION_SEGUNDOS,
            )
        except (StorageException, RuntimeError):
            # RuntimeError: Supabase sin configurar en el servidor (variables de entorno).
            return Response(
                {'mensaje': MENSAJE_ERROR_PDF},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response({
            'url': url,
            'nombre_archivo': version.nombre_archivo,
            'expira_en_segundos': URL_FIRMADA_EXPIRACION_SEGUNDOS,
        })