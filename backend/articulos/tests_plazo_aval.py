
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .plazo_aval import (
    MENSAJE_NO_INICIADO,
    MENSAJE_SIN_PLAZO,
    MENSAJE_VENCIDO,
    plazo_aval_abierto,
    validar_plazo_aval,
)
from .tests_consulta import crear_articulo


class PlazoAvalTests(TestCase):
    """SDGC-245: los avales solo se registran dentro del plazo AVALES."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )
        autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.articulo = crear_articulo(self.conf, linea, autor)
        self.ahora = timezone.now()

    def poner_plazo(self, inicio_dias, fin_dias, conferencia=None):
        Plazo.objects.update_or_create(
            id_conferencia=conferencia or self.conf,
            tipo_plazo=Plazo.AVALES,
            defaults={
                'fecha_inicio': self.ahora + timedelta(days=inicio_dias),
                'fecha_fin': self.ahora + timedelta(days=fin_dias),
            },
        )

    def mensaje_de_error(self):
        with self.assertRaises(ValidationError) as contexto:
            validar_plazo_aval(self.articulo, self.ahora)

        return contexto.exception.detail['plazo'][0]

    def test_acepta_dentro_del_plazo(self):
        self.poner_plazo(-2, 5)

        validar_plazo_aval(self.articulo, self.ahora)

        self.assertTrue(plazo_aval_abierto(self.articulo, self.ahora))

    def test_rechaza_si_no_hay_plazo_configurado(self):
        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)

        self.assertFalse(plazo_aval_abierto(self.articulo, self.ahora))

    def test_rechaza_antes_de_que_comience(self):
        self.poner_plazo(1, 10)

        self.assertEqual(self.mensaje_de_error(), MENSAJE_NO_INICIADO)

    def test_rechaza_despues_de_la_fecha_limite(self):
        self.poner_plazo(-10, -1)

        self.assertEqual(self.mensaje_de_error(), MENSAJE_VENCIDO)

        self.assertFalse(plazo_aval_abierto(self.articulo, self.ahora))

    def test_acepta_en_el_instante_exacto_de_inicio_y_de_fin(self):
        self.poner_plazo(0, 3)

        plazo = Plazo.objects.get(
            id_conferencia=self.conf,
            tipo_plazo=Plazo.AVALES,
        )

        validar_plazo_aval(self.articulo, plazo.fecha_inicio)
        validar_plazo_aval(self.articulo, plazo.fecha_fin)

    def test_un_plazo_de_postulacion_vigente_no_cuenta_como_plazo_de_avales(self):
        Plazo.objects.create(
            id_conferencia=self.conf,
            tipo_plazo=Plazo.POSTULACION,
            fecha_inicio=self.ahora - timedelta(days=5),
            fecha_fin=self.ahora + timedelta(days=5),
        )

        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)

    def test_solo_cuenta_el_plazo_de_la_conferencia_del_articulo(self):
        otra = crear_conferencia(nombre='Congreso B', edicion='2027')
        self.poner_plazo(-2, 5, conferencia=otra)

        self.assertEqual(self.mensaje_de_error(), MENSAJE_SIN_PLAZO)

    def test_usa_la_hora_actual_cuando_no_se_indica_ninguna(self):
        self.poner_plazo(-1, 1)

        validar_plazo_aval(self.articulo)

        self.poner_plazo(-3, -1)

        with self.assertRaises(ValidationError):
            validar_plazo_aval(self.articulo)
