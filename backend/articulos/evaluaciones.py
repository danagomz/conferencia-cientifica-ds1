"""SDGC-214 (HU-016): endpoint para registrar la evaluación de un artículo y consultarla.

/api/articulos/<id>/evaluaciones/
- POST: el evaluador asignado registra su evaluación de una versión del artículo con una
  decisión (aceptar o rechazar), comentarios y calificaciones por dimensión (CA-108 a CA-114).
- GET: el evaluador consulta las evaluaciones que él mismo registró para el artículo. No se
  muestran las de otros jurados: esa consulta y sus reglas de acceso se hacen en SDGC-226 y
  SDGC-229.

Antes de guardar se valida que el evaluador esté asignado y haya aceptado evaluar el
artículo (SDGC-222) y que el plazo de evaluación esté abierto (SDGC-220).
"""
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AsignacionEvaluador, Evaluacion
from .permisos_consulta import es_autor, ve_todos_los_articulos
from .permisos_detalle import MENSAJE_NO_DISPONIBLE, puede_ver_articulo
from .plazo_evaluacion import plazo_evaluacion_abierto, validar_plazo_evaluacion
from .queries import consultar_articulos

DECISION_ACEPTAR = 'ACEPTAR'
DECISION_RECHAZAR = 'RECHAZAR'
DECISIONES = (DECISION_ACEPTAR, DECISION_RECHAZAR)

ESTADO_REGISTRADA = 'REGISTRADA'
TIPO_INDIVIDUAL = 'INDIVIDUAL'

# Escala de las calificaciones por dimensión. Pendiente de confirmar con el equipo.
CALIFICACION_MINIMA = 1
CALIFICACION_MAXIMA = 5

MENSAJE_NO_ASIGNADO = 'Solo los evaluadores asignados a este artículo pueden evaluarlo.'
MENSAJE_SIN_ACCESO_EVALUACIONES = 'No tienes permiso para consultar las evaluaciones de este artículo.'
MENSAJE_NO_ACEPTADA = 'Debes aceptar la evaluación de este artículo antes de registrarla.'
MENSAJE_SIN_VERSION = 'El artículo aún no tiene una versión para evaluar.'
MENSAJE_VERSION_INVALIDA = 'La versión indicada no pertenece a este artículo.'
MENSAJE_YA_EVALUADA = 'Ya registraste tu evaluación de esta versión del artículo.'
MENSAJE_ACEPTADA = 'Aceptaste evaluar este artículo.'
MENSAJE_REGISTRADA = 'Evaluación registrada correctamente.'

def cumple_mayoria_aceptacion(articulo):
    """Indica si al menos dos evaluadores aceptaron la versión original."""

    aceptaciones = Evaluacion.objects.filter(
        id_version__id_articulo=articulo,
        id_version__tipo_version='ORIGINAL',
        decision=DECISION_ACEPTAR,
    ).count()

    return aceptaciones >= 2

def cumple_mayoria_rechazo(articulo):
    """Indica si al menos dos evaluadores rechazaron la versión original."""

    rechazos = Evaluacion.objects.filter(
        id_version__id_articulo=articulo,
        id_version__tipo_version='ORIGINAL',
        decision=DECISION_RECHAZAR,
    ).count()

    return rechazos >= 2


class CalificacionDimensionSerializer(serializers.Serializer):
    """Calificación de una dimensión: {"dimension": "Originalidad", "calificacion": 4}."""

    dimension = serializers.CharField(max_length=100)
    calificacion = serializers.IntegerField(
        min_value=CALIFICACION_MINIMA,
        max_value=CALIFICACION_MAXIMA,
        error_messages={
            'min_value': f'La calificación debe ser al menos {CALIFICACION_MINIMA}.',
            'max_value': f'La calificación debe ser como máximo {CALIFICACION_MAXIMA}.',
        },
    )
    comentario = serializers.CharField(required=False, allow_blank=True, default='')


class EvaluacionCrearSerializer(serializers.Serializer):
    """Datos de la evaluación (CA-108, CA-109 y CA-110)."""

    id_version = serializers.IntegerField(required=False)
    comentarios = serializers.CharField(
        error_messages={
            'required': 'Los comentarios son obligatorios.',
            'blank': 'Los comentarios son obligatorios.',
        },
    )
    decision = serializers.ChoiceField(
        choices=DECISIONES,
        error_messages={
            'required': 'Debe indicar si acepta o rechaza el artículo.',
            'invalid_choice': 'La decisión debe ser ACEPTAR o RECHAZAR.',
        },
    )
    calificaciones_por_dimension = CalificacionDimensionSerializer(
        many=True,
        allow_empty=False,
        error_messages={
            'required': 'Debe calificar al menos una dimensión.',
            'empty': 'Debe calificar al menos una dimensión.',
        },
    )

    def validate_comentarios(self, valor):
        valor = valor.strip()
        if not valor:
            raise serializers.ValidationError('Los comentarios son obligatorios.')
        return valor

    def validate_calificaciones_por_dimension(self, calificaciones):
        vistas = set()
        for item in calificaciones:
            dimension = item['dimension'].strip()
            if not dimension:
                raise serializers.ValidationError('Cada calificación debe indicar su dimensión.')
            if dimension.lower() in vistas:
                raise serializers.ValidationError(f'La dimensión "{dimension}" está repetida.')
            vistas.add(dimension.lower())
            item['dimension'] = dimension
        return calificaciones


def asignacion_del_evaluador(articulo, usuario):
    """Asignación del usuario como evaluador del artículo; None si no fue asignado."""
    return AsignacionEvaluador.objects.filter(
        id_articulo=articulo, id_evaluador=usuario
    ).first()


