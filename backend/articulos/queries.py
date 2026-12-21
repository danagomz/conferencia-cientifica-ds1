
from django.db.models import Prefetch

from .models import (
    Articulo,
    AutorArticulo,
    AsignacionEvaluador,
    Evaluacion,
)


def consultar_articulos():
    """
    Consulta los artículos habilitados y recupera su información relacionada.
    Los autores se organizan según su orden de autoría.
    """
    autores_ordenados = AutorArticulo.objects.order_by('orden_autoria')

    return (
        Articulo.objects
        .filter(habilitado=True)
        .select_related(
            'id_conferencia',
            'id_linea',
            'id_usuario_registra'
        )
        .prefetch_related(
            Prefetch(
                'autores',
                queryset=autores_ordenados
            ),
            'versiones'
        )
        .order_by('-fecha_postulacion')
    )


def consultar_datos_articulos_dashboard():
    """
    Consulta los datos de los articulos habilitados para el dashboard.
    Incluye conferencia, estado y linea tematica.
    """
    return (
        Articulo.objects
        .filter(habilitado=True)
        .values(
            'id_articulo',
            'titulo',
            'estado_articulo',
            'id_conferencia__id_conferencia',
            'id_conferencia__nombre',
            'id_conferencia__edicion',
            'id_linea__id_linea',
            'id_linea__nombre',
        )
        .order_by(
            'id_conferencia__id_conferencia',
            'id_linea__nombre',
            'estado_articulo',
            'titulo',
        )
    )

def consultar_datos_revision_dashboard():
    """
    Consulta las asignaciones de evaluadores y sus evaluaciones
    para mostrar el progreso del proceso de revision.
    Incluye asignaciones que aun no tienen evaluaciones.
    """
    evaluaciones = (
        Evaluacion.objects
        .select_related('id_version')
        .order_by('fecha_evaluacion', 'id_evaluacion')
    )

    return (
        AsignacionEvaluador.objects
        .filter(id_articulo__habilitado=True)
        .select_related(
            'id_articulo',
            'id_articulo__id_conferencia',
            'id_evaluador',
        )
        .prefetch_related(
            Prefetch(
                'evaluaciones',
                queryset=evaluaciones,
            )
        )
        .order_by(
            'id_articulo__id_conferencia__id_conferencia',
            'id_articulo__id_articulo',
            'id_asignacion',
        )
    )
