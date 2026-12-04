"""SDGC-288 (HU-033): integración de los recordatorios con el servicio de correo del backend.

En el servidor los correos salen por la API de Brevo (usuarios.correo_brevo.BrevoEmailBackend),
igual que el PIN de recuperación y la decisión del comité. Estas pruebas usan ese backend con la
llamada HTTPS simulada, para revisar el recorrido completo: programador -> endpoint -> Brevo.
"""
import json
import urllib.error
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol
from usuarios.correo_brevo import URL_API_BREVO
from usuarios.tests_envio_pin_correo import BACKEND_BREVO, respuesta_brevo

from .models import AsignacionEvaluador, RecordatorioEvaluador
from .recordatorios import generar_y_enviar_recordatorios
from .tests_consulta import crear_articulo

REMITENTE = 'Sistema de Gestión de Conferencias <sgestorc.conferencias@gmail.com>'
CLAVE = 'clave-del-programador'
EJECUTAR = '/api/recordatorios/ejecutar/'


@override_settings(
    EMAIL_BACKEND=BACKEND_BREVO, BREVO_API_KEY='clave-de-prueba', DEFAULT_FROM_EMAIL=REMITENTE,
    EMAIL_TIMEOUT=10,
)
class CorreoRecordatoriosTests(APITestCase):

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, titulo='Redes neuronales')
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=self.ahora - timedelta(days=10), fecha_fin=self.ahora + timedelta(days=1),
        )
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.asignar(self.evaluador)

    def asignar(self, evaluador):
        return AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
        )

    def datos_enviados(self, urlopen, llamada=0):
        return json.loads(urlopen.call_args_list[llamada].args[0].data)

    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_el_recordatorio_se_envia_por_la_api_de_brevo(self, urlopen):
        urlopen.return_value = respuesta_brevo()

        resumen = generar_y_enviar_recordatorios(self.ahora)

        self.assertEqual(resumen['enviados'], 1)
        self.assertEqual(urlopen.call_count, 1)
        peticion = urlopen.call_args.args[0]
        self.assertEqual(peticion.full_url, URL_API_BREVO)
        self.assertEqual(peticion.get_header('Api-key'), 'clave-de-prueba')

    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_el_correo_sale_del_remitente_del_sistema_hacia_el_evaluador(self, urlopen):
        urlopen.return_value = respuesta_brevo()

        generar_y_enviar_recordatorios(self.ahora)

        datos = self.datos_enviados(urlopen)
        self.assertEqual(
            datos['sender'],
            {'email': 'sgestorc.conferencias@gmail.com', 'name': 'Sistema de Gestión de Conferencias'},
        )
        self.assertEqual(datos['to'], [{'email': 'eva@x.co'}])
        self.assertIn('Redes neuronales', datos['subject'])
        self.assertIn('Redes neuronales', datos['textContent'])
        self.assertIn('fecha límite', datos['textContent'])

    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_cada_evaluador_recibe_un_correo_propio_sin_ver_a_los_demas(self, urlopen):
        urlopen.return_value = respuesta_brevo()
        self.asignar(usuario_con_rol('otro@x.co', 'COMITE'))

        generar_y_enviar_recordatorios(self.ahora)

        self.assertEqual(urlopen.call_count, 2)
        destinos = [self.datos_enviados(urlopen, i)['to'] for i in range(2)]
        self.assertCountEqual(destinos, [[{'email': 'eva@x.co'}], [{'email': 'otro@x.co'}]])

    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_si_brevo_rechaza_el_correo_queda_fallido_y_se_reintenta(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            URL_API_BREVO, 401, 'Unauthorized', {}, BytesIO(b'{"code":"unauthorized"}')
        )
        resumen = generar_y_enviar_recordatorios(self.ahora)
        self.assertEqual((resumen['enviados'], resumen['fallidos']), (0, 1))

        urlopen.side_effect = None
        urlopen.return_value = respuesta_brevo()
        resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(hours=1))

        self.assertEqual(resumen['enviados'], 1)
        estados = list(RecordatorioEvaluador.objects.order_by('fecha_envio')
                       .values_list('estado_envio', flat=True))
        self.assertEqual(estados, ['FALLIDO', 'ENVIADO'])

    @override_settings(BREVO_API_KEY='')
    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_sin_clave_de_brevo_queda_fallido_sin_detener_el_proceso(self, urlopen):
        resumen = generar_y_enviar_recordatorios(self.ahora)

        self.assertEqual(resumen['fallidos'], 1)
        urlopen.assert_not_called()
        self.assertEqual(RecordatorioEvaluador.objects.get().estado_envio, 'FALLIDO')

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    @patch('usuarios.correo_brevo.urllib.request.urlopen')
    def test_la_ejecucion_programada_envia_el_correo_por_brevo(self, urlopen):
        urlopen.return_value = respuesta_brevo()

        respuesta = self.client.post(EJECUTAR, HTTP_X_RECORDATORIOS_TOKEN=CLAVE)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['enviados'], 1)
        self.assertEqual(self.datos_enviados(urlopen)['to'], [{'email': 'eva@x.co'}])
