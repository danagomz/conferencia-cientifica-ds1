from django.test import TestCase
from rest_framework.exceptions import PermissionDenied

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AutorArticulo
from .revisor_final import (
    MENSAJE_ES_AUTOR,
    MENSAJE_NO_ES_COMITE,
    es_revisor_final_autorizado,
    validar_revisor_final,
)
from .tests_consulta import crear_articulo


class RevisorFinalTests(TestCase):
    """SDGC-265: un solo miembro del comité autorizado hace la revisión final."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor)

    def assert_denegado(self, usuario, mensaje):
        with self.assertRaises(PermissionDenied) as error:
            validar_revisor_final(self.articulo, usuario)
        self.assertEqual(str(error.exception.detail), mensaje)
        self.assertFalse(es_revisor_final_autorizado(self.articulo, usuario))

    def test_miembro_del_comite_es_autorizado(self):
        self.assertTrue(es_revisor_final_autorizado(self.articulo, self.comite))
        validar_revisor_final(self.articulo, self.comite)

    def test_no_se_exige_ser_evaluador_original(self):
        # El comité no fue asignado ni evaluó el artículo y aun así puede revisar.
        self.assertTrue(es_revisor_final_autorizado(self.articulo, self.comite))

    def test_otro_miembro_del_comite_tambien_es_autorizado(self):
        otro = usuario_con_rol('comite2@x.co', 'COMITE')
        self.assertTrue(es_revisor_final_autorizado(self.articulo, otro))

    def test_autor_sin_rol_comite_no_es_autorizado(self):
        self.assert_denegado(self.autor, MENSAJE_NO_ES_COMITE)

    def test_administrador_sin_rol_comite_no_es_autorizado(self):
        admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.assert_denegado(admin, MENSAJE_NO_ES_COMITE)

    def test_comite_que_es_autor_del_articulo_no_es_autorizado(self):
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=self.comite, nombres='Luis', apellidos='Gil',
            email='luis@x.co', institucion='Univalle', orden_autoria=2, es_responsable=False,
        )
        self.assert_denegado(self.comite, MENSAJE_ES_AUTOR)

    def test_comite_inactivo_no_es_autorizado(self):
        self.comite.is_active = False
        self.comite.save()
        self.assert_denegado(self.comite, MENSAJE_NO_ES_COMITE)

    def test_sin_usuario_no_es_autorizado(self):
        self.assertFalse(es_revisor_final_autorizado(self.articulo, None))
