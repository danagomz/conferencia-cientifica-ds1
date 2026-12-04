"""SDGC-212 (HU-016, CA-106): lo que el frontend necesita para la pantalla del evaluador.

- GET /api/evaluador/asignaciones/?estado=ASIGNADA|ACEPTADA
  Lista las asignaciones del evaluador autenticado (solo las suyas). Cada una trae el artículo,
  la versión a evaluar (la más reciente), el plazo de evaluación y si ya registró su evaluación
  de esa versión. No incluye evaluaciones de otros jurados.

El PDF de una versión lo entrega descarga_pdf_version.py (SDGC-239) en
/api/articulos/<id>/versiones/<id_version>/pdf/.
"""
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AsignacionEvaluador, Evaluacion
from .plazo_evaluacion import plazo_evaluacion, plazo_evaluacion_abierto
from .queries import consultar_articulos

ESTADOS_ASIGNACION = (AsignacionEvaluador.ESTADO_ASIGNADA, AsignacionEvaluador.ESTADO_ACEPTADA)

MENSAJE_ESTADO_INVALIDO = 'El estado debe ser ASIGNADA o ACEPTADA.'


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
