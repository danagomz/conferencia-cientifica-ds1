from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AutorArticulo
from .consultas_dashboard_autor import consultar_articulos_por_estado
from .tests_consulta import crear_articulo


class ConsultarArticulosPorEstadoTests(TestCase):
    """Pruebas de SDGC-346: consulta de estados de artículos propios."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA'
        )

        self.autor1 = usuario_con_rol('autor1@x.co', 'AUTOR')
        self.autor2 = usuario_con_rol('autor2@x.co', 'AUTOR')

        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo aceptado', estado='ACEPTADO'
        )
        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo registrado', estado='REGISTRADO'
        )
        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo en revisión', estado='EN_REVISION'
        )

        crear_articulo(
            self.conf, self.linea, self.autor2,
            titulo='Artículo de otro autor', estado='ACEPTADO'
        )

    def test_consulta_cuenta_articulos_por_estado(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        self.assertEqual(
            resultado,
            [
                {'estado_articulo': 'ACEPTADO', 'total': 1},
                {'estado_articulo': 'EN_REVISION', 'total': 1},
                {'estado_articulo': 'REGISTRADO', 'total': 1},
            ]
        )

    def test_no_incluye_articulos_de_otros_autores(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        total = sum(item['total'] for item in resultado)

        self.assertEqual(total, 3)

    def test_no_duplica_articulo_del_registrante_que_tambien_es_autor(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        total = sum(item['total'] for item in resultado)

        self.assertEqual(total, 3)

    def test_autor_sin_articulos_recibe_lista_vacia(self):
        autor_sin_articulos = usuario_con_rol('autor3@x.co', 'AUTOR')

        resultado = list(
            consultar_articulos_por_estado(autor_sin_articulos)
        )

        self.assertEqual(resultado, [])

    def test_coautor_consulta_el_estado_del_articulo(self):
        articulo = crear_articulo(
            self.conf, self.linea, self.autor2,
            titulo='Artículo compartido', estado='EN_REVISION'
        )

        AutorArticulo.objects.create(
            id_articulo=articulo,
            id_usuario=self.autor1,
            nombres='Ana',
            apellidos='Uno',
            email='autor1@x.co',
            institucion='UV',
            orden_autoria=2,
            es_responsable=False,
        )

        resultado = list(consultar_articulos_por_estado(self.autor1))

        estados = {
            item['estado_articulo']: item['total']
            for item in resultado
        }

        self.assertEqual(estados['EN_REVISION'], 2)
