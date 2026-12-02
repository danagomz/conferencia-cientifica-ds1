"""SDGC-221 (HU-017): registrar la decisión del comité sobre un artículo.

/api/articulos/<id>/decision-comite/
- POST: un miembro del comité registra la decisión (ACEPTADO o RECHAZADO) con sus fundamentos
  (CA-118, CA-119). La decisión debe coincidir con la mayoría de los evaluadores (2 de 3 o
  3 de 3, CA-117, CA-120B). Al registrarla, el artículo pasa a ese estado.
- GET: el comité consulta la decisión registrada y sus fundamentos (CA-120).

Solo hay una decisión por artículo. Que falten evaluaciones (SDGC-380), los permisos
adicionales y la notificación a los autores (SDGC-225 y SDGC-379) se agregan en esas subtareas.
"""
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from usuarios.roles import COMITE, nombres_de_roles

from .evaluaciones import cumple_mayoria_aceptacion, cumple_mayoria_rechazo
from .models import DecisionComite, Evaluacion
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .queries import consultar_articulos

DECISIONES = (DecisionComite.DECISION_ACEPTADO, DecisionComite.DECISION_RECHAZADO)

MENSAJE_SOLO_COMITE = 'Solo el comité científico puede registrar o consultar la decisión.'
MENSAJE_SIN_MAYORIA = 'El artículo aún no tiene una mayoría de aceptación o de rechazo.'
MENSAJE_DECISION_NO_COINCIDE = 'La decisión debe coincidir con la mayoría de los evaluadores: {mayoria}.'
MENSAJE_YA_DECIDIDO = 'El comité ya registró la decisión de este artículo.'
MENSAJE_SIN_DECISION = 'El comité aún no ha registrado la decisión de este artículo.'
MENSAJE_REGISTRADA = 'Decisión del comité registrada correctamente.'


class EsComite(BasePermission):
    """Sesión iniciada con rol de comité científico."""

    message = MENSAJE_SOLO_COMITE

    def has_permission(self, request, view):
        usuario = request.user
        if not usuario or not usuario.is_authenticated:
            return False
        return COMITE in nombres_de_roles(usuario)


class DecisionComiteCrearSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=DECISIONES,
        error_messages={
            'required': 'Debe indicar la decisión del comité.',
            'invalid_choice': 'La decisión debe ser ACEPTADO o RECHAZADO.',
        },
    )
    fundamentos = serializers.CharField(
        error_messages={
            'required': 'Los fundamentos de la decisión son obligatorios.',
            'blank': 'Los fundamentos de la decisión son obligatorios.',
        },
    )

    def validate_fundamentos(self, valor):
        valor = valor.strip()
        if not valor:
            raise serializers.ValidationError('Los fundamentos de la decisión son obligatorios.')
        return valor


def decision_por_mayoria(articulo):
    """ACEPTADO o RECHAZADO según la mayoría de los evaluadores; None si no hay mayoría."""
    if cumple_mayoria_aceptacion(articulo):
        return DecisionComite.DECISION_ACEPTADO
    if cumple_mayoria_rechazo(articulo):
        return DecisionComite.DECISION_RECHAZADO
    return None


def datos_de_decision(decision):
    return {
        'id_decision': decision.id_decision,
        'id_articulo': decision.id_articulo_id,
        'decision': decision.decision,
        'fundamentos': decision.fundamentos,
        'total_aceptaciones': decision.total_aceptaciones,
        'total_rechazos': decision.total_rechazos,
        'fecha_decision': decision.fecha_decision,
        'id_usuario_decide': decision.id_usuario_decide_id,
    }


class DecisionComiteView(APIView):
    """/api/articulos/<id>/decision-comite/ - registra (POST) y consulta (GET) la decisión."""

    permission_classes = [IsAuthenticated, EsComite]

    def _articulo(self, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        return articulo

    def get(self, request, pk):
        articulo = self._articulo(pk)
        decision = DecisionComite.objects.filter(id_articulo=articulo).first()
        if decision is None:
            raise NotFound(MENSAJE_SIN_DECISION)
        return Response(datos_de_decision(decision))

    @transaction.atomic
    def post(self, request, pk):
        articulo = self._articulo(pk)

        if DecisionComite.objects.filter(id_articulo=articulo).exists():
            raise ValidationError({'decision': [MENSAJE_YA_DECIDIDO]})

        serializer = DecisionComiteCrearSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        mayoria = decision_por_mayoria(articulo)
        if mayoria is None:
            raise ValidationError({'decision': [MENSAJE_SIN_MAYORIA]})
        if datos['decision'] != mayoria:
            raise ValidationError(
                {'decision': [MENSAJE_DECISION_NO_COINCIDE.format(mayoria=mayoria)]}
            )

        evaluaciones = Evaluacion.objects.filter(
            id_version__id_articulo=articulo, id_version__tipo_version='ORIGINAL'
        )
        decision = DecisionComite.objects.create(
            id_articulo=articulo,
            id_usuario_decide=request.user,
            decision=mayoria,
            fundamentos=datos['fundamentos'],
            total_aceptaciones=evaluaciones.filter(decision='ACEPTAR').count(),
            total_rechazos=evaluaciones.filter(decision='RECHAZAR').count(),
        )
        articulo.estado_articulo = mayoria
        articulo.save(update_fields=['estado_articulo'])

        return Response(
            {'mensaje': MENSAJE_REGISTRADA, 'decision': datos_de_decision(decision)},
            status=status.HTTP_201_CREATED,
        )
