"""SDGC-221 (HU-017): registrar la decisión del comité sobre un artículo.

/api/articulos/<id>/decision-comite/
- POST: un miembro del comité registra la decisión (ACEPTADO o RECHAZADO) con sus fundamentos
  (CA-118, CA-119). La decisión debe coincidir con la mayoría de los evaluadores (2 de 3 o
  3 de 3, CA-117, CA-120B). Al registrarla, el artículo pasa a ese estado.
- GET: el comité consulta la decisión registrada y sus fundamentos (CA-120).

Solo hay una decisión por artículo.

SDGC-379 (CA-120C): al registrarla se envía la decisión por correo a los autores y se guarda el
registro de cada envío.
- GET /api/articulos/<id>/decision/: el autor del artículo consulta la decisión y sus
  fundamentos, sin datos de los jurados; la consulta queda registrada.
- GET /api/articulos/<id>/decision-comite/notificaciones/: el comité ve a quién se le envió el
  correo, si salió bien y si el autor ya consultó la decisión.

SDGC-225: solo el comité registra y consulta la decisión (los demás reciben 403) y los
fundamentos no pueden mencionar a los evaluadores del artículo, porque el correo y la consulta del
autor los reproducen tal cual. Que falten evaluaciones (SDGC-380) se agrega en esa subtarea.
"""
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from usuarios.roles import COMITE, nombres_de_roles

from .evaluaciones import cumple_mayoria_aceptacion, cumple_mayoria_rechazo
from .models import DecisionComite, Evaluacion, NotificacionDecision
from .notificacion_decision import notificar_decision, registrar_consulta
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .permisos_propios import PuedeConsultarArticulosPropios, articulos_propios
from .queries import consultar_articulos

DECISIONES = (DecisionComite.DECISION_ACEPTADO, DecisionComite.DECISION_RECHAZADO)

MENSAJE_SOLO_COMITE = 'Solo el comité científico puede registrar o consultar la decisión.'
MENSAJE_SIN_MAYORIA = 'El artículo aún no tiene una mayoría de aceptación o de rechazo.'
MENSAJE_EVALUACIONES_PENDIENTES = (
    'No se puede registrar la decisión del comité hasta contar con las tres evaluaciones.'
)
MENSAJE_DECISION_NO_COINCIDE = 'La decisión debe coincidir con la mayoría de los evaluadores: {mayoria}.'
MENSAJE_YA_DECIDIDO = 'El comité ya registró la decisión de este artículo.'
MENSAJE_SIN_DECISION = 'El comité aún no ha registrado la decisión de este artículo.'
MENSAJE_FUNDAMENTOS_CON_JURADO = (
    'Los fundamentos no pueden mencionar a los evaluadores del artículo '
    '(nombre o correo), porque se comunican al autor.'
)
MENSAJE_NO_ES_TU_ARTICULO = 'Este artículo no está asociado a tu cuenta.'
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


def datos_que_identifican_a_los_evaluadores(articulo):
    """Correos, usuarios y nombres completos de los evaluadores asignados al artículo."""
    datos = set()
    for asignacion in articulo.asignaciones_evaluador.select_related('id_evaluador'):
        evaluador = asignacion.id_evaluador
        for dato in (evaluador.email, evaluador.username):
            if dato and dato.strip():
                datos.add(dato.strip().lower())
        if evaluador.first_name.strip() and evaluador.last_name.strip():
            datos.add(f'{evaluador.first_name} {evaluador.last_name}'.strip().lower())
    return datos


def fundamentos_mencionan_evaluador(articulo, fundamentos):
    """True si los fundamentos nombran a un evaluador del artículo (SDGC-225)."""
    texto = ' '.join(fundamentos.lower().split())
    return any(dato in texto for dato in datos_que_identifican_a_los_evaluadores(articulo))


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

    def post(self, request, pk):
        articulo = self._articulo(pk)

        with transaction.atomic():
            if DecisionComite.objects.filter(id_articulo=articulo).exists():
                raise ValidationError({'decision': [MENSAJE_YA_DECIDIDO]})

            serializer = DecisionComiteCrearSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            datos = serializer.validated_data

            if fundamentos_mencionan_evaluador(articulo, datos['fundamentos']):
                raise ValidationError({'fundamentos': [MENSAJE_FUNDAMENTOS_CON_JURADO]})

            evaluaciones = Evaluacion.objects.filter(
                id_version__id_articulo=articulo, id_version__tipo_version='ORIGINAL'
            )

            if evaluaciones.count() < 3:
                raise ValidationError({
                    'decision': [MENSAJE_EVALUACIONES_PENDIENTES]
                })

            mayoria = decision_por_mayoria(articulo)
            if mayoria is None:
                raise ValidationError({'decision': [MENSAJE_SIN_MAYORIA]})
            if datos['decision'] != mayoria:
                raise ValidationError(
                    {'decision': [MENSAJE_DECISION_NO_COINCIDE.format(mayoria=mayoria)]}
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

        # SDGC-379: la decisión ya quedó guardada; si un correo falla no se deshace.
        notificaciones = notificar_decision(decision)
        enviadas = sum(1 for n in notificaciones if n.estado_envio == NotificacionDecision.ESTADO_ENVIADA)

        return Response(
            {
                'mensaje': MENSAJE_REGISTRADA,
                'decision': datos_de_decision(decision),
                'notificaciones': {'enviadas': enviadas, 'fallidas': len(notificaciones) - enviadas},
            },
            status=status.HTTP_201_CREATED,
        )


class NotificacionesDecisionView(APIView):
    """/api/articulos/<id>/decision-comite/notificaciones/ - envíos de la decisión (comité)."""

    permission_classes = [IsAuthenticated, EsComite]

    def get(self, request, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        decision = DecisionComite.objects.filter(id_articulo=articulo).first()
        if decision is None:
            raise NotFound(MENSAJE_SIN_DECISION)
        notificaciones = decision.notificaciones.order_by('id_notificacion')
        return Response({
            'total': notificaciones.count(),
            'notificaciones': [
                {
                    'destinatario': n.destinatario,
                    'asunto': n.asunto,
                    'estado_envio': n.estado_envio,
                    'fecha_envio': n.fecha_envio,
                    'fecha_consulta': n.fecha_consulta,
                }
                for n in notificaciones
            ],
        })


class DecisionParaAutorView(APIView):
    """/api/articulos/<id>/decision/ - el autor consulta la decisión de su artículo.

    Solo trae la decisión, sus fundamentos y la fecha; no incluye datos de los jurados ni de
    quién decidió. Al consultarla queda registrada la consulta del autor.
    """

    permission_classes = [IsAuthenticated, PuedeConsultarArticulosPropios]

    def get(self, request, pk):
        articulo = articulos_propios(request.user).filter(pk=pk).first()
        if articulo is None:
            raise PermissionDenied(MENSAJE_NO_ES_TU_ARTICULO)
        decision = DecisionComite.objects.filter(id_articulo=articulo).first()
        if decision is None:
            raise NotFound(MENSAJE_SIN_DECISION)
        registrar_consulta(decision, request.user)
        return Response({
            'id_articulo': articulo.pk,
            'titulo': articulo.titulo,
            'decision': decision.decision,
            'fundamentos': decision.fundamentos,
            'fecha_decision': decision.fecha_decision,
        })
