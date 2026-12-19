"""SDGC-367 (HU-029): consultas de asignaciones y evaluaciones del proceso de revisión.

Entregan los datos base del indicador de revisión (definiciones en
`docs/SDGC-365-metricas-revision.md`) distinguiendo lo pendiente de lo completado; los porcentajes
y el estado general de avance se calculan aparte (SDGC-369) sobre estos conteos.

- Solo cuentan asignaciones `ASIGNADA` o `ACEPTADA` de artículos habilitados.
- Completada: la asignación tiene al menos una evaluación `REGISTRADA`.
- Pendiente: no tiene ninguna. Se separa en «por aceptar» (`ASIGNADA`) y «aceptada sin evaluar»
  (`ACEPTADA`). La regla es la misma de `usuarios.bloqueos_eliminacion` (SDGC-93).
- Una asignación con dos evaluaciones (versión original y corregida) cuenta una vez como completada
  y dos veces en `evaluaciones_registradas`.
- No se consulta ni se devuelve nada que identifique a los evaluadores.
"""
from django.db.models import Count, Exists, OuterRef, Q

from conferencias.models import Conferencia

from .evaluaciones import DECISION_ACEPTAR, DECISION_RECHAZAR, ESTADO_REGISTRADA
from .models import AsignacionEvaluador, Evaluacion

ESTADOS_ASIGNACION = (AsignacionEvaluador.ESTADO_ASIGNADA, AsignacionEvaluador.ESTADO_ACEPTADA)


def asignaciones_de_revision(id_conferencia=None):
    """Asignaciones vigentes de artículos habilitados, con la marca `completada`."""
    registradas = Evaluacion.objects.filter(
        id_asignacion=OuterRef('pk'), estado_evaluacion=ESTADO_REGISTRADA,
    )
    asignaciones = (
        AsignacionEvaluador.objects
        .filter(id_articulo__habilitado=True, estado_asignacion__in=ESTADOS_ASIGNACION)
        .annotate(completada=Exists(registradas))
    )
    if id_conferencia is not None:
        asignaciones = asignaciones.filter(id_articulo__id_conferencia=id_conferencia)
    return asignaciones


def asignaciones_completadas(id_conferencia=None):
    return asignaciones_de_revision(id_conferencia).filter(completada=True)


def asignaciones_pendientes(id_conferencia=None):
    return asignaciones_de_revision(id_conferencia).filter(completada=False)


def _fila_vacia(conferencia):
    return {
        'id_conferencia': conferencia.pk,
        'nombre': conferencia.nombre,
        'edicion': conferencia.edicion,
        'asignaciones_total': 0,
        'pendientes_por_aceptar': 0,
        'aceptadas_sin_evaluar': 0,
        'completadas': 0,
        'evaluaciones_registradas': 0,
        'decisiones_aceptar': 0,
        'decisiones_rechazar': 0,
        'articulos_con_asignaciones': 0,
    }


def conteos_revision_por_conferencia(id_conferencia=None):
    """Una fila por conferencia (todas, o solo la indicada) con los conteos de la revisión.

    Las conferencias sin asignaciones aparecen con ceros, para que el dashboard pueda mostrar el
    estado vacío.
    """
    conferencias = Conferencia.objects.order_by('pk')
    if id_conferencia is not None:
        conferencias = conferencias.filter(pk=id_conferencia)
    filas = {c.pk: _fila_vacia(c) for c in conferencias}

    registrada = Q(evaluaciones__estado_evaluacion=ESTADO_REGISTRADA)
    agregados = (
        asignaciones_de_revision(id_conferencia)
        .order_by()
        .values('id_articulo__id_conferencia')
        .annotate(
            total=Count('pk', distinct=True),
            asignadas=Count('pk', filter=Q(estado_asignacion=AsignacionEvaluador.ESTADO_ASIGNADA), distinct=True),
            asignadas_completadas=Count(
                'pk',
                filter=Q(estado_asignacion=AsignacionEvaluador.ESTADO_ASIGNADA) & registrada,
                distinct=True,
            ),
            aceptadas=Count('pk', filter=Q(estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA), distinct=True),
            aceptadas_completadas=Count(
                'pk',
                filter=Q(estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA) & registrada,
                distinct=True,
            ),
            completadas=Count('pk', filter=registrada, distinct=True),
            n_evaluaciones=Count('evaluaciones__id_evaluacion', filter=registrada, distinct=True),
            aceptar=Count(
                'evaluaciones__id_evaluacion',
                filter=registrada & Q(evaluaciones__decision=DECISION_ACEPTAR),
                distinct=True,
            ),
            rechazar=Count(
                'evaluaciones__id_evaluacion',
                filter=registrada & Q(evaluaciones__decision=DECISION_RECHAZAR),
                distinct=True,
            ),
            articulos=Count('id_articulo', distinct=True),
        )
    )
    for fila in agregados:
        destino = filas.get(fila['id_articulo__id_conferencia'])
        if destino is None:
            continue
        destino.update({
            'asignaciones_total': fila['total'],
            'pendientes_por_aceptar': fila['asignadas'] - fila['asignadas_completadas'],
            'aceptadas_sin_evaluar': fila['aceptadas'] - fila['aceptadas_completadas'],
            'completadas': fila['completadas'],
            'evaluaciones_registradas': fila['n_evaluaciones'],
            'decisiones_aceptar': fila['aceptar'],
            'decisiones_rechazar': fila['rechazar'],
            'articulos_con_asignaciones': fila['articulos'],
        })
    return list(filas.values())
