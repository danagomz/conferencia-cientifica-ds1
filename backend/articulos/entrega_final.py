"""SDGC-253 (HU-020): endpoint para cargar la versión final y el documento de derechos.

/api/articulos/<id>/entrega-final/
- POST (multipart): el autor responsable entrega el PDF de la versión final (`version_final`) y el
  formato de transferencia de derechos firmado (`cesion_firmada`). Cada entrega queda guardada como
  un registro nuevo (EntregaFinalArticulo, SDGC-252), así que el historial se conserva.
- GET: estado de la entrega (si el artículo está habilitado, plazo, formato oficial disponible)
  y el historial de entregas, para que la pantalla sepa qué mostrar.

Validaciones, en este orden: artículo existente (404), autor responsable (403), artículo no
deshabilitado, aval para presentación y estado habilitado (SDGC-254), plazo vigente (SDGC-255)
y los dos archivos PDF (se informan juntos, cada uno bajo su campo). Entregar no cambia el
estado del artículo: el aval para publicación lo da el comité después (HU-021).
"""
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from storage3.utils import StorageException

from .habilitacion_entrega_final import (
    articulo_habilitado_entrega_final,
    validar_articulo_habilitado_entrega_final,
)
from .models import Articulo, AutorArticulo, EntregaFinalArticulo
from .permissions import EsAutor
from .plazo_entrega_final import (
    plazo_entrega_final,
    plazo_entrega_final_abierto,
    validar_plazo_entrega_final,
)
from .storage import subir_pdf_cesion_firmada, subir_pdf_version_final
from .validacion_pdf import validar_archivo_pdf

CAMPO_VERSION_FINAL = 'version_final'
CAMPO_CESION = 'cesion_firmada'

MENSAJE_NO_EXISTE = 'El artículo no existe.'
MENSAJE_SOLO_RESPONSABLE = 'Solo el autor responsable puede entregar la versión final del artículo.'
MENSAJE_DESHABILITADO = 'El artículo está deshabilitado y no puede entregar su versión final.'
MENSAJE_SIN_VERSION_FINAL = 'Debe adjuntar el PDF de la versión final del artículo.'
MENSAJE_SIN_CESION = 'Debe adjuntar el formato de transferencia de derechos firmado.'
MENSAJE_ERROR_STORAGE = 'No fue posible almacenar los archivos. Inténtelo nuevamente.'
MENSAJE_ENTREGA_REGISTRADA = 'La entrega final se registró correctamente.'


def _validar_archivo(archivo, campo, mensaje_faltante):
    """Valida un PDF y devuelve su error bajo el nombre del campo, o None si es correcto."""
    if archivo is None:
        return {campo: [mensaje_faltante]}
    try:
        validar_archivo_pdf(archivo)
    except ValidationError as error:
        return {campo: error.detail.get('archivo', ['El archivo no es válido.'])}
    return None


def validar_archivos_entrega(version_final, cesion):
    """Lanza ValidationError con los errores de ambos archivos, cada uno en su campo."""
    errores = {}
    for archivo, campo, mensaje in (
        (version_final, CAMPO_VERSION_FINAL, MENSAJE_SIN_VERSION_FINAL),
        (cesion, CAMPO_CESION, MENSAJE_SIN_CESION),
    ):
        error = _validar_archivo(archivo, campo, mensaje)
        if error:
            errores.update(error)
    if errores:
        raise ValidationError(errores)


def datos_de_entrega(entrega):
    return {
        'id_entrega': entrega.id_entrega,
        'numero_entrega': entrega.numero_entrega,
        'nombre_version_final': entrega.nombre_archivo_final,
        'tamano_version_final': entrega.tamano_archivo_final,
        'nombre_cesion': entrega.nombre_archivo_cesion,
        'tamano_cesion': entrega.tamano_archivo_cesion,
        'fecha_entrega': entrega.fecha_entrega,
    }


def datos_del_plazo(articulo):
    plazo = plazo_entrega_final(articulo)
    return {
        'fecha_inicio': plazo.fecha_inicio if plazo else None,
        'fecha_fin': plazo.fecha_fin if plazo else None,
        'abierto': plazo_entrega_final_abierto(articulo),
    }


class EntregaFinalView(APIView):
    """/api/articulos/<id>/entrega-final/ - POST entrega y GET consulta la entrega final."""

    permission_classes = [EsAutor]
    parser_classes = [MultiPartParser]

    def _articulo_del_responsable(self, request, pk):
        articulo = Articulo.objects.filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_EXISTE)
        es_responsable = AutorArticulo.objects.filter(
            id_articulo=articulo, id_usuario=request.user, es_responsable=True,
        ).exists()
        if not es_responsable:
            raise PermissionDenied(MENSAJE_SOLO_RESPONSABLE)
        return articulo

    def get(self, request, pk):
        articulo = self._articulo_del_responsable(request, pk)
        conferencia = articulo.id_conferencia
        entregas = articulo.entregas_finales.order_by('-numero_entrega')
        return Response({
            'articulo': {
                'id': articulo.pk, 'titulo': articulo.titulo, 'estado': articulo.estado_articulo,
            },
            'habilitado': articulo.habilitado and articulo_habilitado_entrega_final(articulo),
            'plazo_entrega_final': datos_del_plazo(articulo),
            'formato_transferencia_disponible': bool(conferencia.formato_transferencia_path),
            'entregas': [datos_de_entrega(entrega) for entrega in entregas],
        })

    def post(self, request, pk):
        articulo = self._articulo_del_responsable(request, pk)

        if not articulo.habilitado:
            raise ValidationError({'articulo': [MENSAJE_DESHABILITADO]})
        # SDGC-254: aval para presentación y estado habilitado para la etapa final.
        validar_articulo_habilitado_entrega_final(articulo)
        # SDGC-255: la entrega solo se acepta dentro del plazo, sin prórroga automática.
        validar_plazo_entrega_final(articulo)

        version_final = request.FILES.get(CAMPO_VERSION_FINAL)
        cesion = request.FILES.get(CAMPO_CESION)
        validar_archivos_entrega(version_final, cesion)

        with transaction.atomic():
            # Se bloquea el artículo para que dos entregas simultáneas no repitan el número.
            Articulo.objects.select_for_update().get(pk=articulo.pk)
            ultima = EntregaFinalArticulo.objects.filter(id_articulo=articulo).aggregate(
                maximo=Max('numero_entrega')
            )['maximo']
            numero = (ultima or 0) + 1
            try:
                ruta_final = subir_pdf_version_final(articulo.pk, numero, version_final.read())
                ruta_cesion = subir_pdf_cesion_firmada(articulo.pk, numero, cesion.read())
            except (StorageException, RuntimeError):
                return Response(
                    {'mensaje': MENSAJE_ERROR_STORAGE}, status=status.HTTP_502_BAD_GATEWAY,
                )
            entrega = EntregaFinalArticulo.objects.create(
                id_articulo=articulo,
                numero_entrega=numero,
                archivo_final_path=ruta_final,
                nombre_archivo_final=version_final.name,
                tamano_archivo_final=version_final.size,
                archivo_cesion_path=ruta_cesion,
                nombre_archivo_cesion=cesion.name,
                tamano_archivo_cesion=cesion.size,
                fecha_entrega=timezone.now(),
                id_usuario_carga=request.user,
            )

        return Response(
            {'mensaje': MENSAJE_ENTREGA_REGISTRADA, 'entrega': datos_de_entrega(entrega)},
            status=status.HTTP_201_CREATED,
        )
