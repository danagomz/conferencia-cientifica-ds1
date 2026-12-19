from datetime import time

from rest_framework.exceptions import ValidationError

from .conflictos_presentacion import (
    problemas_de_conflicto_en_sala, problemas_de_duplicidad, validar_sin_conflictos,
)
from .models import SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase


class ConflictosPresentacionTests(AgendaBase):
    """SDGC-302: sin duplicidad de presentación ni conflictos dentro de una sala."""

    def setUp(self):
        super().setUp()
        self.nuevo = self.articulo('Nuevo')

    def test_sin_conflictos_es_valido(self):
        validar_sin_conflictos(self.nuevo, self.sesion, time(9, 0), time(9, 30))

    def test_articulo_ya_programado_se_rechaza_como_duplicado(self):
        self.presentar(articulo=self.nuevo, inicio=time(9, 0), fin=time(9, 30))
        with self.assertRaises(ValidationError) as error:
            validar_sin_conflictos(self.nuevo, self.sesion, time(9, 30), time(10, 0))
        mensaje = error.exception.detail['articulo'][0]
        self.assertIn('ya está programado', mensaje)
        self.assertIn('Sala 1', mensaje)
        self.assertNotIn('sala', error.exception.detail)

    def test_mover_la_misma_presentacion_no_es_duplicidad(self):
        propia = self.presentar(articulo=self.nuevo, inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(problemas_de_duplicidad(self.nuevo, excluir_presentacion=propia), [])
        validar_sin_conflictos(
            self.nuevo, self.sesion, time(9, 30), time(10, 0), excluir_presentacion=propia
        )

    def test_duplicidad_en_otra_sala_tambien_cuenta(self):
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=20)
        paralela = self.crear_sesion(sala=sala2)
        self.presentar(articulo=self.nuevo, sesion=paralela, inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(len(problemas_de_duplicidad(self.nuevo)), 1)

    def test_conflicto_con_otra_presentacion_de_la_sala(self):
        self.presentar(articulo=self.articulo('Ocupa'), inicio=time(9, 0), fin=time(9, 30))
        with self.assertRaises(ValidationError) as error:
            validar_sin_conflictos(self.nuevo, self.sesion, time(9, 15), time(9, 45))
        self.assertIn('conflicto en la sala «Sala 1» con «Ocupa»', error.exception.detail['sala'][0])
        self.assertNotIn('articulo', error.exception.detail)

    def test_presentaciones_pegadas_no_son_conflicto(self):
        self.presentar(articulo=self.articulo('Ocupa'), inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(
            problemas_de_conflicto_en_sala(self.sesion, time(9, 30), time(10, 0)), []
        )

    def test_conflicto_con_presentacion_de_otra_sesion_de_la_misma_sala(self):
        # Sesión que no cruza horario con la nuestra pero cuya presentación sí invade la franja.
        otra = self.crear_sesion(inicio=time(10, 0), fin=time(11, 0))
        self.presentar(articulo=self.articulo('Invade'), sesion=otra, inicio=time(9, 45), fin=time(10, 15))
        problemas = problemas_de_conflicto_en_sala(self.sesion, time(9, 30), time(10, 0))
        self.assertTrue(any('Invade' in p for p in problemas))

    def test_sesion_que_se_cruza_con_otra_de_la_misma_sala(self):
        self.crear_sesion(inicio=time(9, 30), fin=time(10, 30))
        problemas = problemas_de_conflicto_en_sala(self.sesion, time(9, 0), time(9, 30))
        self.assertTrue(any('se cruza con otra sesión' in p for p in problemas))

    def test_salas_paralelas_no_entran_en_conflicto(self):
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=20)
        paralela = self.crear_sesion(sala=sala2)
        self.presentar(articulo=self.articulo('En sala 1'), inicio=time(9, 0), fin=time(9, 30))
        validar_sin_conflictos(self.nuevo, paralela, time(9, 0), time(9, 30))

    def test_duplicidad_y_conflicto_se_informan_juntos(self):
        self.presentar(articulo=self.nuevo, inicio=time(9, 0), fin=time(9, 30))
        otro = self.articulo('Otro')
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=20)
        paralela = self.crear_sesion(sala=sala2)
        self.presentar(articulo=otro, sesion=paralela, inicio=time(9, 0), fin=time(9, 30))
        with self.assertRaises(ValidationError) as error:
            validar_sin_conflictos(self.nuevo, paralela, time(9, 0), time(9, 30))
        self.assertIn('articulo', error.exception.detail)
        self.assertIn('sala', error.exception.detail)

    def test_solo_valida_no_guarda(self):
        from .models import PresentacionAgenda
        validar_sin_conflictos(self.nuevo, self.sesion, time(9, 0), time(9, 30))
        self.assertEqual(PresentacionAgenda.objects.count(), 0)
