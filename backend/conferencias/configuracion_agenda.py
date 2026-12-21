"""HU-022: configuración de la agenda de una conferencia (días, horario, salas y descansos).

GET  /api/conferencias/<id_conferencia>/configuracion-agenda/
PUT  /api/conferencias/<id_conferencia>/configuracion-agenda/
POST /api/conferencias/<id_conferencia>/configuracion-agenda/regenerar-sesiones/
(administrador o comité científico)

El PUT guarda la configuración completa y reconstruye las sesiones con esos valores:
cada día y sala se divide en bloques entre los descansos y a cada bloque se le asigna una línea
temática según los artículos con aval que esperan lugar. Después se genera la propuesta con
`generar-agenda`. Una agenda ya publicada no se puede cambiar (409).

Si ya hay presentaciones programadas, cambiar la configuración las borra: el PUT y el POST
responden 409 hasta que se envíe `reemplazar_propuesta: true`.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.models import Articulo
from usuarios.permissions import EsAdminOComite

from .models import (
    ConfiguracionAgenda, Conferencia, DescansoAgenda, DiaAgenda, LineaTematica,
    PresentacionAgenda, SalaAgenda, SesionAgenda, TipoPresentacionAgenda,
)

CAPACIDAD_SALA_PREDETERMINADA = 100
DURACION_PRESENTACION_PREDETERMINADA = 30
DURACION_PRESENTACION_MAXIMA = 240
NOMBRE_TIPO_PRESENTACION = 'Estándar'

MENSAJE_AGENDA_PUBLICADA = 'La agenda ya fue publicada y no se puede modificar.'
MENSAJE_HAY_PRESENTACIONES = (
    'La agenda ya tiene presentaciones programadas. Cambiar la configuración las borra y '
    'hay que generar la propuesta de nuevo. Envía reemplazar_propuesta en true para continuar.'
)


class AgendaPublicadaConfiguracionError(Exception):
    pass


class PropuestaExistenteError(Exception):
    def __init__(self, total):
        super().__init__(MENSAJE_HAY_PRESENTACIONES)
        self.total = total


# ---------- utilidades de hora ----------

def _a_datetime(hora):
    return datetime.combine(date.min, hora)


def _sumar_minutos(hora, minutos):
    return (_a_datetime(hora) + timedelta(minutes=minutos)).time()


def _minutos_entre(inicio, fin):
    return int((_a_datetime(fin) - _a_datetime(inicio)).total_seconds() // 60)


def _hora(valor):
    return valor.strftime('%H:%M')


def _leer_hora(valor, campo):
    if isinstance(valor, time):
        return valor
    if isinstance(valor, str):
        for formato in ('%H:%M', '%H:%M:%S'):
            try:
                return datetime.strptime(valor.strip(), formato).time()
            except ValueError:
                continue
    raise ValidationError({campo: ['Indica una hora válida con formato HH:MM.']})


def _leer_fecha(valor, campo):
    if isinstance(valor, date) and not isinstance(valor, datetime):
        return valor
    if isinstance(valor, str):
        try:
            return datetime.strptime(valor.strip(), '%Y-%m-%d').date()
        except ValueError:
            pass
    raise ValidationError({campo: ['Indica una fecha válida con formato AAAA-MM-DD.']})


def _leer_entero(valor, campo, minimo, maximo=None):
    if isinstance(valor, bool):
        valor = None
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        raise ValidationError({campo: ['Indica un número entero.']})
    if numero < minimo or (maximo is not None and numero > maximo):
        limite = f'entre {minimo} y {maximo}' if maximo is not None else f'mayor o igual a {minimo}'
        raise ValidationError({campo: [f'Debe ser {limite}.']})
    return numero


def _lista(datos, campo):
    valor = datos.get(campo)
    if not isinstance(valor, list):
        raise ValidationError({campo: ['Envía una lista.']})
    return valor


# ---------- validación de la entrada ----------

def validar_configuracion(datos, conferencia):
    """Convierte y valida el cuerpo del PUT. Lanza ValidationError {campo: [mensaje]}."""
    if not isinstance(datos, dict):
        raise ValidationError({'detail': 'Envía un objeto JSON.'})

    inicio = _leer_hora(datos.get('hora_inicio_jornada'), 'hora_inicio_jornada')
    fin = _leer_hora(datos.get('hora_fin_jornada'), 'hora_fin_jornada')
    if fin <= inicio:
        raise ValidationError({'hora_fin_jornada': ['Debe ser posterior a la hora de inicio.']})

    duracion = _leer_entero(
        datos.get('duracion_presentacion_minutos', DURACION_PRESENTACION_PREDETERMINADA),
        'duracion_presentacion_minutos', 1, DURACION_PRESENTACION_MAXIMA,
    )
    if _minutos_entre(inicio, fin) < duracion:
        raise ValidationError({
            'duracion_presentacion_minutos': ['La jornada es más corta que una presentación.'],
        })

    fechas = []
    for elemento in _lista(datos, 'dias'):
        valor = elemento.get('fecha') if isinstance(elemento, dict) else elemento
        fecha = _leer_fecha(valor, 'dias')
        if not conferencia.fecha_inicio <= fecha <= conferencia.fecha_fin:
            raise ValidationError({'dias': [
                f'El día {fecha.isoformat()} está fuera de las fechas de la conferencia '
                f'({conferencia.fecha_inicio.isoformat()} a {conferencia.fecha_fin.isoformat()}).'
            ]})
        if fecha in fechas:
            raise ValidationError({'dias': [f'El día {fecha.isoformat()} está repetido.']})
        fechas.append(fecha)
    if not fechas:
        raise ValidationError({'dias': ['Agrega al menos un día.']})

    salas = []
    nombres = set()
    for elemento in _lista(datos, 'salas'):
        if isinstance(elemento, str):
            elemento = {'nombre': elemento}
        if not isinstance(elemento, dict):
            raise ValidationError({'salas': ['Cada sala debe tener un nombre.']})
        nombre = str(elemento.get('nombre') or '').strip()
        if not nombre:
            raise ValidationError({'salas': ['Todas las salas deben tener nombre.']})
        if len(nombre) > 100:
            raise ValidationError({'salas': [f'El nombre «{nombre[:20]}…» supera 100 caracteres.']})
        if nombre.lower() in nombres:
            raise ValidationError({'salas': [f'La sala «{nombre}» está repetida.']})
        nombres.add(nombre.lower())
        capacidad = elemento.get('capacidad')
        salas.append({
            'nombre': nombre,
            'capacidad': None if capacidad in (None, '') else
            _leer_entero(capacidad, 'salas', 1),
        })
    if not salas:
        raise ValidationError({'salas': ['Agrega al menos una sala.']})

    descansos = []
    for elemento in datos.get('descansos') or []:
        if not isinstance(elemento, dict):
            raise ValidationError({'descansos': ['Cada descanso debe tener hora y duración.']})
        hora = _leer_hora(elemento.get('hora_inicio', elemento.get('hora')), 'descansos')
        minutos = _leer_entero(
            elemento.get('duracion_minutos', elemento.get('duracion')), 'descansos', 1,
        )
        fin_descanso_dt = _a_datetime(hora) + timedelta(minutes=minutos)
        if fin_descanso_dt.date() != date.min:
            raise ValidationError({'descansos': ['Un descanso no puede pasar de la medianoche.']})
        hora_fin = fin_descanso_dt.time()
        if hora < inicio or hora_fin > fin:
            raise ValidationError({'descansos': [
                f'El descanso de las {_hora(hora)} queda fuera de la jornada '
                f'({_hora(inicio)} a {_hora(fin)}).'
            ]})
        descansos.append({
            'nombre': str(elemento.get('nombre') or 'Descanso').strip()[:100] or 'Descanso',
            'hora_inicio': hora, 'hora_fin': hora_fin, 'duracion_minutos': minutos,
        })
    descansos.sort(key=lambda d: d['hora_inicio'])
    for anterior, actual in zip(descansos, descansos[1:]):
        if actual['hora_inicio'] < anterior['hora_fin']:
            raise ValidationError({'descansos': [
                f'Los descansos de las {_hora(anterior["hora_inicio"])} y las '
                f'{_hora(actual["hora_inicio"])} se cruzan.'
            ]})

    return {
        'hora_inicio_jornada': inicio, 'hora_fin_jornada': fin, 'duracion': duracion,
        'fechas': sorted(fechas), 'salas': salas, 'descansos': descansos,
        'reemplazar_propuesta': datos.get('reemplazar_propuesta') is True,
    }


# ---------- bloques y reparto de líneas ----------

def bloques_de_jornada(inicio, fin, descansos, duracion):
    """Franjas de la jornada entre descansos en las que cabe al menos una presentación.

    `descansos` es una lista de (hora_inicio, hora_fin) ordenada. Devuelve [(inicio, fin)].
    """
    bloques = []
    cursor = inicio
    for descanso_inicio, descanso_fin in descansos:
        if descanso_inicio > cursor:
            bloques.append((cursor, descanso_inicio))
        cursor = max(cursor, descanso_fin)
    if fin > cursor:
        bloques.append((cursor, fin))
    return [(a, b) for a, b in bloques if _minutos_entre(a, b) >= duracion]


def repartir_lineas(bloques, demanda, capacidad_de_bloque):
    """Asigna una línea a cada bloque, empezando por la línea con más artículos pendientes.

    `bloques` es una lista ordenada de claves; `demanda` {id_linea: artículos por ubicar};
    `capacidad_de_bloque(bloque)` da cuántas presentaciones caben. Devuelve {bloque: id_linea};
    los bloques que sobran quedan sin línea.
    """
    pendientes = {linea: cantidad for linea, cantidad in demanda.items() if cantidad > 0}
    asignacion = {}
    for bloque in bloques:
        if not pendientes:
            break
        linea = max(sorted(pendientes), key=lambda l: pendientes[l])
        asignacion[bloque] = linea
        pendientes[linea] -= capacidad_de_bloque(bloque)
        if pendientes[linea] <= 0:
            del pendientes[linea]
    return asignacion


def _demanda_por_linea(id_conferencia):
    demanda = defaultdict(int)
    articulos = Articulo.objects.filter(
        id_conferencia_id=id_conferencia, habilitado=True,
        estado_articulo=ESTADO_CON_AVAL_PRESENTACION,
    ).values_list('id_linea_id', flat=True)
    habilitadas = set(
        LineaTematica.objects.filter(id_conferencia_id=id_conferencia, habilitada=True)
        .values_list('id_linea', flat=True)
    )
    for id_linea in articulos:
        if id_linea in habilitadas:
            demanda[id_linea] += 1
    return demanda


def _verificar_modificable(conferencia, reemplazar):
    if conferencia.agenda_publicada:
        raise AgendaPublicadaConfiguracionError(MENSAJE_AGENDA_PUBLICADA)
    total = PresentacionAgenda.objects.filter(
        id_sesion__id_dia__id_conferencia_id=conferencia.pk
    ).count()
    if total and not reemplazar:
        raise PropuestaExistenteError(total)


def reconstruir_sesiones(conferencia):
    """Borra las sesiones y presentaciones y crea las sesiones de la configuración guardada."""
    configuracion = ConfiguracionAgenda.objects.get(id_conferencia=conferencia)
    tipo, _ = TipoPresentacionAgenda.objects.get_or_create(
        id_conferencia=conferencia, nombre=NOMBRE_TIPO_PRESENTACION,
        defaults={'duracion_minutos': DURACION_PRESENTACION_PREDETERMINADA},
    )
    duracion = tipo.duracion_minutos

    SesionAgenda.objects.filter(id_dia__id_conferencia=conferencia).delete()

    salas = list(
        SalaAgenda.objects.filter(id_conferencia=conferencia, habilitada=True).order_by('id_sala')
    )
    dias = list(DiaAgenda.objects.filter(id_conferencia=conferencia).order_by('orden'))

    plazas = []  # (día, sala, inicio, fin) en orden cronológico
    for dia in dias:
        descansos = [
            (d.hora_inicio, d.hora_fin)
            for d in DescansoAgenda.objects.filter(id_dia=dia).order_by('hora_inicio')
        ]
        bloques = bloques_de_jornada(
            configuracion.hora_inicio_jornada, configuracion.hora_fin_jornada, descansos, duracion,
        )
        for inicio, fin in bloques:
            for sala in salas:
                plazas.append((dia, sala, inicio, fin))

    asignacion = repartir_lineas(
        range(len(plazas)), _demanda_por_linea(conferencia.pk),
        lambda i: _minutos_entre(plazas[i][2], plazas[i][3]) // duracion,
    )
    sesiones = [
        SesionAgenda(
            id_dia=plazas[i][0], id_sala=plazas[i][1], id_linea_id=id_linea,
            id_tipo_presentacion=tipo, hora_inicio=plazas[i][2], hora_fin=plazas[i][3],
        )
        for i, id_linea in sorted(asignacion.items())
    ]
    SesionAgenda.objects.bulk_create(sesiones)
    return len(sesiones)


@transaction.atomic
def guardar_configuracion(conferencia, datos):
    """Guarda días, jornada, salas, descansos y tipo de presentación y reconstruye las sesiones."""
    conferencia = Conferencia.objects.select_for_update().get(pk=conferencia.pk)
    _verificar_modificable(conferencia, datos['reemplazar_propuesta'])

    ConfiguracionAgenda.objects.update_or_create(
        id_conferencia=conferencia,
        defaults={
            'hora_inicio_jornada': datos['hora_inicio_jornada'],
            'hora_fin_jornada': datos['hora_fin_jornada'],
        },
    )
    tipo, _ = TipoPresentacionAgenda.objects.get_or_create(
        id_conferencia=conferencia, nombre=NOMBRE_TIPO_PRESENTACION,
        defaults={'duracion_minutos': datos['duracion']},
    )
    tipo.duracion_minutos = datos['duracion']
    tipo.es_presentacion_larga = False
    tipo.habilitado = True
    tipo.save()

    # Los días se reemplazan completos; sus sesiones, descansos y presentaciones caen en cascada.
    DiaAgenda.objects.filter(id_conferencia=conferencia).delete()
    for orden, fecha in enumerate(datos['fechas'], start=1):
        dia = DiaAgenda.objects.create(id_conferencia=conferencia, fecha=fecha, orden=orden)
        DescansoAgenda.objects.bulk_create([
            DescansoAgenda(
                id_dia=dia, nombre=d['nombre'], hora_inicio=d['hora_inicio'], hora_fin=d['hora_fin'],
            )
            for d in datos['descansos']
        ])

    existentes = {
        s.nombre.lower(): s for s in SalaAgenda.objects.filter(id_conferencia=conferencia)
    }
    conservadas = []
    for sala_datos in datos['salas']:
        sala = existentes.get(sala_datos['nombre'].lower())
        if sala:
            sala.nombre = sala_datos['nombre']
            sala.habilitada = True
            if sala_datos['capacidad']:
                sala.capacidad = sala_datos['capacidad']
            sala.save()
        else:
            sala = SalaAgenda.objects.create(
                id_conferencia=conferencia, nombre=sala_datos['nombre'],
                capacidad=sala_datos['capacidad'] or CAPACIDAD_SALA_PREDETERMINADA,
            )
        conservadas.append(sala.pk)
    # Las sesiones ya se borraron con los días, así que las salas que sobran se pueden quitar.
    SalaAgenda.objects.filter(id_conferencia=conferencia).exclude(pk__in=conservadas).delete()

    return reconstruir_sesiones(conferencia)


@transaction.atomic
def regenerar_sesiones(conferencia, reemplazar_propuesta):
    conferencia = Conferencia.objects.select_for_update().get(pk=conferencia.pk)
    _verificar_modificable(conferencia, reemplazar_propuesta)
    if not ConfiguracionAgenda.objects.filter(id_conferencia=conferencia).exists():
        raise ValidationError({'detail': 'Guarda primero la configuración de la agenda.'})
    return reconstruir_sesiones(conferencia)


# ---------- lectura ----------

def leer_configuracion(conferencia):
    configuracion = ConfiguracionAgenda.objects.filter(id_conferencia=conferencia).first()
    tipo = TipoPresentacionAgenda.objects.filter(
        id_conferencia=conferencia, nombre=NOMBRE_TIPO_PRESENTACION,
    ).first()
    dias = list(DiaAgenda.objects.filter(id_conferencia=conferencia).order_by('orden'))
    descansos = []
    if dias:
        descansos = [
            {
                'nombre': d.nombre, 'hora_inicio': _hora(d.hora_inicio),
                'duracion_minutos': _minutos_entre(d.hora_inicio, d.hora_fin),
            }
            for d in DescansoAgenda.objects.filter(id_dia=dias[0]).order_by('hora_inicio')
        ]
    return {
        'id_conferencia': conferencia.pk,
        'configurada': configuracion is not None,
        'agenda_publicada': conferencia.agenda_publicada,
        'hora_inicio_jornada': _hora(configuracion.hora_inicio_jornada) if configuracion else None,
        'hora_fin_jornada': _hora(configuracion.hora_fin_jornada) if configuracion else None,
        'duracion_presentacion_minutos': (
            tipo.duracion_minutos if tipo else DURACION_PRESENTACION_PREDETERMINADA
        ),
        'dias': [{'id_dia': d.id_dia, 'fecha': d.fecha.isoformat(), 'orden': d.orden} for d in dias],
        'salas': [
            {'id_sala': s.id_sala, 'nombre': s.nombre, 'capacidad': s.capacidad}
            for s in SalaAgenda.objects.filter(id_conferencia=conferencia, habilitada=True)
            .order_by('id_sala')
        ],
        'descansos': descansos,
        'total_sesiones': SesionAgenda.objects.filter(id_dia__id_conferencia=conferencia).count(),
        'total_presentaciones': PresentacionAgenda.objects.filter(
            id_sesion__id_dia__id_conferencia=conferencia
        ).count(),
    }


# ---------- vistas ----------

def _respuesta_conflicto(error):
    if isinstance(error, AgendaPublicadaConfiguracionError):
        return Response({'error': str(error)}, status=status.HTTP_409_CONFLICT)
    return Response(
        {'error': str(error), 'presentaciones_existentes': error.total},
        status=status.HTTP_409_CONFLICT,
    )


class ConfiguracionAgendaView(APIView):
    permission_classes = [IsAuthenticated, EsAdminOComite]

    def get(self, request, id_conferencia):
        conferencia = get_object_or_404(Conferencia, id_conferencia=id_conferencia)
        return Response(leer_configuracion(conferencia))

    def put(self, request, id_conferencia):
        conferencia = get_object_or_404(Conferencia, id_conferencia=id_conferencia)
        datos = validar_configuracion(request.data, conferencia)
        try:
            total_sesiones = guardar_configuracion(conferencia, datos)
        except (AgendaPublicadaConfiguracionError, PropuestaExistenteError) as error:
            return _respuesta_conflicto(error)
        respuesta = leer_configuracion(conferencia)
        respuesta['mensaje'] = 'Configuración de agenda guardada correctamente.'
        respuesta['sesiones_creadas'] = total_sesiones
        return Response(respuesta)


class RegenerarSesionesAgendaView(APIView):
    permission_classes = [IsAuthenticated, EsAdminOComite]

    def post(self, request, id_conferencia):
        conferencia = get_object_or_404(Conferencia, id_conferencia=id_conferencia)
        reemplazar = request.data.get('reemplazar_propuesta') is True
        try:
            total_sesiones = regenerar_sesiones(conferencia, reemplazar)
        except (AgendaPublicadaConfiguracionError, PropuestaExistenteError) as error:
            return _respuesta_conflicto(error)
        respuesta = leer_configuracion(conferencia)
        respuesta['mensaje'] = 'Sesiones regeneradas con la configuración guardada.'
        respuesta['sesiones_creadas'] = total_sesiones
        return Response(respuesta)
