
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.db import transaction

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.queries import consultar_articulos

from .models import Conferencia, SesionAgenda, PresentacionAgenda


class AgendaPublicadaError(Exception):
    """Se intenta modificar una agenda que ya fue publicada."""


def _a_datetime(hora):
    return datetime.combine(date.min, hora)


def _obtener_espacios(sesion):
    """
    Calcula los espacios disponibles dentro de una sesión,
    sin atravesar los descansos configurados para ese día.
    """
    inicio = _a_datetime(sesion.hora_inicio)
    fin = _a_datetime(sesion.hora_fin)

    minutos = (
        45
        if sesion.id_tipo_presentacion.es_presentacion_larga
        else sesion.id_tipo_presentacion.duracion_minutos
    )

    duracion = timedelta(minutes=minutos)

    descansos = [
        (_a_datetime(d.hora_inicio), _a_datetime(d.hora_fin))
        for d in sesion.id_dia.descansos.all()
    ]

    espacios = []
    cursor = inicio

    while cursor + duracion <= fin:
        fin_presentacion = cursor + duracion

        descanso_conflictivo = next(
            (
                (inicio_descanso, fin_descanso)
                for inicio_descanso, fin_descanso in descansos
                if cursor < fin_descanso
                and fin_presentacion > inicio_descanso
            ),
            None,
        )

        if descanso_conflictivo:
            cursor = descanso_conflictivo[1]
            continue

        espacios.append((cursor.time(), fin_presentacion.time()))
        cursor = fin_presentacion

    return espacios

def _obtener_identificadores_autores(articulo):
    """
    Obtiene identificadores de todos los autores del artículo.
    Usa el usuario y el correo para reconocer autores repetidos.
    """
    identificadores = set()

    for autor in articulo.autores.all():
        if autor.id_usuario_id:
            identificadores.add(('usuario', autor.id_usuario_id))

        correo = (autor.email or '').strip().lower()

        if correo:
            identificadores.add(('email', correo))

    return identificadores


def _tiene_conflicto_autores(
    sesion,
    hora_inicio,
    hora_fin,
    identificadores_autores,
    autores_programados,
):

    """
    Comprueba si algún autor ya tiene una presentación
    que se cruce con el horario propuesto.
    """
    for programacion in autores_programados:
        if programacion['id_dia'] != sesion.id_dia_id:
            continue

        hay_cruce_horario = (
            hora_inicio < programacion['hora_fin']
            and hora_fin > programacion['hora_inicio']
        )

        if not hay_cruce_horario:
            continue

        if identificadores_autores & programacion['autores']:
            return True

    return False

@transaction.atomic
def generar_propuesta_agenda(id_conferencia):
    """
    Genera o reemplaza la propuesta de agenda de una conferencia.

    Distribuye artículos habilitados con aval de presentación
    en las sesiones configuradas para su línea temática.
    """
    conferencia = (
        Conferencia.objects
        .select_for_update()
        .get(pk=id_conferencia)
    )

    if conferencia.agenda_publicada:
        raise AgendaPublicadaError(
            'No se puede regenerar una agenda que ya fue publicada.'
        )

    sesiones = list(
        SesionAgenda.objects
        .filter(id_dia__id_conferencia_id=id_conferencia)
        .select_related(
            'id_dia',
            'id_sala',
            'id_linea',
            'id_tipo_presentacion',
        )
        .prefetch_related('id_dia__descansos')
        .order_by(
            'id_dia__orden',
            'hora_inicio',
            'id_sala_id',
            'id_sesion',
        )
    )

    articulos = list(
        consultar_articulos()
        .filter(
            id_conferencia_id=id_conferencia,
            habilitado=True,
            estado_articulo=ESTADO_CON_AVAL_PRESENTACION,
        )
        .order_by('id_articulo')
    )

    # Agrupa los artículos disponibles por línea temática.
    articulos_por_linea = defaultdict(list)

    for articulo in articulos:
        articulos_por_linea[articulo.id_linea_id].append(articulo)

    # Calcula todos los espacios disponibles de las sesiones.
    espacios_disponibles = []

    for sesion in sesiones:
        for hora_inicio, hora_fin in _obtener_espacios(sesion):
            espacios_disponibles.append({
                'sesion': sesion,
                'hora_inicio': hora_inicio,
                'hora_fin': hora_fin,
            })

    # Orden cronológico, incluyendo sesiones de salas paralelas.
    espacios_disponibles.sort(
        key=lambda espacio: (
            espacio['sesion'].id_dia.orden,
            espacio['hora_inicio'],
            espacio['sesion'].id_sala_id,
            espacio['sesion'].id_sesion,
        )
    )

    # Una regeneración reemplaza únicamente la propuesta
    # de esta conferencia.
    PresentacionAgenda.objects.filter(
        id_sesion__id_dia__id_conferencia_id=id_conferencia
    ).delete()

    orden_por_sesion = defaultdict(int)
    presentaciones = []
    articulos_asignados = []
    autores_programados = []

    # Distribuye artículos evitando cruces de autores.
    for espacio in espacios_disponibles:
        sesion = espacio['sesion']
        articulos_linea = articulos_por_linea[sesion.id_linea_id]

        indice_compatible = None
        autores_articulo = None

        for indice, articulo in enumerate(articulos_linea):
            identificadores = _obtener_identificadores_autores(
                articulo
            )

            tiene_conflicto = _tiene_conflicto_autores(
                sesion,
                espacio['hora_inicio'],
                espacio['hora_fin'],
                identificadores,
                autores_programados,
            )

            if not tiene_conflicto:
                indice_compatible = indice
                autores_articulo = identificadores
                break

        if indice_compatible is None:
            continue

        articulo = articulos_linea.pop(indice_compatible)

        orden_por_sesion[sesion.id_sesion] += 1

        presentaciones.append(
            PresentacionAgenda(
                id_sesion=sesion,
                id_articulo=articulo,
                orden=orden_por_sesion[sesion.id_sesion],
                hora_inicio=espacio['hora_inicio'],
                hora_fin=espacio['hora_fin'],
            )
        )

        articulos_asignados.append(articulo)

        autores_programados.append({
            'id_dia': sesion.id_dia_id,
            'hora_inicio': espacio['hora_inicio'],
            'hora_fin': espacio['hora_fin'],
            'autores': autores_articulo,
        })

    PresentacionAgenda.objects.bulk_create(presentaciones)

    ids_asignados = {
        articulo.id_articulo for articulo in articulos_asignados
    }

    articulos_pendientes = [
        {
            'id': articulo.id_articulo,
            'titulo': articulo.titulo,
            'motivo': 'No hay espacio disponible en una sesión de su línea temática.',
        }
        for articulo in articulos
        if articulo.id_articulo not in ids_asignados
    ]

    return {
        'mensaje': 'Propuesta de agenda generada correctamente.',
        'total_articulos_disponibles': len(articulos),
        'total_asignados': len(articulos_asignados),
        'total_pendientes': len(articulos_pendientes),
        'articulos_asignados': [
            {
                'id': articulo.id_articulo,
                'titulo': articulo.titulo,
            }
            for articulo in articulos_asignados
        ],
        'articulos_pendientes': articulos_pendientes,
    }
