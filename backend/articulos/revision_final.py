"""SDGC-263 (HU-021): endpoint para registrar la decisión de revisión final.

/api/articulos/<id>/revision-final/
- POST: el revisor final autorizado (miembro del comité, SDGC-265) registra su decisión sobre la
  última entrega final del artículo: `decision_aval` FAVORABLE o NO_FAVORABLE (también se acepta
  DESFAVORABLE) y `comentarios` opcionales. Se guarda como un Aval de tipo PUBLICACION; si es
  favorable, la señal de Aval deja el artículo CON AVAL PARA PUBLICACIÓN (SDGC-267, SDGC-389).
- GET: lo que la pantalla de revisión necesita: si ya se puede revisar, plazo, última entrega con
  enlaces temporales a los dos PDF y el historial de decisiones finales.

Validaciones del POST, en este orden: artículo existente (404), revisor final autorizado (403),
artículo en CON AVAL PARA PRESENTACIÓN (400), documentos finales completos (400, SDGC-389),
plazo de revisión final vigente (400, SDGC-266), que la última entrega no haya sido revisada ya
(400) y la decisión (400). Una decisión no favorable no cambia el estado; el autor puede volver
a entregar y entonces el comité revisa la nueva entrega.
"""
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from storage3.utils import StorageException

from .aval_presentacion import SINONIMOS, DECISIONES, version_corregida_vigente
from .documentos_finales import entrega_completa, ultima_entrega_final
from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION
from .models import Aval
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .plazo_revision_final import (
    plazo_revision_final,
    plazo_revision_final_abierto,
    validar_plazo_revision_final,
)
from .queries import consultar_articulos
from .revisor_final import validar_revisor_final
from .storage import crear_url_firmada_pdf

MENSAJE_YA_CON_AVAL = 'El artículo ya tiene el aval para publicación.'
MENSAJE_ESTADO_NO_REVISABLE = (
    'El artículo debe tener el aval para presentación para poder hacer la revisión final.'
)
MENSAJE_SIN_DOCUMENTOS = (
    'El artículo no tiene entregados la versión final y el documento de derechos firmado.'
)
MENSAJE_YA_REVISADA = (
    'La última entrega final ya fue revisada. Se podrá revisar de nuevo cuando el autor '
    'realice una nueva entrega.'
)
MENSAJE_REVISION_REGISTRADA = 'Revisión final registrada correctamente.'
MENSAJE_SIN_VERSION = 'El artículo no tiene una versión corregida asociada a la revisión.'


class RevisionFinalSerializer(serializers.Serializer):
    """Decisión de la revisión final: FAVORABLE o NO_FAVORABLE y comentarios opcionales."""

    decision_aval = serializers.CharField(
        error_messages={
            'required': 'Debe indicar si la revisión final es favorable o no favorable.',
            'blank': 'Debe indicar si la revisión final es favorable o no favorable.',
            'null': 'Debe indicar si la revisión final es favorable o no favorable.',
        },
    )
    comentarios = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_decision_aval(self, valor):
        valor = SINONIMOS.get(valor.strip().upper(), valor.strip().upper())
        if valor not in DECISIONES:
            raise serializers.ValidationError('La decisión debe ser FAVORABLE o NO_FAVORABLE.')
        return valor

    def validate_comentarios(self, valor):
        return valor.strip()


def avales_finales(articulo):
    return Aval.objects.filter(
        id_version__id_articulo=articulo, tipo_aval=Aval.TIPO_PUBLICACION,
    ).select_related('id_usuario_emite', 'id_version')


def ya_revisada_la_ultima_entrega(articulo, entrega):
    """True si ya hay una decisión final posterior a la última entrega."""
    return avales_finales(articulo).filter(fecha_aval__gte=entrega.fecha_entrega).exists()


