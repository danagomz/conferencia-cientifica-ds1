
from datetime import date, time

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase

from articulos.models import Articulo
from .models import (
    Conferencia,
    LineaTematica,
    DiaAgenda,
    SalaAgenda,
    TipoPresentacionAgenda,
    SesionAgenda,
    PresentacionAgenda,
)


class PresentacionAgendaTests(TestCase):

    def setUp(self):
        self.usuario = User.objects.create_user(
            username='autor_prueba',
            password='prueba123'
        )

        self.conferencia = Conferencia.objects.create(
            nombre='Congreso de prueba',
            edicion='2027',
            descripcion='Conferencia de prueba',
            fecha_inicio=date(2027, 3, 1),
            fecha_fin=date(2027, 3, 3),
            zona_horaria='America/Bogota',
        )

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='Inteligencia artificial',
            descripcion='Línea de prueba',
        )

        self.dia = DiaAgenda.objects.create(
            id_conferencia=self.conferencia,
            fecha=date(2027, 3, 1),
            orden=1,
        )

        self.sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala principal',
            capacidad=100,
        )

        self.tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Presentación estándar',
            duracion_minutos=30,
        )

        self.sesion = SesionAgenda.objects.create(
            id_dia=self.dia,
            id_sala=self.sala,
            id_linea=self.linea,
            id_tipo_presentacion=self.tipo,
            hora_inicio=time(9, 0),
            hora_fin=time(10, 0),
        )

    def crear_articulo(self, titulo):
        return Articulo.objects.create(
            id_conferencia=self.conferencia,
            id_linea=self.linea,
            id_usuario_registra=self.usuario,
            titulo=titulo,
            resumen='Resumen de prueba',
            palabras_clave='prueba, agenda',
            estado_articulo='CON_AVAL_PRESENTACION',
            habilitado=True,
        )

    def test_crear_presentacion_en_sesion(self):
        articulo = self.crear_articulo('Artículo uno')

        presentacion = PresentacionAgenda.objects.create(
            id_sesion=self.sesion,
            id_articulo=articulo,
            orden=1,
            hora_inicio=time(9, 0),
            hora_fin=time(9, 30),
        )

        self.assertEqual(presentacion.id_sesion, self.sesion)
        self.assertEqual(presentacion.id_articulo, articulo)
        self.assertEqual(presentacion.orden, 1)
        self.assertEqual(presentacion.hora_inicio, time(9, 0))
        self.assertEqual(presentacion.hora_fin, time(9, 30))

    def test_no_permite_repetir_articulo_en_agenda(self):
        articulo = self.crear_articulo('Artículo uno')

        PresentacionAgenda.objects.create(
            id_sesion=self.sesion,
            id_articulo=articulo,
            orden=1,
            hora_inicio=time(9, 0),
            hora_fin=time(9, 30),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PresentacionAgenda.objects.create(
                    id_sesion=self.sesion,
                    id_articulo=articulo,
                    orden=2,
                    hora_inicio=time(9, 30),
                    hora_fin=time(10, 0),
                )

    def test_no_permite_repetir_orden_en_sesion(self):
        articulo_uno = self.crear_articulo('Artículo uno')
        articulo_dos = self.crear_articulo('Artículo dos')

        PresentacionAgenda.objects.create(
            id_sesion=self.sesion,
            id_articulo=articulo_uno,
            orden=1,
            hora_inicio=time(9, 0),
            hora_fin=time(9, 30),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PresentacionAgenda.objects.create(
                    id_sesion=self.sesion,
                    id_articulo=articulo_dos,
                    orden=1,
                    hora_inicio=time(9, 30),
                    hora_fin=time(10, 0),
                )