def version_a_evaluar(articulo, id_version=None):
    """Versión indicada, o la más reciente si no se indica (CA-107, CA-113)."""
    versiones = articulo.versiones.all()
    if id_version is None:
        version = versiones.order_by('-numero_version').first()
        if version is None:
            raise ValidationError({'id_version': [MENSAJE_SIN_VERSION]})
        return version
    version = versiones.filter(pk=id_version).first()
    if version is None:
        raise ValidationError({'id_version': [MENSAJE_VERSION_INVALIDA]})
    return version


def datos_de_evaluacion(evaluacion):
    return {
        'id_evaluacion': evaluacion.id_evaluacion,
        'id_asignacion': evaluacion.id_asignacion_id,
        'id_version': evaluacion.id_version_id,
        'numero_version': evaluacion.id_version.numero_version,
        'decision': evaluacion.decision,
        'comentarios': evaluacion.comentarios,
        'calificaciones_por_dimension': evaluacion.calificaciones_por_dimension,
        'fecha_evaluacion': evaluacion.fecha_evaluacion,
        'estado_evaluacion': evaluacion.estado_evaluacion,
        'tipo_evaluacion': evaluacion.tipo_evaluacion,
    }


class EvaluacionesArticuloView(APIView):
    """/api/articulos/<id>/evaluaciones/ - POST registra y GET consulta las evaluaciones autorizadas."""

    permission_classes = [IsAuthenticated]

    def _articulo(self, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        return articulo


    def get(self, request, pk):
        articulo = self._articulo(pk)
        usuario = request.user
        asignacion = asignacion_del_evaluador(articulo, usuario)

        todas = (
            Evaluacion.objects.filter(id_version__id_articulo=articulo)
            .select_related('id_version')
            .order_by('-fecha_evaluacion')
        )

        if asignacion is not None:
            # Evaluador asignado (SDGC-226): solo después de registrar una evaluación propia
            # puede consultar las de los demás jurados, sin identificarlos.
            propias = todas.filter(id_asignacion=asignacion)
            evaluaciones = todas if propias.exists() else propias
            ocultar = lambda e: e.id_asignacion_id != asignacion.id_asignacion
        elif ve_todos_los_articulos(usuario):
            # SDGC-229: administrador y comité consultan todas las evaluaciones del artículo.
            evaluaciones = todas
            ocultar = lambda e: False
        elif es_autor(usuario) and puede_ver_articulo(usuario, articulo):
            # SDGC-229: el autor ve las evaluaciones de su artículo, sin identificar a los jurados.
            evaluaciones = todas
            ocultar = lambda e: True
        else:
            raise PermissionDenied(MENSAJE_SIN_ACCESO_EVALUACIONES)

        datos = []
        for evaluacion in evaluaciones:
            resultado = datos_de_evaluacion(evaluacion)
            if ocultar(evaluacion):
                resultado.pop('id_asignacion', None)
            datos.append(resultado)

        conteo_decisiones = {
            'aceptar': evaluaciones.filter(decision=DECISION_ACEPTAR).count(),
            'rechazar': evaluaciones.filter(decision=DECISION_RECHAZAR).count(),
        }

        return Response(
            {
                'articulo': {'id': articulo.pk, 'titulo': articulo.titulo},
                'plazo_evaluacion_abierto': plazo_evaluacion_abierto(articulo),
                'total': len(datos),
                'evaluaciones': datos,
                'conteo_decisiones': conteo_decisiones,
            }
        )

    def post(self, request, pk):
        articulo = self._articulo(pk)

        asignacion = asignacion_del_evaluador(articulo, request.user)
        if asignacion is None:
            raise PermissionDenied(MENSAJE_NO_ASIGNADO)

        # SDGC-222: solo evalúa quien, estando asignado, aceptó evaluar el artículo.
        if asignacion.estado_asignacion != AsignacionEvaluador.ESTADO_ACEPTADA:
            raise PermissionDenied(MENSAJE_NO_ACEPTADA)

        # SDGC-220: la evaluación solo se registra dentro del plazo de evaluación.
        validar_plazo_evaluacion(articulo)

        serializer = EvaluacionCrearSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        version = version_a_evaluar(articulo, datos.get('id_version'))

        if Evaluacion.objects.filter(id_asignacion=asignacion, id_version=version).exists():
            raise ValidationError({'id_version': [MENSAJE_YA_EVALUADA]})

        evaluacion = Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=version,
            comentarios=datos['comentarios'],
            calificaciones_por_dimension=datos['calificaciones_por_dimension'],
            decision=datos['decision'],
            estado_evaluacion=ESTADO_REGISTRADA,
            tipo_evaluacion=TIPO_INDIVIDUAL,
        )
        return Response(
            {'mensaje': MENSAJE_REGISTRADA, 'evaluacion': datos_de_evaluacion(evaluacion)},
            status=status.HTTP_201_CREATED,
        )


class AceptarEvaluacionView(APIView):
    """/api/articulos/<id>/evaluaciones/aceptar/ - el evaluador asignado acepta evaluar (SDGC-222)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        asignacion = asignacion_del_evaluador(articulo, request.user)
        if asignacion is None:
            raise PermissionDenied(MENSAJE_NO_ASIGNADO)
        if asignacion.estado_asignacion != AsignacionEvaluador.ESTADO_ACEPTADA:
            asignacion.estado_asignacion = AsignacionEvaluador.ESTADO_ACEPTADA
            asignacion.save(update_fields=['estado_asignacion'])
        return Response({'mensaje': MENSAJE_ACEPTADA, 'estado_asignacion': asignacion.estado_asignacion})
