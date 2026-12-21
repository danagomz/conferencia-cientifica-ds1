from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import Aval, AsignacionEvaluador, VersionArticulo
from .resultado_aval import obtener_resultado_avales
from .tests_consulta import crear_articulo


class ResultadoAvalTests(TestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.ahora = timezone.now()

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )

        self.autor = usuario_con_rol('autor_resultado@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite_resultado@x.co', 'COMITE')
        self.evaluador1 = usuario_con_rol('eva1_resultado@x.co', 'COMITE')
        self.evaluador2 = usuario_con_rol('eva2_resultado@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
        )

        self.version = self.crear_version()

        self.asignacion1 = self.crear_asignacion(self.evaluador1)
        self.asignacion2 = self.crear_asignacion(self.evaluador2)

    def crear_version(self, tipo='CORREGIDA'):
        return VersionArticulo.objects.create(
            id_articulo=self.articulo,
            numero_version=1,
            tipo_version=tipo,
            archivo_pdf_path='articulos/version.pdf',
            nombre_archivo='version.pdf',
            tamano_bytes=1000,
            id_usuario_carga=self.autor,
        )

    def crear_asignacion(self, evaluador):
        return AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=evaluador,
            id_usuario_asigna=self.comite,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

    def crear_plazo(self, fecha_fin):
        return Plazo.objects.create(
            id_conferencia=self.conf,
            tipo_plazo=Plazo.AVALES,
            fecha_inicio=self.ahora - timedelta(days=5),
            fecha_fin=fecha_fin,
        )

    def crear_aval(self, evaluador, decision=Aval.DECISION_FAVORABLE):
        asignacion = (
            self.asignacion1
            if evaluador == self.evaluador1
            else self.asignacion2
        )

        return Aval.objects.create(
            id_version=self.version,
            id_usuario_emite=evaluador,
            id_asignacion=asignacion,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=decision,
            comentarios='Resultado de la revisión.',
        )

    def test_sin_plazo_no_determina_resultado(self):
        resultado = obtener_resultado_avales(self.version, self.ahora)

        self.assertIsNone(resultado)

    def test_plazo_abierto_no_determina_resultado(self):
        self.crear_plazo(self.ahora + timedelta(days=2))

        resultado = obtener_resultado_avales(self.version, self.ahora)

        self.assertIsNone(resultado)

    def test_en_instante_exacto_de_finalizacion_no_determina_resultado(self):
        plazo = self.crear_plazo(self.ahora)

        resultado = obtener_resultado_avales(
            self.version,
            plazo.fecha_fin,
        )

        self.assertIsNone(resultado)

    def test_plazo_vencido_sin_dos_avales_no_cumple_minimo(self):
        self.crear_plazo(self.ahora - timedelta(seconds=1))
        self.crear_aval(self.evaluador1)

        resultado = obtener_resultado_avales(self.version, self.ahora)

        self.assertEqual(resultado['cantidad_avales_favorables'], 1)
        self.assertFalse(resultado['cumple_minimo'])

    def test_plazo_vencido_con_dos_avales_favorables_cumple_minimo(self):
        self.crear_plazo(self.ahora - timedelta(seconds=1))
        self.crear_aval(self.evaluador1)
        self.crear_aval(self.evaluador2)

        resultado = obtener_resultado_avales(self.version, self.ahora)

        self.assertEqual(resultado['cantidad_avales_favorables'], 2)
        self.assertTrue(resultado['cumple_minimo'])

    def test_dos_avales_del_mismo_evaluador_cuentan_como_uno(self):
        self.crear_plazo(self.ahora - timedelta(seconds=1))
        self.crear_aval(self.evaluador1)
        self.crear_aval(self.evaluador1)

        resultado = obtener_resultado_avales(self.version, self.ahora)

        self.assertEqual(resultado['cantidad_avales_favorables'], 1)
        self.assertFalse(resultado['cumple_minimo'])

    def test_version_original_no_determina_resultado(self):
        self.crear_plazo(self.ahora - timedelta(seconds=1))
        version_original = self.crear_version(tipo='ORIGINAL')

        resultado = obtener_resultado_avales(
            version_original,
            self.ahora,
        )

        self.assertIsNone(resultado)
