
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from .tests_plazos import crear_conferencia, usuario_con_rol


class FormatoTransferenciaTests(APITestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.url = (
            f'/api/conferencias/{self.conf.id_conferencia}/'
            'formato-transferencia/'
        )

        self.admin = usuario_con_rol('admin-formato@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite-formato@x.co', 'COMITE')
        self.autor = usuario_con_rol('autor-formato@x.co', 'AUTOR')

        self.archivo = SimpleUploadedFile(
            'formato-transferencia.pdf',
            b'%PDF-1.4 contenido de prueba',
            content_type='application/pdf',
        )

    # ---- Carga del formato oficial ----

    @patch(
        'conferencias.views_formato_transferencia.subir_pdf_formato_transferencia'
    )
    def test_admin_puede_cargar_formato(self, subir_mock):
        subir_mock.return_value = (
            'conferencias/1/formatos/formato.pdf'
        )
        self.client.force_authenticate(self.admin)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        subir_mock.assert_called_once_with(
            self.conf.id_conferencia,
            b'%PDF-1.4 contenido de prueba',
        )

        self.conf.refresh_from_db()
        self.assertEqual(
            self.conf.formato_transferencia_path,
            subir_mock.return_value,
        )

    @patch(
        'conferencias.views_formato_transferencia.subir_pdf_formato_transferencia'
    )
    def test_comite_puede_cargar_formato(self, subir_mock):
        subir_mock.return_value = (
            'conferencias/1/formatos/formato.pdf'
        )
        self.client.force_authenticate(self.comite)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        subir_mock.assert_called_once()

    def test_autor_no_puede_cargar_formato(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_carga_sin_archivo_es_rechazada(self):
        self.client.force_authenticate(self.admin)

        respuesta = self.client.post(
            self.url,
            {},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_carga_archivo_que_no_es_pdf_es_rechazada(self):
        self.client.force_authenticate(self.admin)

        archivo_invalido = SimpleUploadedFile(
            'formato.txt',
            b'este archivo no es un PDF',
            content_type='text/plain',
        )

        respuesta = self.client.post(
            self.url,
            {'archivo': archivo_invalido},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    # ---- Descarga del formato oficial ----

    @patch(
        'conferencias.views_formato_transferencia.crear_url_firmada_pdf'
    )
    def test_autor_autenticado_puede_descargar_formato(self, url_mock):
        self.conf.formato_transferencia_path = (
            'conferencias/1/formatos/formato.pdf'
        )
        self.conf.save(update_fields=['formato_transferencia_path'])

        url_mock.return_value = 'https://storage.example/formato-firmado'

        self.client.force_authenticate(self.autor)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            respuesta.data['url'],
            'https://storage.example/formato-firmado',
        )
        self.assertEqual(
            respuesta.data['nombre_archivo'],
            'formato-transferencia.pdf',
        )
        url_mock.assert_called_once()

    def test_descarga_sin_sesion_es_rechazada(self):
        self.client.force_authenticate(None)

        respuesta = self.client.get(self.url)

        self.assertIn(
            respuesta.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_descarga_cuando_no_hay_formato_devuelve_404(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_conferencia_inexistente_devuelve_404(self):
        self.client.force_authenticate(self.admin)

        respuesta = self.client.get(
            '/api/conferencias/9999/formato-transferencia/'
        )

        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    @patch(
        'conferencias.views_formato_transferencia.crear_url_firmada_pdf'
    )
    def test_error_de_storage_al_descargar_devuelve_502(self, url_mock):
        self.conf.formato_transferencia_path = (
            'conferencias/1/formatos/formato.pdf'
        )
        self.conf.save(update_fields=['formato_transferencia_path'])

        url_mock.side_effect = RuntimeError('Error de almacenamiento')
        self.client.force_authenticate(self.autor)

        respuesta = self.client.get(self.url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_502_BAD_GATEWAY,
        )

    @patch(
        'conferencias.views_formato_transferencia.subir_pdf_formato_transferencia'
    )
    def test_error_de_storage_al_cargar_devuelve_502(self, subir_mock):
        subir_mock.side_effect = RuntimeError('Error de almacenamiento')
        self.client.force_authenticate(self.admin)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo},
            format='multipart',
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_502_BAD_GATEWAY,
        )
