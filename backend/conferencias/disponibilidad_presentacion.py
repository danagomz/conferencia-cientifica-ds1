"""SDGC-300 (HU-023): validar disponibilidad de sala, horario, descansos y duración.

Al editar la agenda se propone poner un artículo en una sesión (día, sala y línea temática) con
una hora de inicio y fin. Esta pieza comprueba que esa franja sea válida:
- la sesión es de la misma conferencia que el artículo,
- la sala está habilitada y tiene capacidad,
- la franja cae dentro de la sesión y de la jornada configurada,
- no cruza un descanso del día,
- dura lo que indica el tipo de presentación de la sesión (45 min si es larga),
- la sala está libre: ninguna otra presentación de la misma sala y día se solapa.

`excluir_presentacion` es la presentación que se está moviendo o editando, para que no choque
consigo misma. Solo valida (no guarda) y se conecta al guardado de cambios (SDGC-304).
"""
from rest_framework.exceptions import ValidationError

from .models import ConfiguracionAgenda, PresentacionAgenda
from .validaciones_agenda import duracion_esperada, hay_cruce, minutos_entre, problemas_de_sala


def problemas_disponibilidad(articulo, sesion, hora_inicio, hora_fin, excluir_presentacion=None):
    """Mensajes de por qué la franja no está disponible para el artículo (vacía si lo está)."""
    titulo = articulo.titulo
    problemas = []

    if sesion.id_dia.id_conferencia_id != articulo.id_conferencia_id:
        return [f'La sesión elegida no pertenece a la conferencia de «{titulo}».']

    problemas.extend(problemas_de_sala(sesion))

    if hora_fin <= hora_inicio:
        problemas.append('La hora de fin debe ser posterior a la hora de inicio.')
        return problemas

    if hora_inicio < sesion.hora_inicio or hora_fin > sesion.hora_fin:
        problemas.append(
            f'El horario queda fuera de la sesión ({sesion.hora_inicio:%H:%M}-{sesion.hora_fin:%H:%M}).'
        )

    jornada = ConfiguracionAgenda.objects.filter(
        id_conferencia_id=sesion.id_dia.id_conferencia_id
    ).first()
    if jornada and (
        hora_inicio < jornada.hora_inicio_jornada or hora_fin > jornada.hora_fin_jornada
    ):
        problemas.append('El horario queda fuera de la jornada configurada de la conferencia.')

    for descanso in sesion.id_dia.descansos.all():
        if hay_cruce(hora_inicio, hora_fin, descanso.hora_inicio, descanso.hora_fin):
            problemas.append(f'El horario se cruza con el descanso «{descanso.nombre}».')

    esperada = duracion_esperada(sesion.id_tipo_presentacion)
    real = minutos_entre(hora_inicio, hora_fin)
    if real != esperada:
        problemas.append(f'La presentación dura {real} minutos y debe durar {esperada}.')

    ocupadas = PresentacionAgenda.objects.filter(
        id_sesion__id_sala_id=sesion.id_sala_id, id_sesion__id_dia_id=sesion.id_dia_id,
    ).select_related('id_articulo')
    if excluir_presentacion is not None:
        ocupadas = ocupadas.exclude(pk=excluir_presentacion.pk)
    for otra in ocupadas:
        if hay_cruce(hora_inicio, hora_fin, otra.hora_inicio, otra.hora_fin):
            problemas.append(
                f'La sala «{sesion.id_sala.nombre}» ya está ocupada de {otra.hora_inicio:%H:%M} '
                f'a {otra.hora_fin:%H:%M} por «{otra.id_articulo.titulo}».'
            )
    return problemas


def validar_disponibilidad(articulo, sesion, hora_inicio, hora_fin, excluir_presentacion=None):
    """Lanza ValidationError (campo `horario`) con todos los problemas de la franja."""
    problemas = problemas_disponibilidad(
        articulo, sesion, hora_inicio, hora_fin, excluir_presentacion
    )
    if problemas:
        raise ValidationError({'horario': problemas})
