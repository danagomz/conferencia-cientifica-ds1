"""SDGC-287 (HU-033): mensaje del recordatorio al evaluador.

El correo solo lleva el artículo que el evaluador debe evaluar y la fecha límite de evaluación
(CA-257, CA-261). Nunca incluye autores ni datos de otros jurados.
"""
from zoneinfo import ZoneInfo

FORMATO_FECHA = '%d/%m/%Y %H:%M'


def fecha_limite_local(conferencia, fecha_limite):
    """Fecha límite en la zona horaria de la conferencia (UTC si la zona no es válida)."""
    try:
        zona = ZoneInfo(conferencia.zona_horaria)
    except Exception:
        zona = ZoneInfo('UTC')
    return fecha_limite.astimezone(zona)


def asunto_recordatorio(articulo):
    return f'Recordatorio: evaluación pendiente del artículo "{articulo.titulo}"'


def cuerpo_recordatorio(asignacion, fecha_limite):
    articulo = asignacion.id_articulo
    evaluador = asignacion.id_evaluador
    nombre = (evaluador.first_name or '').strip() or evaluador.get_username()
    limite = fecha_limite_local(articulo.id_conferencia, fecha_limite).strftime(FORMATO_FECHA)
    return (
        f'Hola {nombre},\n\n'
        f'Te recordamos que tienes pendiente la evaluación '
        f'del artículo "{articulo.titulo}".\n\n'
        f'La fecha límite para registrar tu evaluación es '
        f'el {limite} '
        f'({articulo.id_conferencia.zona_horaria}).\n\n'
        'Ingresa al Sistema de Gestión de Conferencias '
        'para completar tu evaluación antes del vencimiento.\n\n'
        'Saludos,\n'
        'Sistema de Gestión de Conferencias'
    )