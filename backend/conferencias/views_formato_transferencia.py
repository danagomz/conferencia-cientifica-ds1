
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from storage3.utils import StorageException

from articulos.storage import (
    URL_FIRMADA_EXPIRACION_SEGUNDOS,
    crear_url_firmada_pdf,
    subir_pdf_formato_transferencia,
)
from articulos.validacion_pdf import validar_archivo_pdf

from .models import Conferencia
from .permissions import EsAdminOComiteOLecturaAutenticada


MENSAJE_CONFERENCIA_NO_DISPONIBLE = (
    'La conferencia no existe.'
)
MENSAJE_FORMATO_NO_DISPONIBLE = (
    'Esta conferencia todavía no tiene un formato de transferencia disponible.'
)
MENSAJE_ERROR_STORAGE = (
    'No fue posible procesar el formato de transferencia. Inténtelo nuevamente.'
)


class FormatoTransferenciaView(APIView):
    """
    GET: descarga el formato oficial de la conferencia.
    POST: carga o actualiza el formato oficial (solo ADMIN o COMITE).
    """

    permission_classes = [EsAdminOComiteOLecturaAutenticada]
    parser_classes = [MultiPartParser]

    def get_conferencia(self, id_conferencia):
        conferencia = Conferencia.objects.filter(
            id_conferencia=id_conferencia
        ).first()

        if conferencia is None:
            raise NotFound(MENSAJE_CONFERENCIA_NO_DISPONIBLE)

        return conferencia

    def get(self, request, id_conferencia):
        conferencia = self.get_conferencia(id_conferencia)

        if not conferencia.formato_transferencia_path:
            raise NotFound(MENSAJE_FORMATO_NO_DISPONIBLE)

        try:
            url = crear_url_firmada_pdf(
                conferencia.formato_transferencia_path,
                URL_FIRMADA_EXPIRACION_SEGUNDOS,
            )
        except (StorageException, RuntimeError):
            return Response(
                {'mensaje': MENSAJE_ERROR_STORAGE},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response({
            'url': url,
            'nombre_archivo': 'formato-transferencia.pdf',
            'expira_en_segundos': URL_FIRMADA_EXPIRACION_SEGUNDOS,
        })

    def post(self, request, id_conferencia):
        conferencia = self.get_conferencia(id_conferencia)

        archivo = validar_archivo_pdf(
            request.FILES.get('archivo')
        )

        try:
            ruta = subir_pdf_formato_transferencia(
                conferencia.id_conferencia,
                archivo.read(),
            )
        except (StorageException, RuntimeError):
            return Response(
                {'mensaje': MENSAJE_ERROR_STORAGE},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        conferencia.formato_transferencia_path = ruta
        conferencia.save(update_fields=['formato_transferencia_path'])

        return Response(
            {
                'mensaje': 'El formato de transferencia fue cargado correctamente.',
                'nombre_archivo': archivo.name,
            },
            status=status.HTTP_201_CREATED,
        )
