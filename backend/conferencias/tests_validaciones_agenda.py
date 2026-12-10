from datetime import time

from rest_framework.exceptions import ValidationError

from .models import PresentacionAgenda, SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .validaciones_agenda import (
    duracion_esperada, hay_cruce, problemas_agenda, problemas_de_duplicados, validar_agenda,
)


class ValidacionesAgendaTests(AgendaBase):
    """SDGC-306: duración, descansos, capacidad y cruces de la agenda."""

    def problemas(self):
        return problemas_agenda(self.conf.pk)

    def test_agenda_correcta_no_tiene_problemas(self):
        self.presentar(inicio=time(9, 0), fin=time(9, 30))
        self.presentar(inicio=time(9, 30), fin=time(10, 0))
        self.assertEqual(self.problemas(), [])
        validar_agenda(self.conf.pk)

    def test_agenda_vacia_no_tiene_problemas(self):
        self.assertEqual(self.problemas(), [])

    def test_hay_cruce_no_cuenta_el_borde(self):
        self.assertTrue(hay_cruce(time(9), time(10), time(9, 30), time(10, 30)))
        self.assertFalse(hay_cruce(time(9), time(10), time(10), time(11)))

    def test_duracion_distinta_a_la_del_tipo(self):
        self.presentar(inicio=time(9, 0), fin=time(9, 20))
        problemas = self.problemas()
        self.assertEqual(len(problemas), 1)
        self.assertIn('dura 20 minutos y debe durar 30', problemas[0])

    def test_presentacion_larga_dura_45_minutos(self):
        self.tipo.es_presentacion_larga = True
        self.tipo.duracion_minutos = 60
        self.tipo.save()
        self.assertEqual(duracion_esperada(self.tipo), 45)
        self.presentar(inicio=time(9, 0), fin=time(9, 45))
        self.assertEqual(self.problemas(), [])
        self.presentar(inicio=time(9, 0), fin=time(10, 0))
        self.assertTrue(any('debe durar 45' in p for p in self.problemas()))

    def test_hora_fin_antes_del_inicio(self):
        self.presentar(inicio=time(9, 30), fin=time(9, 0))
        self.assertIn('posterior', self.problemas()[0])

    def test_presentacion_fuera_del_horario_de_la_sesion(self):
        self.presentar(inicio=time(9, 45), fin=time(10, 15))
        self.assertTrue(any('fuera del horario de su sesión' in p for p in self.problemas()))

    def test_presentacion_que_cruza_un_descanso(self):
        self.descanso(time(9, 15), time(9, 45))
        self.presentar(inicio=time(9, 0), fin=time(9, 30))
        self.assertTrue(any('descanso «Café»' in p for p in self.problemas()))

    def test_presentacion_pegada_al_descanso_es_valida(self):
        self.descanso(time(9, 30), time(9, 45))
        self.presentar(inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(self.problemas(), [])

    def test_sala_deshabilitada_o_sin_capacidad(self):
        self.presentar()
        self.sala.habilitada = False
        self.sala.save()
        self.assertTrue(any('no está habilitada' in p for p in self.problemas()))
        self.sala.habilitada = True
        self.sala.capacidad = 0
        self.sala.save()
        self.assertTrue(any('no tiene capacidad' in p for p in self.problemas()))

    def test_sala_deshabilitada_sin_presentaciones_no_cuenta(self):
        self.sala.habilitada = False
        self.sala.save()
        self.assertEqual(self.problemas(), [])

    def test_presentaciones_cruzadas_en_la_misma_sala(self):
        self.presentar(inicio=time(9, 0), fin=time(9, 30))
        self.presentar(inicio=time(9, 0), fin=time(9, 30))
        self.assertTrue(any('se cruzan en la sala «Sala 1»' in p for p in self.problemas()))

    def test_sesiones_que_se_cruzan_en_la_misma_sala(self):
        self.crear_sesion(inicio=time(9, 30), fin=time(10, 30))
        self.presentar()
        self.assertTrue(any('sesiones' in p and 'se cruzan' in p for p in self.problemas()))

    def test_sesiones_paralelas_en_salas_distintas_son_validas(self):
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=30)
        paralela = self.crear_sesion(sala=sala2)
        self.presentar()
        self.presentar(sesion=paralela)
        self.assertEqual(self.problemas(), [])

    def test_articulo_programado_dos_veces(self):
        from types import SimpleNamespace
        articulo = SimpleNamespace(titulo='Repetido')
        a = SimpleNamespace(id_articulo_id=7, id_articulo=articulo)
        b = SimpleNamespace(id_articulo_id=7, id_articulo=articulo)
        self.assertEqual(problemas_de_duplicados([a]), [])
        self.assertIn('programado más de una vez', problemas_de_duplicados([a, b])[0])

    def test_la_base_impide_programar_un_articulo_dos_veces(self):
        from django.db import IntegrityError, transaction
        articulo = self.articulo('Repetido')
        self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.presentar(articulo=articulo, inicio=time(9, 30), fin=time(10, 0))

    def test_articulo_de_otra_conferencia(self):
        from .tests_lineas import crear_conferencia
        otra = crear_conferencia('Congreso B', '2027')
        from .models import LineaTematica
        linea_otra = LineaTematica.objects.create(id_conferencia=otra, nombre='IA')
        self.presentar(articulo=self.articulo('Ajeno', linea=self.linea, conf=otra))
        self.assertTrue(any('no pertenece a esta conferencia' in p for p in self.problemas()))
        self.assertIsNotNone(linea_otra)

    def test_incluye_la_regla_de_una_sola_linea_por_sesion(self):
        self.presentar(articulo=self.articulo('Mezclado', linea=self.otra_linea))
        self.assertTrue(any('Mezclado' in p and 'Redes' in p for p in self.problemas()))

    def test_validar_agenda_informa_todos_los_problemas_juntos(self):
        self.presentar(inicio=time(9, 0), fin=time(9, 20))
        self.presentar(inicio=time(9, 50), fin=time(10, 20))
        with self.assertRaises(ValidationError) as error:
            validar_agenda(self.conf.pk)
        self.assertGreaterEqual(len(error.exception.detail['agenda']), 2)

    def test_solo_revisa_la_conferencia_indicada(self):
        from .tests_lineas import crear_conferencia
        otra = crear_conferencia('Congreso B', '2027')
        self.assertEqual(problemas_agenda(otra.pk), [])
        self.presentar(inicio=time(9, 0), fin=time(9, 20))
        self.assertEqual(problemas_agenda(otra.pk), [])
