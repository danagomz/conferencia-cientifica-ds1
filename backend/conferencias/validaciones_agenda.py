"""SDGC-306 (HU-022): validar duración, descansos, capacidad y cruces de la agenda.

`problemas_agenda(id_conferencia)` revisa la agenda programada de una conferencia y devuelve la
lista de problemas (vacía si todo está bien); `validar_agenda` lanza ValidationError con esa lista
bajo el campo `agenda`. Revisa:
- duración: cada presentación dura lo que indica su tipo (45 min si es presentación larga);
- horario: la presentación queda dentro de su sesión y no cruza un descanso del día;
- capacidad: la sala de la sesión está habilitada y tiene capacidad configurada;
- cruces de sala: ninguna sesión ni presentación se solapa con otra de la misma sala y día;
- duplicados: un artículo no aparece programado más de una vez y es de esta conferencia;
- línea temática por sesión (SDGC-305).

Las funciones por pieza (`problemas_de_presentacion`, `hay_cruce`, ...) se pueden reutilizar al
editar la agenda (HU-023). Solo valida: no cambia datos.
"""
from collections import defaultdict
from datetime import date, datetime

from rest_framework.exceptions import ValidationError

from .lineas_sesion_agenda import problemas_linea_tematica_sesion
from .models import PresentacionAgenda, SesionAgenda

MINUTOS_PRESENTACION_LARGA = 45


def minutos_entre(inicio, fin):
    return int(
        (datetime.combine(date.min, fin) - datetime.combine(date.min, inicio)).total_seconds() // 60
    )


def hay_cruce(inicio_a, fin_a, inicio_b, fin_b):
    """True si dos franjas horarias se solapan (tocarse en el borde no es cruce)."""
    return inicio_a < fin_b and fin_a > inicio_b


def duracion_esperada(tipo):
    """Minutos que debe durar una presentación de este tipo."""
    return MINUTOS_PRESENTACION_LARGA if tipo.es_presentacion_larga else tipo.duracion_minutos


def problemas_de_sala(sesion):
    sala = sesion.id_sala
    problemas = []
    if not sala.habilitada:
        problemas.append(f'La sala «{sala.nombre}» no está habilitada.')
    if sala.capacidad <= 0:
        problemas.append(f'La sala «{sala.nombre}» no tiene capacidad configurada.')
    return problemas


def problemas_de_presentacion(presentacion):
    """Duración, horario dentro de la sesión y descansos de una presentación."""
    sesion = presentacion.id_sesion
    titulo = presentacion.id_articulo.titulo
    problemas = []

    if presentacion.hora_fin <= presentacion.hora_inicio:
        return [f'«{titulo}»: la hora de fin debe ser posterior a la de inicio.']

    esperada = duracion_esperada(sesion.id_tipo_presentacion)
    real = minutos_entre(presentacion.hora_inicio, presentacion.hora_fin)
    if real != esperada:
        problemas.append(f'«{titulo}» dura {real} minutos y debe durar {esperada}.')

    if presentacion.hora_inicio < sesion.hora_inicio or presentacion.hora_fin > sesion.hora_fin:
        problemas.append(f'«{titulo}» queda fuera del horario de su sesión.')

    for descanso in sesion.id_dia.descansos.all():
        if hay_cruce(
            presentacion.hora_inicio, presentacion.hora_fin,
            descanso.hora_inicio, descanso.hora_fin,
        ):
            problemas.append(f'«{titulo}» se cruza con el descanso «{descanso.nombre}».')
    return problemas


def problemas_de_duplicados(presentaciones):
    """Artículos programados más de una vez (la base ya lo impide; esto lo comprueba al editar)."""
    problemas = []
    vistos = set()
    for presentacion in presentaciones:
        if presentacion.id_articulo_id in vistos:
            problemas.append(
                f'«{presentacion.id_articulo.titulo}» está programado más de una vez.'
            )
        vistos.add(presentacion.id_articulo_id)
    return problemas


def _cruces_de_sala(sesiones, presentaciones):
    """Cruces entre sesiones y entre presentaciones de la misma sala y día."""
    problemas = []
    por_sala_dia = defaultdict(list)
    for sesion in sesiones:
        por_sala_dia[(sesion.id_sala_id, sesion.id_dia_id)].append(sesion)
    for grupo in por_sala_dia.values():
        for i, a in enumerate(grupo):
            for b in grupo[i + 1:]:
                if hay_cruce(a.hora_inicio, a.hora_fin, b.hora_inicio, b.hora_fin):
                    problemas.append(
                        f'Las sesiones {a.id_sesion} y {b.id_sesion} se cruzan en la sala '
                        f'«{a.id_sala.nombre}» el día {a.id_dia.fecha}.'
                    )

    por_sala_dia = defaultdict(list)
    for p in presentaciones:
        por_sala_dia[(p.id_sesion.id_sala_id, p.id_sesion.id_dia_id)].append(p)
    for grupo in por_sala_dia.values():
        for i, a in enumerate(grupo):
            for b in grupo[i + 1:]:
                if hay_cruce(a.hora_inicio, a.hora_fin, b.hora_inicio, b.hora_fin):
                    problemas.append(
                        f'«{a.id_articulo.titulo}» y «{b.id_articulo.titulo}» se cruzan en la '
                        f'sala «{a.id_sesion.id_sala.nombre}».'
                    )
    return problemas


def problemas_agenda(id_conferencia):
    """Lista de problemas de la agenda programada de la conferencia (vacía si está bien)."""
    sesiones = list(
        SesionAgenda.objects.filter(id_dia__id_conferencia_id=id_conferencia)
        .select_related('id_dia', 'id_sala', 'id_linea', 'id_tipo_presentacion')
        .order_by('id_dia__orden', 'hora_inicio', 'id_sesion')
    )
    presentaciones = list(
        PresentacionAgenda.objects.filter(id_sesion__id_dia__id_conferencia_id=id_conferencia)
        .select_related(
            'id_articulo', 'id_sesion__id_sala', 'id_sesion__id_dia',
            'id_sesion__id_tipo_presentacion', 'id_sesion__id_linea',
        )
        .prefetch_related('id_sesion__id_dia__descansos')
        .order_by('id_sesion__id_dia__orden', 'hora_inicio', 'id_presentacion')
    )

    problemas = []
    sesiones_con_presentaciones = {p.id_sesion_id for p in presentaciones}
    for sesion in sesiones:
        if sesion.id_sesion in sesiones_con_presentaciones:
            problemas.extend(problemas_de_sala(sesion))
        problemas.extend(problemas_linea_tematica_sesion(sesion))
    for presentacion in presentaciones:
        problemas.extend(problemas_de_presentacion(presentacion))
        if not presentacion.id_articulo.habilitado:
            problemas.append(
                f'«{presentacion.id_articulo.titulo}» está deshabilitado '
                'y no puede permanecer en la agenda.'
            )

        if presentacion.id_articulo.id_conferencia_id != int(id_conferencia):
            problemas.append(
                f'«{presentacion.id_articulo.titulo}» no pertenece a esta conferencia.'
            )

    problemas.extend(problemas_de_duplicados(presentaciones))
    problemas.extend(_cruces_de_sala(sesiones, presentaciones))
    return problemas


def validar_agenda(id_conferencia):
    """Lanza ValidationError (campo `agenda`) con todos los problemas encontrados."""
    problemas = problemas_agenda(id_conferencia)
    if problemas:
        raise ValidationError({'agenda': problemas})
