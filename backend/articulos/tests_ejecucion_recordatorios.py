from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .ejecucion_recordatorios import MENSAJE_DESHABILITADO, MENSAJE_NO_AUTORIZADO
from .models import AsignacionEvaluador, RecordatorioEvaluador
from .tests_consulta import crear_articulo

URL = '/api/recordatorios/ejecutar/'
CLAVE = 'clave-de-prueba-123'


class EjecucionRecordatoriosTests(APITestCase):
    """SDGC-279: la ejecución programada envía los recordatorios, por comando o por endpoint."""

    def setUp(self):
        ahora = timezone.now()
        conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=conf, nombre='IA')
        autor = usuario_con_rol('autor@x.co', 'AUTOR')
        admin = usuario_con_rol('admin@x.co', 'ADMIN')
        articulo = crear_articulo(conf, linea, autor, titulo='Redes neuronales')
        Plazo.objects.create(
            id_conferencia=conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=ahora - timedelta(days=10), fecha_fin=ahora + timedelta(days=1),
        )
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=self.evaluador, id_usuario_asigna=admin,
        )

    def ejecutar(self, **encabezados):
        return self.client.post(URL, **encabezados)

    # --- Endpoint -------------------------------------------------------------------------

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_con_la_clave_correcta_envia_los_recordatorios_y_devuelve_el_resumen(self):
        respuesta = self.ejecutar(HTTP_X_RECORDATORIOS_TOKEN=CLAVE)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['enviados'], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['eva@x.co'])

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_ejecutarlo_varias_veces_no_repite_el_recordatorio(self):
        self.ejecutar(HTTP_X_RECORDATORIOS_TOKEN=CLAVE)
        respuesta = self.ejecutar(HTTP_X_RECORDATORIOS_TOKEN=CLAVE)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['enviados'], 0)
        self.assertEqual(respuesta.data['repetidos'], 1)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_sin_clave_o_con_clave_incorrecta_responde_403_y_no_envia_nada(self):
        for encabezados in ({}, {'HTTP_X_RECORDATORIOS_TOKEN': 'otra'},
                            {'HTTP_X_RECORDATORIOS_TOKEN': ''}):
            respuesta = self.ejecutar(**encabezados)
            self.assertEqual(respuesta.status_code, 403)
            self.assertEqual(respuesta.data['detail'], MENSAJE_NO_AUTORIZADO)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(RecordatorioEvaluador.objects.count(), 0)

    @override_settings(RECORDATORIOS_TOKEN='')
    def test_sin_clave_configurada_el_endpoint_esta_deshabilitado(self):
        for encabezados in ({}, {'HTTP_X_RECORDATORIOS_TOKEN': ''}):
            respuesta = self.ejecutar(**encabezados)
            self.assertEqual(respuesta.status_code, 404)
            self.assertEqual(respuesta.data['detail'], MENSAJE_DESHABILITADO)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_un_usuario_autenticado_sin_la_clave_tampoco_puede_ejecutarlo(self):
        self.client.force_authenticate(usuario_con_rol('admin2@x.co', 'ADMIN'))
        self.assertEqual(self.ejecutar().status_code, 403)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_solo_acepta_post(self):
        for metodo in (self.client.get, self.client.put, self.client.delete):
            respuesta = metodo(URL, HTTP_X_RECORDATORIOS_TOKEN=CLAVE)
            self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(RECORDATORIOS_TOKEN=CLAVE)
    def test_la_respuesta_no_incluye_datos_de_evaluadores(self):
        respuesta = self.ejecutar(HTTP_X_RECORDATORIOS_TOKEN=CLAVE)
        self.assertEqual(
            set(respuesta.data), {'revisadas', 'enviados', 'fallidos', 'lejanos', 'repetidos'}
        )

    # --- Comando --------------------------------------------------------------------------

    def test_el_comando_envia_los_recordatorios_y_muestra_el_resumen(self):
        salida = StringIO()
        call_command('enviar_recordatorios', stdout=salida)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('1 enviados', salida.getvalue())
        self.assertIn('0 fallidos', salida.getvalue())

    def test_el_comando_tampoco_repite_recordatorios(self):
        call_command('enviar_recordatorios', stdout=StringIO())
        salida = StringIO()
        call_command('enviar_recordatorios', stdout=salida)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('0 enviados', salida.getvalue())
        self.assertIn('1 ya recordados', salida.getvalue())

    def test_el_comando_sin_pendientes_no_envia_nada(self):
        AsignacionEvaluador.objects.all().delete()
        salida = StringIO()
        call_command('enviar_recordatorios', stdout=salida)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn('0 enviados', salida.getvalue())
