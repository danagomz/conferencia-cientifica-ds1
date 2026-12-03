from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .plazo_version_corregida import (
    MENSAJE_NO_INICIADO,
    MENSAJE_SIN_PLAZO,
    MENSAJE_VENCIDO,
    plazo_version_corregida_abierto,
    validar_plazo_version_corregida,
)
from .tests_consulta import crear_articulo


class PlazoVersionCorregidaTests(TestCase):
    """SDGC-235: la versión corregida se entrega solo dentro del plazo VERSIONES_CORREGIDAS."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor)
        self.ahora = timezone.now()

    def poner_plazo(self, inicio_dias, fin_dias, conferencia=None, tipo=Plazo.VERSIONES_CORREGIDAS):
        return Plazo.objects.update_or_create(
            id_conferencia=conferencia or self.conf, tipo_plazo=tipo,
            defaults={
                'fecha_inicio': self.ahora + timedelta(days=inicio_dias),
                'fecha_fin': self.ahora + timedelta(days=fin_dias),
            },
        )[0]

    def mensaje_de_error(self, ahora=None):
        with self.assertRaises(ValidationError) as contexto:
            validar_plazo_version_corregida(self.articulo, ahora or self.ahora)
        return contexto.exception.detail['plazo'][0]

    def test_acepta_dentro_del_plazo(self):
        self.poner_plazo(-2, 5)
        validar_plazo_version_corregida(self.articulo, self.ahora)
        self.assertTrue(plazo_version_corregida_abierto(self.articulo, self.ahora))

    def test_usa_la_hora_actual_si_no_se_indica(self):
        self.poner_plazo(-1, 1)
        validar_plazo_version_corregida(self.articulo)
        self.assertTrue(plazo_version_corregida_abierto(self.articulo))

    def test_rechaza_si_no_hay_plazo_configurado(self):
        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)
        self.assertFalse(plazo_version_corregida_abierto(self.articulo, self.ahora))

    def test_rechaza_antes_de_que_comience(self):
        self.poner_plazo(1, 10)
        self.assertEqual(self.mensaje_de_error(), MENSAJE_NO_INICIADO)
        self.assertFalse(plazo_version_corregida_abierto(self.articulo, self.ahora))

    def test_rechaza_despues_de_la_fecha_limite(self):
        self.poner_plazo(-10, -1)
        self.assertEqual(self.mensaje_de_error(), MENSAJE_VENCIDO)
        self.assertFalse(plazo_version_corregida_abierto(self.articulo, self.ahora))

    def test_los_limites_del_plazo_son_inclusivos(self):
        plazo = self.poner_plazo(-1, 1)
        validar_plazo_version_corregida(self.articulo, plazo.fecha_inicio)
        validar_plazo_version_corregida(self.articulo, plazo.fecha_fin)

    def test_un_segundo_despues_del_limite_ya_no_se_acepta(self):
        # Sin periodo de gracia: pasada la fecha límite no hay tolerancia.
        plazo = self.poner_plazo(-1, 1)
        despues = plazo.fecha_fin + timedelta(seconds=1)
        self.assertEqual(self.mensaje_de_error(despues), MENSAJE_VENCIDO)

    def test_un_rechazo_no_amplia_ni_modifica_el_plazo(self):
        plazo = self.poner_plazo(-10, -1)
        inicio_original, fin_original = plazo.fecha_inicio, plazo.fecha_fin
        for _ in range(3):
            self.assertEqual(self.mensaje_de_error(), MENSAJE_VENCIDO)
        plazo.refresh_from_db()
        self.assertEqual(plazo.fecha_inicio, inicio_original)
        self.assertEqual(plazo.fecha_fin, fin_original)
        self.assertEqual(Plazo.objects.filter(tipo_plazo=Plazo.VERSIONES_CORREGIDAS).count(), 1)

    def test_otros_plazos_vigentes_no_sirven_para_la_version_corregida(self):
        # El plazo de evaluación o de postulación abierto no habilita la entrega.
        self.poner_plazo(-2, 5, tipo=Plazo.EVALUACION)
        self.poner_plazo(-2, 5, tipo=Plazo.POSTULACION)
        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)

    def test_usa_el_plazo_de_la_conferencia_del_articulo(self):
        otra = crear_conferencia(nombre='Congreso B', edicion='2027')
        self.poner_plazo(-2, 5, conferencia=otra)
        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)
        self.poner_plazo(-2, 5)
        validar_plazo_version_corregida(self.articulo, self.ahora)