def validar_revision_final_posible(articulo):
    """Lanza ValidationError si el artículo no puede recibir ahora una decisión final."""
    if articulo.estado_articulo == ESTADO_CON_AVAL_PUBLICACION:
        raise ValidationError({'articulo': [MENSAJE_YA_CON_AVAL]})
    if articulo.estado_articulo != ESTADO_CON_AVAL_PRESENTACION:
        raise ValidationError({'articulo': [MENSAJE_ESTADO_NO_REVISABLE]})
    entrega = ultima_entrega_final(articulo)
    if not entrega_completa(entrega):
        raise ValidationError({'articulo': [MENSAJE_SIN_DOCUMENTOS]})
    validar_plazo_revision_final(articulo)
    if ya_revisada_la_ultima_entrega(articulo, entrega):
        raise ValidationError({'articulo': [MENSAJE_YA_REVISADA]})
    return entrega


def _url(ruta):
    try:
        return crear_url_firmada_pdf(ruta)
    except (StorageException, RuntimeError):
        return None


def datos_de_entrega(entrega):
    if entrega is None:
        return None
    return {
        'id_entrega': entrega.id_entrega,
        'numero_entrega': entrega.numero_entrega,
        'fecha_entrega': entrega.fecha_entrega,
        'nombre_version_final': entrega.nombre_archivo_final,
        'url_version_final': _url(entrega.archivo_final_path),
        'nombre_cesion': entrega.nombre_archivo_cesion,
        'url_cesion_firmada': _url(entrega.archivo_cesion_path),
    }


def datos_de_aval_final(aval):
    usuario = aval.id_usuario_emite
    return {
        'id_aval': aval.id_aval,
        'revisor': f'{usuario.first_name} {usuario.last_name}'.strip() or usuario.email,
        'decision_aval': aval.decision_aval,
        'comentarios': aval.comentarios,
        'fecha_aval': aval.fecha_aval,
    }


class RevisionFinalView(APIView):
    """/api/articulos/<id>/revision-final/ - POST registra y GET consulta la revisión final."""

    permission_classes = [IsAuthenticated]

    def _articulo_y_revisor(self, request, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        # SDGC-265: solo el miembro del comité autorizado hace la revisión final.
        validar_revisor_final(articulo, request.user)
        return articulo

    def get(self, request, pk):
        articulo = self._articulo_y_revisor(request, pk)
        entrega = ultima_entrega_final(articulo)
        plazo = plazo_revision_final(articulo)
        try:
            validar_revision_final_posible(articulo)
            puede_revisar = True
        except ValidationError:
            puede_revisar = False
        return Response({
            'articulo': {
                'id': articulo.pk, 'titulo': articulo.titulo, 'estado': articulo.estado_articulo,
            },
            'puede_revisar': puede_revisar,
            'plazo_revision_final': {
                'fecha_inicio': plazo.fecha_inicio if plazo else None,
                'fecha_fin': plazo.fecha_fin if plazo else None,
                'abierto': plazo_revision_final_abierto(articulo),
            },
            'ultima_entrega': datos_de_entrega(entrega),
            'avales_finales': [
                datos_de_aval_final(aval) for aval in avales_finales(articulo).order_by('-fecha_aval')
            ],
        })

    def post(self, request, pk):
        articulo = self._articulo_y_revisor(request, pk)
        validar_revision_final_posible(articulo)

        serializer = RevisionFinalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        version = version_corregida_vigente(articulo)
        if version is None:
            raise ValidationError({'version': [MENSAJE_SIN_VERSION]})

        aval = Aval.objects.create(
            id_version=version,
            id_usuario_emite=request.user,
            id_asignacion=None,
            tipo_aval=Aval.TIPO_PUBLICACION,
            decision_aval=datos['decision_aval'],
            comentarios=datos['comentarios'],
        )
        articulo.refresh_from_db()
        return Response(
            {
                'mensaje': MENSAJE_REVISION_REGISTRADA,
                'aval': datos_de_aval_final(aval),
                'estado_articulo': articulo.estado_articulo,
            },
            status=status.HTTP_201_CREATED,
        )
