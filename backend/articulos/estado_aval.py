"""Actualización del estado del artículo según los avales de presentación."""

from .models import Aval


ESTADO_CON_AVAL_PRESENTACION = 'CON AVAL PARA PRESENTACIÓN'


def actualizar_estado_por_avales(version):
    """
    Actualiza el estado del artículo cuando una versión corregida
    tiene al menos dos avales favorables de evaluadores distintos.

    Retorna True si actualizó el estado; False en caso contrario.
    """

    # Los avales de presentación se emiten sobre versiones corregidas.
    if version.tipo_version != 'CORREGIDA':
        return False

    # Contar evaluadores diferentes con aval favorable de presentación
    # para esta misma versión.
    cantidad_evaluadores_favorables = (
        Aval.objects.filter(
            id_version=version,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
        )
        .values('id_usuario_emite')
        .distinct()
        .count()
    )

    if cantidad_evaluadores_favorables < 2:
        return False

    articulo = version.id_articulo

    if not articulo.habilitado:
        return False
    if articulo.estado_articulo == ESTADO_CON_AVAL_PRESENTACION:
        return False

    articulo.estado_articulo = ESTADO_CON_AVAL_PRESENTACION
    articulo.save(update_fields=['estado_articulo'])

    return True
