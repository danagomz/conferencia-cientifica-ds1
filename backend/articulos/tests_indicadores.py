from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import Articulo
from .tests_consulta import crear_articulo
from .indicadores import (
    obtener_indicadores_por_linea,
    obtener_indicadores_por_estado,
    obtener_indicadores_articulos,
)


class IndicadoresArticulosTests(TestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2026')

        self.ia = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )
        self.bd = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='Bases de datos',
        )
        self.redes = LineaTematica.objects.create(
            id_conferencia=self.otra,
            nombre='Redes',
        )

        self.autor = usuario_con_rol('indicadores@x.co', 'AUTOR')

        crear_articulo(
            self.conf, self.ia, self.autor,
            titulo='Articulo 1', estado='ACEPTADO',
        )
        crear_articulo(
            self.conf, self.ia, self.autor,
            titulo='Articulo 2', estado='ACEPTADO',
        )
        crear_articulo(
            self.conf, self.bd, self.autor,
            titulo='Articulo 3', estado='REGISTRADO',
        )
        crear_articulo(
            self.otra, self.redes, self.autor,
            titulo='Articulo 4', estado='EN_REVISION',
        )

        self.deshabilitado = crear_articulo(
            self.conf, self.bd, self.autor,
            titulo='Articulo deshabilitado',
            estado='RECHAZADO',
            habilitado=False,
        )

    def test_cantidades_y_porcentajes_por_linea(self):
        resultados = obtener_indicadores_por_linea()

        con_a = {
            r['id_linea__nombre']: r
            for r in resultados
            if r['id_conferencia_id'] == self.conf.id_conferencia
        }

        self.assertEqual(con_a['IA']['total'], 2)
        self.assertEqual(con_a['IA']['porcentaje'], 66.67)

        self.assertEqual(con_a['Bases de datos']['total'], 1)
        self.assertEqual(con_a['Bases de datos']['porcentaje'], 33.33)

    def test_cantidades_y_porcentajes_por_estado(self):
        resultados = obtener_indicadores_por_estado()

        con_a = {
            r['estado_articulo']: r
            for r in resultados
            if r['id_conferencia_id'] == self.conf.id_conferencia
        }

        self.assertEqual(con_a['ACEPTADO']['total'], 2)
        self.assertEqual(con_a['ACEPTADO']['porcentaje'], 66.67)

        self.assertEqual(con_a['REGISTRADO']['total'], 1)
        self.assertEqual(con_a['REGISTRADO']['porcentaje'], 33.33)

        self.assertNotIn('RECHAZADO', con_a)

    def test_las_conferencias_calculan_sus_porcentajes_por_separado(self):
        resultados = obtener_indicadores_por_linea()

        resultado_otra = next(
            r for r in resultados
            if r['id_conferencia_id'] == self.otra.id_conferencia
        )

        self.assertEqual(resultado_otra['total'], 1)
        self.assertEqual(resultado_otra['porcentaje'], 100.0)

    def test_sin_articulos_habilitados_retorna_listas_vacias(self):
        Articulo.objects.update(habilitado=False)

        resultados = obtener_indicadores_articulos()

        self.assertEqual(resultados['por_linea'], [])
        self.assertEqual(resultados['por_estado'], [])
