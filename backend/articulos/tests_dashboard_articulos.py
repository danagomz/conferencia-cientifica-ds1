
from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .queries import consultar_datos_articulos_dashboard
from .tests_consulta import crear_articulo


class ConsultarDatosArticulosDashboardTests(TestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2026')

        self.ia = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='Inteligencia artificial',
        )
        self.bd = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='Bases de datos',
        )
        self.redes = LineaTematica.objects.create(
            id_conferencia=self.otra,
            nombre='Redes',
        )

        self.autor = usuario_con_rol('autor_dashboard@x.co', 'AUTOR')

    def test_consulta_datos_de_articulos_habilitados(self):
        articulo = crear_articulo(
            self.conf, self.ia, self.autor,
            titulo='Articulo de inteligencia artificial',
            estado='ACEPTADO',
        )

        resultados = list(consultar_datos_articulos_dashboard())

        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]['id_articulo'], articulo.id_articulo)
        self.assertEqual(
            resultados[0]['estado_articulo'], 'ACEPTADO'
        )
        self.assertEqual(
            resultados[0]['id_conferencia__nombre'], self.conf.nombre
        )
        self.assertEqual(
            resultados[0]['id_linea__nombre'], 'Inteligencia artificial'
        )

    def test_excluye_articulos_deshabilitados(self):
        articulo = crear_articulo(
            self.conf, self.ia, self.autor,
            titulo='Articulo deshabilitado',
            habilitado=False,
        )

        resultados = list(consultar_datos_articulos_dashboard())

        ids = [resultado['id_articulo'] for resultado in resultados]
        self.assertNotIn(articulo.id_articulo, ids)

    def test_separa_articulos_por_conferencia_y_linea(self):
        articulo_a = crear_articulo(
            self.conf, self.ia, self.autor,
            titulo='Articulo A',
        )
        articulo_b = crear_articulo(
            self.conf, self.bd, self.autor,
            titulo='Articulo B',
        )
        articulo_c = crear_articulo(
            self.otra, self.redes, self.autor,
            titulo='Articulo C',
        )

        resultados = list(consultar_datos_articulos_dashboard())

        por_id = {
            resultado['id_articulo']: resultado
            for resultado in resultados
        }

        self.assertEqual(
            por_id[articulo_a.id_articulo]['id_linea__nombre'],
            'Inteligencia artificial',
        )
        self.assertEqual(
            por_id[articulo_b.id_articulo]['id_linea__nombre'],
            'Bases de datos',
        )
        self.assertEqual(
            por_id[articulo_c.id_articulo]['id_conferencia__nombre'],
            self.otra.nombre,
        )

    def test_sin_articulos_devuelve_lista_vacia(self):
        resultados = list(consultar_datos_articulos_dashboard())

        self.assertEqual(resultados, [])
