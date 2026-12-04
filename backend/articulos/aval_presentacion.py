"""SDGC-241 (HU-019): endpoint para registrar el aval favorable o desfavorable.

/api/articulos/<id>/aval/
- POST: un evaluador original del artículo (asignado y con su evaluación de la versión original) registra su aval a la versión corregida, con
  comentarios opcionales. `decision_aval` es FAVORABLE o NO_FAVORABLE (también se acepta
  DESFAVORABLE como sinónimo de NO_FAVORABLE).
- GET: el evaluador consulta el aval que él mismo registró, si ya avaló la versión corregida
  vigente y el estado del plazo de avales. La consulta del resultado por el comité es SDGC-247.

Antes de guardar se valida, en este orden: artículo existente (404), evaluador asignado al
artículo y con su evaluación de la versión original registrada (403, SDGC-243), decisión ACEPTADO registrada por el comité, versión corregida entregada, plazo de
avales vigente (SDGC-245) y que el evaluador no haya avalado ya esa versión (400).

La aceptación se comprueba con la decisión registrada y no con el estado del artículo: cuando se
alcanzan dos avales favorables el estado cambia (SDGC-246) y el tercer evaluador debe poder avalar
igual. Ese cambio de estado lo hace la señal de Aval al guardarse; este endpoint no lo repite.
"""
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .evaluadores_originales import validar_evaluador_original
from .models import Aval, DecisionComite
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .plazo_aval import plazo_aval, plazo_aval_abierto, validar_plazo_aval
from .queries import consultar_articulos
from .version_corregida import MENSAJE_NO_ACEPTADO, MENSAJE_SIN_DECISION

DECISIONES = (Aval.DECISION_FAVORABLE, Aval.DECISION_NO_FAVORABLE)
SINONIMOS = {'DESFAVORABLE': Aval.DECISION_NO_FAVORABLE}

TIPO_VERSION_CORREGIDA = 'CORREGIDA'

MENSAJE_SIN_VERSION_CORREGIDA = 'El artículo aún no tiene una versión corregida para avalar.'
MENSAJE_YA_AVALADA = 'Ya registraste tu aval de esta versión corregida.'
MENSAJE_AVAL_REGISTRADO = 'Aval registrado correctamente.'


class AvalCrearSerializer(serializers.Serializer):
    """Datos del aval: FAVORABLE o NO_FAVORABLE y comentarios opcionales."""

    decision_aval = serializers.CharField(
        error_messages={
            'required': 'Debe indicar si el aval es favorable o desfavorable.',
            'blank': 'Debe indicar si el aval es favorable o desfavorable.',
            'null': 'Debe indicar si el aval es favorable o desfavorable.',
        },
    )
    comentarios = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_decision_aval(self, valor):
        valor = SINONIMOS.get(valor.strip().upper(), valor.strip().upper())
        if valor not in DECISIONES:
            raise serializers.ValidationError('El aval debe ser FAVORABLE o NO_FAVORABLE.')
        return valor

    def validate_comentarios(self, valor):
        return valor.strip()


def validar_decision_aceptada(articulo):
    """Lanza ValidationError si el comité no registró la decisión ACEPTADO del artículo."""
    decision = DecisionComite.objects.filter(id_articulo=articulo).first()
    if decision is None:
        raise ValidationError({'articulo': [MENSAJE_SIN_DECISION]})
    if decision.decision != DecisionComite.DECISION_ACEPTADO:
        raise ValidationError({'articulo': [MENSAJE_NO_ACEPTADO]})


def version_corregida_vigente(articulo):
    """Versión corregida más reciente del artículo; None si aún no se entregó."""
    return (
        articulo.versiones.filter(tipo_version=TIPO_VERSION_CORREGIDA)
        .order_by('-numero_version')
        .first()
    )


def datos_de_aval(aval):
    return {
        'id_aval': aval.id_aval,
        'id_asignacion': aval.id_asignacion_id,
        'id_version': aval.id_version_id,
        'numero_version': aval.id_version.numero_version,
        'decision_aval': aval.decision_aval,
        'comentarios': aval.comentarios,
        'fecha_aval': aval.fecha_aval,
    }


def datos_del_plazo(articulo):
    plazo = plazo_aval(articulo)
    if plazo is None:
        return None
    return {
        'fecha_inicio': plazo.fecha_inicio,
        'fecha_fin': plazo.fecha_fin,
        'abierto': plazo_aval_abierto(articulo),
    }


def avales_del_evaluador(usuario, articulo):
    return Aval.objects.filter(
        id_usuario_emite=usuario,
        id_version__id_articulo=articulo,
        tipo_aval=Aval.TIPO_PRESENTACION,
    ).select_related('id_version')


class AvalPresentacionView(APIView):
    """/api/articulos/<id>/aval/ - POST registra y GET consulta el aval propio (SDGC-241)."""

    permission_classes = [IsAuthenticated]

    def _articulo_y_asignacion(self, request, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        # SDGC-243: solo los evaluadores originales del artículo pueden avalar.
        asignacion = validar_evaluador_original(articulo, request.user)
        return articulo, asignacion

    def get(self, request, pk):
        articulo, _ = self._articulo_y_asignacion(request, pk)
        avales = avales_del_evaluador(request.user, articulo).order_by('-fecha_aval')
        version = version_corregida_vigente(articulo)
        return Response(
            {
                'articulo': {'id': articulo.pk, 'titulo': articulo.titulo},
                'id_version_corregida': version.pk if version else None,
                'ya_avalo': bool(version) and avales.filter(id_version=version).exists(),
                'plazo_aval': datos_del_plazo(articulo),
                'avales': [datos_de_aval(aval) for aval in avales],
            }
        )

    def post(self, request, pk):
        articulo, asignacion = self._articulo_y_asignacion(request, pk)

        # Solo un artículo aceptado por el comité tiene versión corregida que avalar.
        validar_decision_aceptada(articulo)

        serializer = AvalCrearSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        version = version_corregida_vigente(articulo)
        if version is None:
            raise ValidationError({'version': [MENSAJE_SIN_VERSION_CORREGIDA]})

        # SDGC-245: el aval solo se registra mientras esté vigente el plazo de avales.
        validar_plazo_aval(articulo)

        if avales_del_evaluador(request.user, articulo).filter(id_version=version).exists():
            raise ValidationError({'decision_aval': [MENSAJE_YA_AVALADA]})

        aval = Aval.objects.create(
            id_version=version,
            id_usuario_emite=request.user,
            id_asignacion=asignacion,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=datos['decision_aval'],
            comentarios=datos['comentarios'],
        )
        return Response(
            {'mensaje': MENSAJE_AVAL_REGISTRADO, 'aval': datos_de_aval(aval)},
            status=status.HTTP_201_CREATED,
        )
