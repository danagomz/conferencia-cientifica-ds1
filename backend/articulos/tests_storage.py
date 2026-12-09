from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from .storage import (
    crear_url_firmada_pdf,
    obtener_bucket,
    subir_pdf_articulo,
    subir_pdf_formato_transferencia,
    subir_pdf_version_final,
    subir_pdf_cesion_firmada,
)


class StorageArticuloTests(SimpleTestCase):

    @override_settings(
        SUPABASE_URL='https://proyecto.supabase.co',
        SUPABASE_SECRET_KEY='clave-de-prueba',
        SUPABASE_BUCKET='articulos-pdf',
    )
    @patch('articulos.storage.create_client')
    def test_obtener_bucket_usa_configuracion_supabase(self, crear_cliente):
        bucket_esperado = MagicMock()
        cliente = MagicMock()
        cliente.storage.from_.return_value = bucket_esperado
        crear_cliente.return_value = cliente

        resultado = obtener_bucket()

        crear_cliente.assert_called_once_with(
            settings.SUPABASE_URL,
            settings.SUPABASE_SECRET_KEY,
        )
        cliente.storage.from_.assert_called_once_with(
            settings.SUPABASE_BUCKET
        )
        self.assertIs(resultado, bucket_esperado)

    @patch('articulos.storage.obtener_bucket')
    def test_subir_pdf_articulo_envia_pdf_y_devuelve_ruta(
        self, obtener_bucket_mock
    ):
        bucket = MagicMock()
        obtener_bucket_mock.return_value = bucket

        ruta_esperada = 'articulos/15/versiones/1/archivo.pdf'
        bucket.upload.return_value = SimpleNamespace(path=ruta_esperada)

        contenido = b'%PDF-1.4 contenido de prueba'

        resultado = subir_pdf_articulo(15, 1, contenido)

        self.assertEqual(resultado, ruta_esperada)

        argumentos = bucket.upload.call_args
        ruta_generada = argumentos.kwargs['path']

        self.assertTrue(
            ruta_generada.startswith('articulos/15/versiones/1/')
        )
        self.assertTrue(ruta_generada.endswith('.pdf'))
        self.assertEqual(argumentos.kwargs['file'], contenido)
        self.assertEqual(
            argumentos.kwargs['file_options'],
            {'content-type': 'application/pdf'},
        )

    @patch('articulos.storage.obtener_bucket')
    def test_subir_pdf_formato_transferencia_envia_pdf_y_devuelve_ruta(
        self, obtener_bucket_mock
    ):
        bucket = MagicMock()
        obtener_bucket_mock.return_value = bucket

        ruta_esperada = 'conferencias/5/formatos/archivo.pdf'
        bucket.upload.return_value = SimpleNamespace(path=ruta_esperada)

        contenido = b'%PDF-1.4 formato de transferencia'

        resultado = subir_pdf_formato_transferencia(5, contenido)

        self.assertEqual(resultado, ruta_esperada)

        argumentos = bucket.upload.call_args
        ruta_generada = argumentos.kwargs['path']

        self.assertTrue(ruta_generada.startswith('conferencias/5/formatos/'))
        self.assertTrue(ruta_generada.endswith('.pdf'))
        self.assertEqual(argumentos.kwargs['file'], contenido)
        self.assertEqual(
            argumentos.kwargs['file_options'],
            {'content-type': 'application/pdf'},
        )

    @patch('articulos.storage.obtener_bucket')
    def test_crear_url_firmada_pdf_usa_el_path_y_duracion(
        self,
        obtener_bucket_mock,
    ):
        bucket = MagicMock()
        obtener_bucket_mock.return_value = bucket
        bucket.create_signed_url.return_value = {
            'signedURL': 'https://storage.example/firma-temporal',
        }

        resultado = crear_url_firmada_pdf(
            'articulos/15/versiones/2/corregido.pdf',
            300,
        )

        self.assertEqual(
            resultado,
            'https://storage.example/firma-temporal',
        )
        bucket.create_signed_url.assert_called_once_with(
            'articulos/15/versiones/2/corregido.pdf',
            300,
        )

    @patch('articulos.storage.obtener_bucket')
    def test_subir_pdf_version_final_devuelve_ruta(
        self, obtener_bucket_mock
    ):
        bucket = MagicMock()
        obtener_bucket_mock.return_value = bucket
        bucket.upload.return_value = SimpleNamespace(
            path='ruta/version_final.pdf'
        )

        contenido = b'%PDF-1.4 version final'

        resultado = subir_pdf_version_final(15, 1, contenido)

        self.assertEqual(resultado, 'ruta/version_final.pdf')

        argumentos = bucket.upload.call_args
        self.assertTrue(
            argumentos.kwargs['path'].startswith(
                'articulos/15/entregas_finales/1/version_final/'
            )
        )
        self.assertEqual(argumentos.kwargs['file'], contenido)
        self.assertEqual(
            argumentos.kwargs['file_options'],
            {'content-type': 'application/pdf'},
        )

    @patch('articulos.storage.obtener_bucket')
    def test_subir_pdf_cesion_firmada_devuelve_ruta(
        self, obtener_bucket_mock
    ):
        bucket = MagicMock()
        obtener_bucket_mock.return_value = bucket
        bucket.upload.return_value = SimpleNamespace(
            path='ruta/cesion_firmada.pdf'
        )

        contenido = b'%PDF-1.4 cesion firmada'

        resultado = subir_pdf_cesion_firmada(15, 1, contenido)

        self.assertEqual(resultado, 'ruta/cesion_firmada.pdf')

        argumentos = bucket.upload.call_args
        self.assertTrue(
            argumentos.kwargs['path'].startswith(
                'articulos/15/entregas_finales/1/cesion_derechos/'
            )
        )
        self.assertEqual(argumentos.kwargs['file'], contenido)
        self.assertEqual(
            argumentos.kwargs['file_options'],
            {'content-type': 'application/pdf'},
        )

class UrlFirmadaPdfTests(SimpleTestCase):

    @patch('articulos.storage.obtener_bucket')
    def test_pide_una_url_temporal_para_la_ruta(self, obtener_bucket_mock):
        from .storage import url_firmada_pdf

        bucket = MagicMock()
        bucket.create_signed_url.return_value = {'signedURL': 'https://x.test/firmada'}
        obtener_bucket_mock.return_value = bucket

        self.assertEqual(url_firmada_pdf('articulos/1/a.pdf', 120), 'https://x.test/firmada')
        bucket.create_signed_url.assert_called_once_with('articulos/1/a.pdf', 120)
