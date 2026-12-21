from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .plazo_revision_final import (
    MENSAJE_NO_INICIADO,
    MENSAJE_SIN_PLAZO,
    MENSAJE_VENCIDO,
    plazo_revision_final,
    plazo_revision_final_abierto,
    validar_plazo_revision_final,
)
from .tests_consulta import crear_articulo


class PlazoRevisionFinalTests(TestCase):
    """SDGC-266: la revisión final solo se acepta dentro del plazo."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor)
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.DOCUMENTOS_FINALES,
            fecha_inicio=self.ahora - timedelta(days=3), fecha_fin=self.ahora + timedelta(days=3),
        )

    def assert_rechaza(self, mensaje, ahora=None):
        with self.assertRaises(ValidationError) as error:
            validar_plazo_revision_final(self.articulo, ahora)
        self.assertEqual(error.exception.detail['plazo'], [mensaje])
        self.assertFalse(plazo_revision_final_abierto(self.articulo, ahora))

    def test_dentro_del_plazo_se_acepta(self):
        validar_plazo_revision_final(self.articulo, self.ahora)
        self.assertTrue(plazo_revision_final_abierto(self.articulo, self.ahora))

    def test_sin_plazo_configurado_se_rechaza(self):
        self.plazo.delete()
        self.assertIsNone(plazo_revision_final(self.articulo))
        self.assert_rechaza(MENSAJE_SIN_PLAZO)

    def test_plazo_no_iniciado_se_rechaza(self):
        self.assert_rechaza(MENSAJE_NO_INICIADO, self.ahora - timedelta(days=4))

    def test_plazo_vencido_se_rechaza(self):
        self.assert_rechaza(MENSAJE_VENCIDO, self.ahora + timedelta(days=4))

    def test_limites_son_inclusivos(self):
        validar_plazo_revision_final(self.articulo, self.plazo.fecha_inicio)
        validar_plazo_revision_final(self.articulo, self.plazo.fecha_fin)

    def test_no_modifica_el_plazo(self):
        fin = self.plazo.fecha_fin
        self.assert_rechaza(MENSAJE_VENCIDO, self.ahora + timedelta(days=10))
        self.plazo.refresh_from_db()
        self.assertEqual(self.plazo.fecha_fin, fin)

    def test_usa_solo_el_plazo_de_su_conferencia(self):
        otra = crear_conferencia('Congreso B', '2026')
        Plazo.objects.create(
            id_conferencia=otra, tipo_plazo=Plazo.DOCUMENTOS_FINALES,
            fecha_inicio=self.ahora + timedelta(days=20), fecha_fin=self.ahora + timedelta(days=30),
        )
        validar_plazo_revision_final(self.articulo, self.ahora)

    def test_otro_tipo_de_plazo_no_cuenta(self):
        self.plazo.tipo_plazo = Plazo.AVALES
        self.plazo.save()
        self.assert_rechaza(MENSAJE_SIN_PLAZO)
