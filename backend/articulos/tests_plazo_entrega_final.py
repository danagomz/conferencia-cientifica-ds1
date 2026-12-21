from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .plazo_entrega_final import (
    MENSAJE_NO_INICIADO,
    MENSAJE_SIN_PLAZO,
    MENSAJE_VENCIDO,
    plazo_entrega_final,
    plazo_entrega_final_abierto,
    validar_plazo_entrega_final,
)
from .tests_consulta import crear_articulo


class PlazoEntregaFinalTests(TestCase):
    """SDGC-255: la entrega final solo se acepta dentro del plazo, sin prórroga automática."""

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
            validar_plazo_entrega_final(self.articulo, ahora)
        self.assertEqual(error.exception.detail['plazo'], [mensaje])
        self.assertFalse(plazo_entrega_final_abierto(self.articulo, ahora))

    def test_dentro_del_plazo_se_puede_entregar(self):
        validar_plazo_entrega_final(self.articulo)
        self.assertTrue(plazo_entrega_final_abierto(self.articulo))

    def test_sin_plazo_configurado_no_se_puede_entregar(self):
        self.plazo.delete()
        self.assertIsNone(plazo_entrega_final(self.articulo))
        self.assert_rechaza(MENSAJE_SIN_PLAZO)

    def test_antes_del_inicio_no_se_puede_entregar(self):
        self.assert_rechaza(MENSAJE_NO_INICIADO, self.ahora - timedelta(days=4))

    def test_despues_del_cierre_no_se_puede_entregar(self):
        self.assert_rechaza(MENSAJE_VENCIDO, self.ahora + timedelta(days=4))

    def test_los_limites_del_plazo_son_inclusivos(self):
        validar_plazo_entrega_final(self.articulo, self.plazo.fecha_inicio)
        validar_plazo_entrega_final(self.articulo, self.plazo.fecha_fin)
        self.assert_rechaza(MENSAJE_VENCIDO, self.plazo.fecha_fin + timedelta(microseconds=1))

    def test_solo_cuenta_el_plazo_de_documentos_finales(self):
        self.plazo.delete()
        for tipo in (Plazo.POSTULACION, Plazo.EVALUACION, Plazo.VERSIONES_CORREGIDAS,
                     Plazo.AVALES, Plazo.PRESENTACION):
            Plazo.objects.create(
                id_conferencia=self.conf, tipo_plazo=tipo,
                fecha_inicio=self.ahora - timedelta(days=1), fecha_fin=self.ahora + timedelta(days=1),
            )
        self.assert_rechaza(MENSAJE_SIN_PLAZO)

    def test_el_plazo_de_otra_conferencia_no_aplica(self):
        self.plazo.delete()
        otra = crear_conferencia(nombre='Congreso B', edicion='2027')
        Plazo.objects.create(
            id_conferencia=otra, tipo_plazo=Plazo.DOCUMENTOS_FINALES,
            fecha_inicio=self.ahora - timedelta(days=1), fecha_fin=self.ahora + timedelta(days=1),
        )
        self.assert_rechaza(MENSAJE_SIN_PLAZO)

    def test_un_plazo_vencido_no_se_amplia_automaticamente(self):
        fin = self.plazo.fecha_fin
        despues = self.ahora + timedelta(days=10)
        self.assert_rechaza(MENSAJE_VENCIDO, despues)
        self.assert_rechaza(MENSAJE_VENCIDO, despues + timedelta(days=1))
        self.plazo.refresh_from_db()
        self.assertEqual(self.plazo.fecha_fin, fin)

    def test_si_el_administrador_amplia_el_plazo_vuelve_a_poderse_entregar(self):
        despues = self.ahora + timedelta(days=5)
        self.assert_rechaza(MENSAJE_VENCIDO, despues)
        self.plazo.fecha_fin = self.ahora + timedelta(days=8)
        self.plazo.save()
        validar_plazo_entrega_final(self.articulo, despues)
