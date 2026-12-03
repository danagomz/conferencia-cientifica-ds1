"""SDGC-212 (HU-016, CA-106): lo que el frontend necesita para la pantalla del evaluador.

- GET /api/evaluador/asignaciones/?estado=ASIGNADA|ACEPTADA
  Lista las asignaciones del evaluador autenticado (solo las suyas). Cada una trae el artículo,
  la versión a evaluar (la más reciente), el plazo de evaluación y si ya registró su evaluación
  de esa versión. No incluye evaluaciones de otros jurados.
- GET /api/articulos/<id>/versiones/<id_version>/pdf/
  Entrega una URL temporal firmada para abrir el PDF de la versión en otra pestaña. Solo la
  recibe el evaluador asignado al artículo.
"""
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from storage3.utils import StorageException

from .evaluaciones import MENSAJE_NO_ASIGNADO, asignacion_del_evaluador
from .models import AsignacionEvaluador, Evaluacion
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .plazo_evaluacion import plazo_evaluacion, plazo_evaluacion_abierto
from .queries import consultar_articulos
from .storage import url_firmada_pdf

ESTADOS_ASIGNACION = (AsignacionEvaluador.ESTADO_ASIGNADA, AsignacionEvaluador.ESTADO_ACEPTADA)

MENSAJE_ESTADO_INVALIDO = 'El estado debe ser ASIGNADA o ACEPTADA.'
MENSAJE_VERSION_NO_ENCONTRADA = 'La versión no existe o no pertenece a este artículo.'
MENSAJE_PDF_NO_DISPONIBLE = 'No se pudo obtener el PDF en este momento. Inténtalo de nuevo.'

SEGUNDOS_URL_PDF = 300


def datos_de_asignacion(asignacion):
    articulo = asignacion.id_articulo
    version = max(articulo.versiones.all(), key=lambda v: v.numero_version, default=None)
    plazo = plazo_evaluacion(articulo)

    if version is None:
        ya_evaluo = False
    else:
        ya_evaluo = Evaluacion.objects.filter(
            id_asignacion=asignacion, id_version=version
        ).exists()

    return {
        'id_asignacion': asignacion.id_asignacion,
        'estado_asignacion': asignacion.estado_asignacion,
        'fecha_asignacion': asignacion.fecha_asignacion,
        'articulo': {'id': articulo.pk, 'titulo': articulo.titulo},
        'version': None if version is None else {
            'id': version.id_version,
            'numero_version': version.numero_version,
            'tipo_version': version.tipo_version,
            'nombre_archivo': version.nombre_archivo,
        },
        'plazo_evaluacion': None if plazo is None else {
            'fecha_inicio': plazo.fecha_inicio,
            'fecha_fin': plazo.fecha_fin,
            'abierto': plazo_evaluacion_abierto(articulo),
        },
        'ya_evaluo': ya_evaluo,
    }


class MisAsignacionesView(APIView):
    """/api/evaluador/asignaciones/ - asignaciones del evaluador autenticado."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        asignaciones = (
            AsignacionEvaluador.objects.filter(
                id_evaluador=request.user, id_articulo__habilitado=True
            )
            .select_related('id_articulo__id_conferencia')
            .prefetch_related('id_articulo__versiones')
            .order_by('-fecha_asignacion')
        )

        estado = request.query_params.get('estado')
        if estado:
            estado = estado.strip().upper()
            if estado not in ESTADOS_ASIGNACION:
                raise ValidationError({'estado': [MENSAJE_ESTADO_INVALIDO]})
            asignaciones = asignaciones.filter(estado_asignacion=estado)

        datos = [datos_de_asignacion(a) for a in asignaciones]
        return Response({'total': len(datos), 'asignaciones': datos})


class PdfVersionEvaluadorView(APIView):
    """/api/articulos/<id>/versiones/<id_version>/pdf/ - URL temporal del PDF de una versión."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, id_version):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        if asignacion_del_evaluador(articulo, request.user) is None:
            raise PermissionDenied(MENSAJE_NO_ASIGNADO)

        version = articulo.versiones.filter(pk=id_version).first()
        if version is None:
            raise NotFound(MENSAJE_VERSION_NO_ENCONTRADA)

        try:
            url = url_firmada_pdf(version.archivo_pdf_path, SEGUNDOS_URL_PDF)
        except (StorageException, RuntimeError):
            return Response(
                {'detail': MENSAJE_PDF_NO_DISPONIBLE},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response({
            'url': url,
            'nombre_archivo': version.nombre_archivo,
            'expira_en_segundos': SEGUNDOS_URL_PDF,
        })
