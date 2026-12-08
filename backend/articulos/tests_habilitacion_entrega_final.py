from django.test import TestCase
from rest_framework.exceptions import ValidationError

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .habilitacion_entrega_final import (
    MENSAJE_ESTADO_NO_HABILITADO,
    MENSAJE_SIN_AVAL,
    articulo_habilitado_entrega_final,
    tiene_aval_para_presentacion,
    validar_articulo_habilitado_entrega_final,
)
from .models import Aval, VersionArticulo
from .tests_consulta import crear_articulo


class HabilitacionEntregaFinalTests(TestCase):
    """SDGC-254: solo un artículo con aval para presentación entrega la versión final."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.evaluadores = [usuario_con_rol(f'eva{i}@x.co', 'COMITE') for i in range(3)]
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, estado='ACEPTADO')
        self.corregida = self.crear_version(2, 'CORREGIDA')

    def crear_version(self, numero, tipo, articulo=None):
        articulo = articulo or self.articulo
        return VersionArticulo.objects.create(
            id_articulo=articulo, numero_version=numero, tipo_version=tipo,
            archivo_pdf_path=f'a/{articulo.pk}/v{numero}.pdf', nombre_archivo=f'v{numero}.pdf',
            tamano_bytes=1000, id_usuario_carga=self.autor,
        )

    def avalar(self, evaluador, decision=Aval.DECISION_FAVORABLE, version=None,
               tipo=Aval.TIPO_PRESENTACION):
        return Aval.objects.create(
            id_version=version or self.corregida, id_usuario_emite=evaluador, tipo_aval=tipo,
            decision_aval=decision, comentarios='c',
        )

    def fijar_estado(self, estado):
        self.articulo.estado_articulo = estado
        self.articulo.save()
        self.articulo.refresh_from_db()

    def test_con_dos_avales_favorables_y_el_estado_habilitado_puede_entregar(self):
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[1])
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, ESTADO_CON_AVAL_PRESENTACION)

        validar_articulo_habilitado_entrega_final(self.articulo)
        self.assertTrue(articulo_habilitado_entrega_final(self.articulo))

    def test_los_tres_avales_favorables_tambien_habilitan(self):
        for evaluador in self.evaluadores:
            self.avalar(evaluador)
        self.assertTrue(articulo_habilitado_entrega_final(self.articulo))

    def test_sin_avales_no_puede_entregar(self):
        with self.assertRaises(ValidationError) as error:
            validar_articulo_habilitado_entrega_final(self.articulo)
        self.assertEqual(error.exception.detail['articulo'], [MENSAJE_SIN_AVAL])
        self.assertFalse(articulo_habilitado_entrega_final(self.articulo))

    def test_con_un_solo_aval_favorable_no_puede_entregar(self):
        self.avalar(self.evaluadores[0])
        with self.assertRaises(ValidationError) as error:
            validar_articulo_habilitado_entrega_final(self.articulo)
        self.assertEqual(error.exception.detail['articulo'], [MENSAJE_SIN_AVAL])

    def test_los_avales_no_favorables_no_cuentan(self):
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[1], Aval.DECISION_NO_FAVORABLE)
        self.avalar(self.evaluadores[2], Aval.DECISION_NO_FAVORABLE)
        self.assertFalse(tiene_aval_para_presentacion(self.articulo))
        self.assertFalse(articulo_habilitado_entrega_final(self.articulo))

    def test_dos_avales_del_mismo_evaluador_cuentan_como_uno(self):
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[0])
        self.assertFalse(tiene_aval_para_presentacion(self.articulo))

    def test_los_avales_deben_ser_de_la_misma_version(self):
        otra = self.crear_version(3, 'CORREGIDA')
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[1], version=otra)
        self.assertFalse(tiene_aval_para_presentacion(self.articulo))

    def test_los_avales_de_publicacion_no_sustituyen_al_aval_para_presentacion(self):
        self.avalar(self.evaluadores[0], tipo=Aval.TIPO_PUBLICACION)
        self.avalar(self.evaluadores[1], tipo=Aval.TIPO_PUBLICACION)
        self.assertFalse(tiene_aval_para_presentacion(self.articulo))

    def test_los_avales_de_otro_articulo_no_cuentan(self):
        otro = crear_articulo(self.conf, self.linea, self.autor, titulo='Otro')
        version_otro = self.crear_version(2, 'CORREGIDA', otro)
        self.avalar(self.evaluadores[0], version=version_otro)
        self.avalar(self.evaluadores[1], version=version_otro)
        self.assertTrue(articulo_habilitado_entrega_final(otro))
        self.assertFalse(articulo_habilitado_entrega_final(self.articulo))

    def test_con_el_aval_pero_en_otro_estado_no_puede_entregar(self):
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[1])
        self.fijar_estado('ACEPTADO')
        with self.assertRaises(ValidationError) as error:
            validar_articulo_habilitado_entrega_final(self.articulo)
        self.assertEqual(error.exception.detail['articulo'], [MENSAJE_ESTADO_NO_HABILITADO])

    def test_el_estado_con_aval_sin_los_avales_registrados_no_basta(self):
        self.fijar_estado(ESTADO_CON_AVAL_PRESENTACION)
        with self.assertRaises(ValidationError) as error:
            validar_articulo_habilitado_entrega_final(self.articulo)
        self.assertEqual(error.exception.detail['articulo'], [MENSAJE_SIN_AVAL])

    def test_la_validacion_no_modifica_el_articulo_ni_los_avales(self):
        self.avalar(self.evaluadores[0])
        self.avalar(self.evaluadores[1])
        avales = Aval.objects.count()
        validar_articulo_habilitado_entrega_final(self.articulo)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, ESTADO_CON_AVAL_PRESENTACION)
        self.assertEqual(Aval.objects.count(), avales)
