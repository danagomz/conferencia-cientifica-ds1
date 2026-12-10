from datetime import time

from rest_framework.exceptions import ValidationError

from .disponibilidad_presentacion import problemas_disponibilidad, validar_disponibilidad
from .models import ConfiguracionAgenda, SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import crear_conferencia


class DisponibilidadPresentacionTests(AgendaBase):
    """SDGC-300: sala, horario, descansos y duración de una presentación al editar la agenda."""

    def setUp(self):
        super().setUp()
        self.nuevo = self.articulo('Nuevo')

    def problemas(self, inicio, fin, **extra):
        return problemas_disponibilidad(self.nuevo, extra.pop('sesion', self.sesion), inicio, fin, **extra)

    def test_franja_valida(self):
        self.assertEqual(self.problemas(time(9, 0), time(9, 30)), [])
        validar_disponibilidad(self.nuevo, self.sesion, time(9, 30), time(10, 0))

    def test_hora_fin_debe_ser_posterior(self):
        problemas = self.problemas(time(9, 30), time(9, 30))
        self.assertEqual(len(problemas), 1)
        self.assertIn('posterior', problemas[0])

    def test_fuera_de_la_sesion(self):
        self.assertTrue(any('fuera de la sesión' in p for p in self.problemas(time(9, 45), time(10, 15))))
        self.assertTrue(any('fuera de la sesión' in p for p in self.problemas(time(8, 45), time(9, 15))))

    def test_fuera_de_la_jornada_configurada(self):
        ConfiguracionAgenda.objects.create(
            id_conferencia=self.conf, hora_inicio_jornada=time(9, 15), hora_fin_jornada=time(17, 0),
        )
        self.assertTrue(any('jornada' in p for p in self.problemas(time(9, 0), time(9, 30))))
        self.assertEqual(self.problemas(time(9, 30), time(10, 0)), [])

    def test_cruza_un_descanso(self):
        self.descanso(time(9, 15), time(9, 45))
        self.assertTrue(any('descanso «Café»' in p for p in self.problemas(time(9, 0), time(9, 30))))

    def test_pegado_al_descanso_es_valido(self):
        self.descanso(time(9, 30), time(9, 45))
        self.assertEqual(self.problemas(time(9, 0), time(9, 30)), [])

    def test_duracion_distinta(self):
        problemas = self.problemas(time(9, 0), time(9, 20))
        self.assertTrue(any('dura 20 minutos y debe durar 30' in p for p in problemas))

    def test_presentacion_larga_exige_45_minutos(self):
        self.tipo.es_presentacion_larga = True
        self.tipo.duracion_minutos = 60
        self.tipo.save()
        sesion = self.crear_sesion(inicio=time(11, 0), fin=time(13, 0))
        self.assertEqual(self.problemas(time(11, 0), time(11, 45), sesion=sesion), [])
        self.assertTrue(any('debe durar 45' in p for p in self.problemas(time(11, 0), time(12, 0), sesion=sesion)))

    def test_sala_deshabilitada_o_sin_capacidad(self):
        self.sala.habilitada = False
        self.sala.save()
        self.assertTrue(any('no está habilitada' in p for p in self.problemas(time(9, 0), time(9, 30))))
        self.sala.habilitada = True
        self.sala.capacidad = 0
        self.sala.save()
        self.assertTrue(any('no tiene capacidad' in p for p in self.problemas(time(9, 0), time(9, 30))))

    def test_sala_ocupada_por_otra_presentacion(self):
        self.presentar(articulo=self.articulo('Ocupa'), inicio=time(9, 0), fin=time(9, 30))
        problemas = self.problemas(time(9, 0), time(9, 30))
        self.assertTrue(any('ya está ocupada' in p and 'Ocupa' in p for p in problemas))

    def test_sala_libre_justo_despues_de_otra(self):
        self.presentar(articulo=self.articulo('Ocupa'), inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(self.problemas(time(9, 30), time(10, 0)), [])

    def test_la_presentacion_que_se_mueve_no_choca_consigo_misma(self):
        propia = self.presentar(articulo=self.nuevo, inicio=time(9, 0), fin=time(9, 30))
        self.assertTrue(self.problemas(time(9, 0), time(9, 30)))
        self.assertEqual(self.problemas(time(9, 0), time(9, 30), excluir_presentacion=propia), [])

    def test_sala_ocupada_en_otra_sesion_de_la_misma_sala_y_dia(self):
        otra = self.crear_sesion(inicio=time(10, 0), fin=time(11, 0))
        self.presentar(articulo=self.articulo('Otra sesión'), sesion=otra, inicio=time(10, 0), fin=time(10, 30))
        self.assertEqual(self.problemas(time(9, 0), time(9, 30)), [])

    def test_otra_sala_no_cuenta_como_ocupada(self):
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=20)
        paralela = self.crear_sesion(sala=sala2)
        self.presentar(articulo=self.articulo('En sala 1'), inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(self.problemas(time(9, 0), time(9, 30), sesion=paralela), [])

    def test_sesion_de_otra_conferencia(self):
        ajeno = self.articulo('Ajeno', conf=crear_conferencia('Congreso B', '2027'), linea=self.linea)
        problemas = problemas_disponibilidad(ajeno, self.sesion, time(9, 0), time(9, 30))
        self.assertEqual(len(problemas), 1)
        self.assertIn('no pertenece a la conferencia', problemas[0])

    def test_informa_todos_los_problemas_juntos(self):
        self.descanso(time(9, 0), time(9, 15))
        with self.assertRaises(ValidationError) as error:
            validar_disponibilidad(self.nuevo, self.sesion, time(9, 0), time(9, 20))
        self.assertGreaterEqual(len(error.exception.detail['horario']), 2)

    def test_solo_valida_no_guarda(self):
        from .models import PresentacionAgenda
        self.problemas(time(9, 0), time(9, 30))
        self.assertEqual(PresentacionAgenda.objects.count(), 0)
