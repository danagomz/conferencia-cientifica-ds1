"""SDGC-247 (HU-019): consulta del comité de los avales de los evaluadores originales.

GET /api/articulos/<id>/avales/  (solo rol COMITE)

Para la versión corregida vigente del artículo devuelve:
- `evaluadores`: cada evaluador original con su estado (AVALO / PENDIENTE), decisión
  (FAVORABLE / NO_FAVORABLE), comentarios y fecha del aval.
- `totales`: favorables, no favorables, pendientes, total de evaluadores y mínimo requerido (2).
- `resultado`: EN_PROCESO, CON_AVAL_PARA_PRESENTACION, SIN_AVALES_SUFICIENTES o
  SIN_VERSION_CORREGIDA.
- `plazo_aval`: fechas y estado del plazo (SIN_CONFIGURAR, NO_INICIADO, ABIERTO, VENCIDO).

Solo lee datos: no registra avales ni cambia el estado del artículo.
"""
from django.utils import timezone
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from .aval_presentacion import version_corregida_vigente
from .decision_comite import EsComite
from .evaluadores_originales import asignaciones_de_evaluadores_originales
from .models import Aval
from .permisos_detalle import MENSAJE_NO_DISPONIBLE
from .plazo_aval import plazo_aval
from .queries import consultar_articulos
from .resultado_aval import MINIMO_AVALES_FAVORABLES

AVALO = 'AVALO'
PENDIENTE = 'PENDIENTE'

PLAZO_SIN_CONFIGURAR = 'SIN_CONFIGURAR'
PLAZO_NO_INICIADO = 'NO_INICIADO'
PLAZO_ABIERTO = 'ABIERTO'
PLAZO_VENCIDO = 'VENCIDO'

RESULTADO_EN_PROCESO = 'EN_PROCESO'
RESULTADO_CON_AVAL = 'CON_AVAL_PARA_PRESENTACION'
RESULTADO_SIN_AVALES = 'SIN_AVALES_SUFICIENTES'
RESULTADO_SIN_VERSION = 'SIN_VERSION_CORREGIDA'


def estado_del_plazo(articulo, ahora=None):
    """Datos y estado del plazo de avales; None si la conferencia no lo configuró."""
    plazo = plazo_aval(articulo)
    if plazo is None:
        return {'estado': PLAZO_SIN_CONFIGURAR, 'fecha_inicio': None, 'fecha_fin': None,
                'abierto': False}
    ahora = ahora or timezone.now()
    if ahora < plazo.fecha_inicio:
        estado = PLAZO_NO_INICIADO
    elif ahora > plazo.fecha_fin:
        estado = PLAZO_VENCIDO
    else:
        estado = PLAZO_ABIERTO
    return {
        'estado': estado,
        'fecha_inicio': plazo.fecha_inicio,
        'fecha_fin': plazo.fecha_fin,
        'abierto': estado == PLAZO_ABIERTO,
    }


def _nombre(usuario):
    nombre = f'{usuario.first_name} {usuario.last_name}'.strip()
    return nombre or usuario.email or usuario.get_username()


def determinar_resultado(favorables, pendientes, plazo_vencido):
    """Resultado general: con dos favorables pasa; sin posibilidad de llegar, no alcanza."""
    if favorables >= MINIMO_AVALES_FAVORABLES:
        return RESULTADO_CON_AVAL
    if plazo_vencido or favorables + pendientes < MINIMO_AVALES_FAVORABLES:
        return RESULTADO_SIN_AVALES
    return RESULTADO_EN_PROCESO


def resumen_avales_comite(articulo, ahora=None):
    """Arma la consulta del comité para el artículo."""
    version = version_corregida_vigente(articulo)
    plazo = estado_del_plazo(articulo, ahora)
    asignaciones = list(
        asignaciones_de_evaluadores_originales(articulo)
        .select_related('id_evaluador').order_by('id_asignacion')
    )

    avales = {}
    if version is not None:
        for aval in (
            Aval.objects.filter(id_version=version, tipo_aval=Aval.TIPO_PRESENTACION)
            .order_by('fecha_aval')
        ):
            avales[aval.id_usuario_emite_id] = aval

    evaluadores = []
    favorables = no_favorables = 0
    for asignacion in asignaciones:
        usuario = asignacion.id_evaluador
        aval = avales.get(usuario.pk)
        if aval is None:
            evaluadores.append({
                'id_usuario': usuario.pk, 'nombre': _nombre(usuario), 'email': usuario.email,
                'estado': PENDIENTE, 'decision_aval': None, 'comentarios': '', 'fecha_aval': None,
            })
            continue
        if aval.decision_aval == Aval.DECISION_FAVORABLE:
            favorables += 1
        else:
            no_favorables += 1
        evaluadores.append({
            'id_usuario': usuario.pk, 'nombre': _nombre(usuario), 'email': usuario.email,
            'estado': AVALO, 'decision_aval': aval.decision_aval,
            'comentarios': aval.comentarios, 'fecha_aval': aval.fecha_aval,
        })

    pendientes = len(asignaciones) - favorables - no_favorables
    if version is None:
        resultado = RESULTADO_SIN_VERSION
    else:
        resultado = determinar_resultado(
            favorables, pendientes, plazo['estado'] == PLAZO_VENCIDO
        )

    return {
        'articulo': {
            'id': articulo.pk, 'titulo': articulo.titulo, 'estado': articulo.estado_articulo,
        },
        'id_version_corregida': version.pk if version else None,
        'evaluadores': evaluadores,
        'totales': {
            'favorables': favorables,
            'no_favorables': no_favorables,
            'pendientes': pendientes,
            'total_evaluadores': len(asignaciones),
            'minimo_favorables': MINIMO_AVALES_FAVORABLES,
        },
        'resultado': resultado,
        'plazo_aval': plazo,
    }


class AvalesComiteView(APIView):
    """/api/articulos/<id>/avales/ - el comité consulta los avales del artículo (SDGC-247)."""

    permission_classes = [EsComite]

    def get(self, request, pk):
        articulo = consultar_articulos().filter(pk=pk).first()
        if articulo is None:
            raise NotFound(MENSAJE_NO_DISPONIBLE)
        return Response(resumen_avales_comite(articulo))
