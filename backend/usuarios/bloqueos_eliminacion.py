"""SDGC-93 (HU-005): bloqueos y decisión eliminar o desactivar un usuario.

- Con evaluaciones actuales pendientes la operación se bloquea hasta reasignarlas (CA-033A).
  Una evaluación pendiente es una asignación (ASIGNADA o ACEPTADA) de un artículo habilitado en la
  que la persona todavía no registró ninguna evaluación.
- Si la persona fue jurado antes (o tiene otro historial que el sistema debe conservar) la cuenta
  se desactiva y no se borra, para no alterar evaluaciones, avales ni relaciones históricas
  (CA-033B). Solo una cuenta sin historial se elimina físicamente.
"""
from articulos.models import AsignacionEvaluador

from .permisos_eliminacion import EliminacionBloqueada

CODIGO_EVALUACIONES_PENDIENTES = 'EVALUACIONES_PENDIENTES'
MENSAJE_EVALUACIONES_PENDIENTES = (
    'El usuario tiene evaluaciones pendientes. Reasígnalas a otro evaluador antes de eliminarlo.'
)

HISTORIAL_JURADO = 'HISTORIAL_JURADO'
HISTORIAL_ARTICULOS = 'HISTORIAL_ARTICULOS'
HISTORIAL_GESTION = 'HISTORIAL_GESTION'

# Relaciones (related_name del modelo User) que cuentan como historial, agrupadas por tipo.
RELACIONES_DE_HISTORIAL = {
    HISTORIAL_JURADO: ('asignaciones_como_evaluador',),
    HISTORIAL_ARTICULOS: (
        'articulos_registrados', 'articulos_deshabilitados', 'autorias', 'versiones_cargadas',
        'cesiones_cargadas', 'entregas_finales_cargadas',
    ),
    HISTORIAL_GESTION: ('asignaciones_realizadas', 'avales_emitidos', 'decisiones_comite'),
}


def evaluaciones_pendientes(usuario):
    """Asignaciones del usuario que todavía esperan su evaluación."""
    return (
        AsignacionEvaluador.objects
        .filter(
            id_evaluador=usuario,
            estado_asignacion__in=(
                AsignacionEvaluador.ESTADO_ASIGNADA, AsignacionEvaluador.ESTADO_ACEPTADA,
            ),
            id_articulo__habilitado=True,
            evaluaciones__isnull=True,
        )
        .select_related('id_articulo')
        .order_by('id_asignacion')
    )


def datos_de_pendientes(usuario):
    return [
        {
            'id_asignacion': asignacion.id_asignacion,
            'id_articulo': asignacion.id_articulo_id,
            'titulo': asignacion.id_articulo.titulo,
            'estado_asignacion': asignacion.estado_asignacion,
        }
        for asignacion in evaluaciones_pendientes(usuario)
    ]


def validar_sin_evaluaciones_pendientes(usuario):
    """Lanza EliminacionBloqueada (409) si hay evaluaciones pendientes por reasignar."""
    pendientes = datos_de_pendientes(usuario)
    if pendientes:
        raise EliminacionBloqueada(
            CODIGO_EVALUACIONES_PENDIENTES, MENSAJE_EVALUACIONES_PENDIENTES,
            evaluaciones_pendientes=pendientes, total_pendientes=len(pendientes),
        )


def historial_del_usuario(usuario):
    """Tipos de historial que tiene la cuenta, en orden fijo (vacío si no tiene ninguno)."""
    tipos = []
    for tipo, relaciones in RELACIONES_DE_HISTORIAL.items():
        if any(getattr(usuario, relacion).exists() for relacion in relaciones):
            tipos.append(tipo)
    return tipos


def debe_desactivarse(usuario):
    """True si la cuenta tiene historial que hay que conservar (se desactiva, no se borra)."""
    return bool(historial_del_usuario(usuario))
