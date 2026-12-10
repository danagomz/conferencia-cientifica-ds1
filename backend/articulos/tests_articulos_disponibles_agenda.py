
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .tests_consulta import crear_articulo


class ArticulosDisponiblesAgendaTests(APITestCase):
    """Pruebas SDGC-297: artículos candidatos para generar la agenda."""

    def setUp(self):
        self.conferencia = crear_conferencia()
        self.otra_conferencia = crear_conferencia(
            'Congreso B',
            '2026',
        )

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='Inteligencia artificial',
        )
        self.linea_otra = LineaTematica.objects.create(
            id_conferencia=self.otra_conferencia,
            nombre='Bases de datos',
        )

        self.autor = usuario_con_rol('autor_agenda@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite_agenda@x.co', 'COMITE')

        self.articulo_disponible = crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
            titulo='Artículo con aval de presentación',
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )

        self.articulo_sin_aval = crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
            titulo='Artículo sin aval',
            estado='ACEPTADO',
        )

        self.articulo_deshabilitado = crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
            titulo='Artículo deshabilitado',
            estado=ESTADO_CON_AVAL_PRESENTACION,
            habilitado=False,
        )

        self.articulo_otra_conferencia = crear_articulo(
            self.otra_conferencia,
            self.linea_otra,
            self.autor,
            titulo='Artículo de otra conferencia',
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )

        self.url = (
            f'/api/conferencias/{self.conferencia.id_conferencia}/'
            'articulos-disponibles-agenda/'
        )

        self.client.force_authenticate(self.comite)

    def test_consulta_solo_articulos_habilitados_con_aval(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            [articulo['id'] for articulo in respuesta.data],
            [self.articulo_disponible.id_articulo],
        )

    def test_respuesta_incluye_linea_y_autores(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        articulo = respuesta.data[0]

        self.assertEqual(
            articulo['titulo'],
            'Artículo con aval de presentación',
        )
        self.assertEqual(
            articulo['linea'],
            'Inteligencia artificial',
        )
        self.assertEqual(articulo['autores'][0]['nombre'], 'Ana Pérez')

    def test_no_incluye_articulos_de_otra_conferencia(self):
        respuesta = self.client.get(self.url)

        ids = [articulo['id'] for articulo in respuesta.data]

        self.assertNotIn(
            self.articulo_otra_conferencia.id_articulo,
            ids,
        )

    def test_conferencia_inexistente_devuelve_404(self):
        respuesta = self.client.get(
            '/api/conferencias/999999/articulos-disponibles-agenda/'
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_autor_no_puede_consultar_articulos_para_agenda(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 403)

    def test_usuario_sin_autenticar_no_puede_consultar(self):
        self.client.force_authenticate(None)

        respuesta = self.client.get(self.url)

        self.assertIn(respuesta.status_code, (401, 403))
