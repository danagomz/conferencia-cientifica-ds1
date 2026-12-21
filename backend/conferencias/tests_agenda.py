
from datetime import date, time

from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import (
    Conferencia,
    LineaTematica,
    ConfiguracionAgenda,
    DiaAgenda,
    DescansoAgenda,
    SalaAgenda,
    TipoPresentacionAgenda,
    SesionAgenda,
)


class EstructuraAgendaTests(TestCase):

    def setUp(self):
        self.conferencia = Conferencia.objects.create(
            nombre='Congreso de Tecnología',
            edicion='2027',
            descripcion='Conferencia de prueba',
            fecha_inicio=date(2027, 3, 1),
            fecha_fin=date(2027, 3, 3),
            zona_horaria='America/Bogota',
        )

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='Inteligencia artificial',
            descripcion='IA y aprendizaje automático',
        )

    def test_crear_configuracion_de_agenda(self):
        configuracion = ConfiguracionAgenda.objects.create(
            id_conferencia=self.conferencia,
            hora_inicio_jornada=time(8, 0),
            hora_fin_jornada=time(18, 0),
        )

        self.assertEqual(
            configuracion.id_conferencia,
            self.conferencia
        )
        self.assertEqual(
            configuracion.hora_inicio_jornada,
            time(8, 0)
        )

    def test_conferencia_solo_tiene_una_configuracion(self):
        ConfiguracionAgenda.objects.create(
            id_conferencia=self.conferencia,
            hora_inicio_jornada=time(8, 0),
            hora_fin_jornada=time(18, 0),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ConfiguracionAgenda.objects.create(
                    id_conferencia=self.conferencia,
                    hora_inicio_jornada=time(9, 0),
                    hora_fin_jornada=time(17, 0),
                )

    def test_crear_dias_de_agenda(self):
        dia = DiaAgenda.objects.create(
            id_conferencia=self.conferencia,
            fecha=date(2027, 3, 1),
            orden=1,
        )

        self.assertEqual(dia.id_conferencia, self.conferencia)
        self.assertEqual(dia.fecha, date(2027, 3, 1))
        self.assertEqual(dia.orden, 1)

    def test_no_permite_repetir_fecha_en_conferencia(self):
        DiaAgenda.objects.create(
            id_conferencia=self.conferencia,
            fecha=date(2027, 3, 1),
            orden=1,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DiaAgenda.objects.create(
                    id_conferencia=self.conferencia,
                    fecha=date(2027, 3, 1),
                    orden=2,
                )

    def test_crear_sala_y_tipo_de_presentacion(self):
        sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala principal',
            capacidad=100,
        )

        tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Presentación larga',
            duracion_minutos=45,
        )

        self.assertEqual(sala.capacidad, 100)
        self.assertTrue(sala.habilitada)
        self.assertEqual(tipo.duracion_minutos, 45)
        self.assertTrue(tipo.habilitado)

    def test_crear_sesion_y_descanso(self):
        dia = DiaAgenda.objects.create(
            id_conferencia=self.conferencia,
            fecha=date(2027, 3, 1),
            orden=1,
        )

        sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala A',
            capacidad=80,
        )

        tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Presentación estándar',
            duracion_minutos=30,
        )

        sesion = SesionAgenda.objects.create(
            id_dia=dia,
            id_sala=sala,
            id_linea=self.linea,
            id_tipo_presentacion=tipo,
            hora_inicio=time(9, 0),
            hora_fin=time(10, 0),
        )

        descanso = DescansoAgenda.objects.create(
            id_dia=dia,
            nombre='Receso de la mañana',
            hora_inicio=time(10, 0),
            hora_fin=time(10, 30),
            descripcion='Pausa para los asistentes',
        )

        self.assertEqual(sesion.id_dia, dia)
        self.assertEqual(sesion.id_sala, sala)
        self.assertEqual(sesion.id_linea, self.linea)
        self.assertEqual(sesion.id_tipo_presentacion, tipo)

        self.assertEqual(descanso.id_dia, dia)
        self.assertEqual(descanso.nombre, 'Receso de la mañana')
