from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .evaluadores_originales import (
    MENSAJE_NO_ES_EVALUADOR,
    MENSAJE_SIN_EVALUACION_ORIGINAL,
    asignacion_de_evaluador_original,
    asignaciones_de_evaluadores_originales,
    es_evaluador_original,
    validar_evaluador_original,
)
from .models import AsignacionEvaluador, Evaluacion
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class EvaluadoresOriginalesTests(APITestCase):
    """SDGC-243: solo los evaluadores originales del artículo pueden avalar."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, estado='ACEPTADO')
        self.v1 = crear_version(self.articulo, self.autor)
        self.v2 = crear_version(self.articulo, self.autor, numero=2)
        self.originales = [usuario_con_rol(f'eva{i}@x.co', 'COMITE') for i in range(3)]
        self.asignaciones = [self.asignar(u) for u in self.originales]
        for asignacion in self.asignaciones:
            self.evaluar(asignacion, self.v1)

    def asignar(self, usuario, articulo=None):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo or self.articulo, id_evaluador=usuario,
            id_usuario_asigna=self.admin,
        )

    def evaluar(self, asignacion, version):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=version, comentarios='c', decision='ACEPTAR',
            estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
        )

    def test_los_tres_evaluadores_originales_son_validos(self):
        for usuario, asignacion in zip(self.originales, self.asignaciones):
            self.assertEqual(validar_evaluador_original(self.articulo, usuario), asignacion)
            self.assertTrue(es_evaluador_original(self.articulo, usuario))
        self.assertEqual(asignaciones_de_evaluadores_originales(self.articulo).count(), 3)

    def test_quien_no_fue_asignado_al_articulo_no_es_evaluador_original(self):
        otro = usuario_con_rol('otro@x.co', 'COMITE')
        with self.assertRaises(PermissionDenied) as error:
            validar_evaluador_original(self.articulo, otro)
        self.assertEqual(str(error.exception.detail), MENSAJE_NO_ES_EVALUADOR)
        self.assertFalse(es_evaluador_original(self.articulo, otro))

    def test_el_autor_y_el_administrador_no_son_evaluadores_originales(self):
        for usuario in (self.autor, self.admin):
            with self.assertRaises(PermissionDenied):
                validar_evaluador_original(self.articulo, usuario)

    def test_un_evaluador_asignado_que_no_evaluo_la_version_original_no_es_original(self):
        sin_evaluar = usuario_con_rol('pendiente@x.co', 'COMITE')
        self.asignar(sin_evaluar)
        with self.assertRaises(PermissionDenied) as error:
            validar_evaluador_original(self.articulo, sin_evaluar)
        self.assertEqual(str(error.exception.detail), MENSAJE_SIN_EVALUACION_ORIGINAL)
        self.assertIsNone(asignacion_de_evaluador_original(self.articulo, sin_evaluar))

    def test_una_evaluacion_de_la_version_corregida_no_convierte_en_evaluador_original(self):
        nuevo = usuario_con_rol('nuevo@x.co', 'COMITE')
        self.evaluar(self.asignar(nuevo), self.v2)
        with self.assertRaises(PermissionDenied) as error:
            validar_evaluador_original(self.articulo, nuevo)
        self.assertEqual(str(error.exception.detail), MENSAJE_SIN_EVALUACION_ORIGINAL)

    def test_ser_evaluador_original_de_otro_articulo_no_sirve(self):
        otro_articulo = crear_articulo(self.conf, self.linea, self.autor, titulo='Otro')
        with self.assertRaises(PermissionDenied):
            validar_evaluador_original(otro_articulo, self.originales[0])

    def test_la_validacion_no_modifica_asignaciones_ni_evaluaciones(self):
        asignaciones = AsignacionEvaluador.objects.count()
        evaluaciones = Evaluacion.objects.count()
        validar_evaluador_original(self.articulo, self.originales[0])
        self.assertEqual(AsignacionEvaluador.objects.count(), asignaciones)
        self.assertEqual(Evaluacion.objects.count(), evaluaciones)
