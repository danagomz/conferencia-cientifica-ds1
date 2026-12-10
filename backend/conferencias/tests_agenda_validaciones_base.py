"""Base compartida por las pruebas de validación y publicación de agenda (SDGC-305, 306, 385)."""
from datetime import date, time

from rest_framework.test import APITestCase

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.tests_consulta import crear_articulo

from .models import (
    DescansoAgenda, DiaAgenda, LineaTematica, PresentacionAgenda, SalaAgenda, SesionAgenda,
    TipoPresentacionAgenda,
)
from .tests_lineas import crear_conferencia, usuario_con_rol


class AgendaBase(APITestCase):
    """Conferencia con un día, una sala, una línea y una sesión 9:00-10:00 de 30 min."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.otra_linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='Redes')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.dia = DiaAgenda.objects.create(id_conferencia=self.conf, fecha=date(2027, 3, 1), orden=1)
        self.sala = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 1', capacidad=50)
        self.tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=self.conf, nombre='Estándar', duracion_minutos=30,
        )
        self.sesion = self.crear_sesion()

    def crear_sesion(self, inicio=time(9, 0), fin=time(10, 0), sala=None, linea=None, tipo=None,
                     dia=None):
        return SesionAgenda.objects.create(
            id_dia=dia or self.dia, id_sala=sala or self.sala, id_linea=linea or self.linea,
            id_tipo_presentacion=tipo or self.tipo, hora_inicio=inicio, hora_fin=fin,
        )

    def articulo(self, titulo='Artículo', linea=None, conf=None, **extra):
        return crear_articulo(
            conf or self.conf, linea or self.linea, self.autor, titulo=titulo,
            estado=extra.pop('estado', ESTADO_CON_AVAL_PRESENTACION), **extra,
        )

    def presentar(self, articulo=None, sesion=None, inicio=time(9, 0), fin=time(9, 30), orden=None):
        sesion = sesion or self.sesion
        orden = orden or (PresentacionAgenda.objects.filter(id_sesion=sesion).count() + 1)
        return PresentacionAgenda.objects.create(
            id_sesion=sesion, id_articulo=articulo or self.articulo(f'Art {orden}-{sesion.pk}'),
            orden=orden, hora_inicio=inicio, hora_fin=fin,
        )

    def descanso(self, inicio, fin, nombre='Café'):
        return DescansoAgenda.objects.create(
            id_dia=self.dia, nombre=nombre, hora_inicio=inicio, hora_fin=fin,
        )
