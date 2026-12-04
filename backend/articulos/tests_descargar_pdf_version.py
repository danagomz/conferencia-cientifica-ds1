from unittest.mock import patch

from rest_framework.test import APITestCase
from storage3.utils import StorageException

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AsignacionEvaluador, VersionArticulo
from .tests_consulta import crear_articulo


class DescargarPdfVersionTests(APITestCase):
    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='Inteligencia artificial',
        )

        self.autor = usuario_con_rol('autor-pdf@x.co', 'AUTOR')
        self.evaluador = usuario_con_rol('evaluador-pdf@x.co', 'COMITE')
        self.evaluador_ajeno = usuario_con_rol(
            'evaluador-ajeno-pdf@x.co',
            'COMITE',
        )

        self.articulo = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
            titulo='Artículo con versiones',
        )

        self.version_original = self.crear_version(
            numero=1,
            tipo='ORIGINAL',
            nombre='original.pdf',
        )
        self.version_corregida = self.crear_version(
            numero=2,
            tipo='CORREGIDA',
            nombre='corregido.pdf',
        )

        AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.evaluador,
            id_usuario_asigna=self.autor,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

        self.url_corregida = (
            f'/api/articulos/{self.articulo.pk}/versiones/'
            f'{self.version_corregida.pk}/pdf/'
        )

    def crear_version(self, numero, tipo, nombre):
        return VersionArticulo.objects.create(
            id_articulo=self.articulo,
            numero_version=numero,
            tipo_version=tipo,
            archivo_pdf_path=(
                f'articulos/{self.articulo.pk}/versiones/{numero}/{nombre}'
            ),
            nombre_archivo=nombre,
            tamano_bytes=100,
            id_usuario_carga=self.autor,
        )

    @patch(
        'articulos.descarga_pdf_version.crear_url_firmada_pdf',
        return_value='https://storage.example/firma-temporal',
    )
    def test_evaluador_asignado_recibe_url_de_version_corregida(
        self,
        crear_url,
    ):
        self.client.force_authenticate(self.evaluador)

        respuesta = self.client.get(self.url_corregida)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.data,
            {
                'url': 'https://storage.example/firma-temporal',
                'nombre_archivo': 'corregido.pdf',
                'expira_en_segundos': 300,
            },
        )
        crear_url.assert_called_once_with(
            self.version_corregida.archivo_pdf_path,
            300,
        )

    @patch('articulos.descarga_pdf_version.crear_url_firmada_pdf')
    def test_evaluador_no_asignado_no_puede_consultar_el_pdf(self, crear_url):
        self.client.force_authenticate(self.evaluador_ajeno)

        respuesta = self.client.get(self.url_corregida)

        self.assertEqual(respuesta.status_code, 403)
        crear_url.assert_not_called()

    @patch('articulos.descarga_pdf_version.crear_url_firmada_pdf')
    def test_version_de_otro_articulo_no_se_entrega(self, crear_url):
        otro_articulo = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
            titulo='Otro artículo',
        )
        version_ajena = VersionArticulo.objects.create(
            id_articulo=otro_articulo,
            numero_version=2,
            tipo_version='CORREGIDA',
            archivo_pdf_path='articulos/otro/versiones/2/corregido.pdf',
            nombre_archivo='corregido-ajeno.pdf',
            tamano_bytes=100,
            id_usuario_carga=self.autor,
        )
        self.client.force_authenticate(self.evaluador)

        respuesta = self.client.get(
            f'/api/articulos/{self.articulo.pk}/versiones/'
            f'{version_ajena.pk}/pdf/'
        )

        self.assertEqual(respuesta.status_code, 404)
        crear_url.assert_not_called()

    @patch(
        'articulos.descarga_pdf_version.crear_url_firmada_pdf',
        return_value='https://storage.example/firma-original',
    )
    def test_evaluador_asignado_tambien_puede_abrir_version_original(
        self,
        crear_url,
    ):
        self.client.force_authenticate(self.evaluador)

        respuesta = self.client.get(
            f'/api/articulos/{self.articulo.pk}/versiones/'
            f'{self.version_original.pk}/pdf/'
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.data['nombre_archivo'],
            'original.pdf',
        )
        crear_url.assert_called_once_with(
            self.version_original.archivo_pdf_path,
            300,
        )

    @patch(
        'articulos.descarga_pdf_version.crear_url_firmada_pdf',
        side_effect=StorageException('Error de almacenamiento'),
    )
    def test_error_de_storage_devuelve_502(self, crear_url):
        self.client.force_authenticate(self.evaluador)

        respuesta = self.client.get(self.url_corregida)

        self.assertEqual(respuesta.status_code, 502)
        self.assertIn('mensaje', respuesta.data)
        crear_url.assert_called_once()

    @patch(
        'articulos.descarga_pdf_version.crear_url_firmada_pdf',
        side_effect=RuntimeError('Falta configurar Supabase'),
    )
    def test_storage_sin_configurar_devuelve_502_y_no_un_error_del_servidor(self, crear_url):
        self.client.force_authenticate(self.evaluador)

        respuesta = self.client.get(self.url_corregida)

        self.assertEqual(respuesta.status_code, 502)
        self.assertIn('mensaje', respuesta.data)

    @patch('articulos.descarga_pdf_version.crear_url_firmada_pdf')
    def test_articulo_inexistente_o_deshabilitado_responde_404(self, crear_url):
        self.client.force_authenticate(self.evaluador)
        version = self.version_corregida

        self.assertEqual(
            self.client.get(f'/api/articulos/99999/versiones/{version.pk}/pdf/').status_code,
            404,
        )
        self.articulo.habilitado = False
        self.articulo.save()
        self.assertEqual(self.client.get(self.url_corregida).status_code, 404)
        crear_url.assert_not_called()

    @patch('articulos.descarga_pdf_version.crear_url_firmada_pdf')
    def test_el_autor_no_recibe_la_url_y_exige_sesion_iniciada(self, crear_url):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url_corregida).status_code, 403)

        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url_corregida).status_code, 401)
        crear_url.assert_not_called()
