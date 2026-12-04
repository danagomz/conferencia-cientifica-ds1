"""SDGC-383 (HU-033): política de anticipación y periodicidad de los recordatorios a evaluadores.

Las pruebas simulan el programador que ejecuta los recordatorios cada hora (SDGC-279) y revisan
que cada evaluación pendiente reciba como máximo dos recordatorios: 48 h y 24 h antes del cierre.
"""
from datetime import datetime, timedelta, timezone as tz
from unittest import mock

from django.conf import settings
from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AsignacionEvaluador, Evaluacion, RecordatorioEvaluador
from .recordatorios import generar_y_enviar_recordatorios
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version

CIERRE = datetime(2026, 12, 10, 23, 0, tzinfo=tz.utc)


class PoliticaRecordatoriosTests(APITestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, titulo='Redes neuronales')
        self.version = crear_version(self.articulo, self.autor)
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=CIERRE - timedelta(days=15), fecha_fin=CIERRE,
        )
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.admin,
        )

    def ejecutar_cada_hora(self, desde, hasta, minutos_de_retraso=0):
        """Ejecuta los recordatorios cada hora entre las dos fechas, como lo hace el programador."""
        ahora = desde + timedelta(minutes=minutos_de_retraso)
        while ahora <= hasta:
            generar_y_enviar_recordatorios(ahora)
            ahora += timedelta(hours=1)

    def horas_antes_del_cierre_de_cada_envio(self):
        envios = RecordatorioEvaluador.objects.filter(
            estado_envio=RecordatorioEvaluador.ESTADO_ENVIADO
        ).order_by('fecha_envio')
        return [(CIERRE - envio.fecha_envio) / timedelta(hours=1) for envio in envios]

    def test_los_valores_por_defecto_son_dos_dias_24_horas_y_dos_recordatorios(self):
        self.assertEqual(settings.RECORDATORIO_ANTICIPACION_DIAS, 2)
        self.assertEqual(settings.RECORDATORIO_INTERVALO_HORAS, 24)
        self.assertEqual(settings.RECORDATORIO_MAXIMO_POR_EVALUACION, 2)

    def test_con_ejecucion_cada_hora_llegan_dos_recordatorios_48_y_24_horas_antes(self):
        self.ejecutar_cada_hora(CIERRE - timedelta(days=4), CIERRE)

        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(self.horas_antes_del_cierre_de_cada_envio(), [48, 24])

    def test_no_se_envia_un_tercer_recordatorio_en_el_momento_del_cierre(self):
        self.ejecutar_cada_hora(CIERRE - timedelta(days=3), CIERRE)

        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(generar_y_enviar_recordatorios(CIERRE)['enviados'], 0)

    def test_con_retrasos_del_programador_siguen_siendo_maximo_dos(self):
        for retraso in (3, 17, 45):
            RecordatorioEvaluador.objects.all().delete()
            mail.outbox = []
            self.ejecutar_cada_hora(CIERRE - timedelta(days=3), CIERRE, minutos_de_retraso=retraso)
            self.assertEqual(len(mail.outbox), 2, f'retraso de {retraso} minutos')

    def test_una_asignacion_cercana_al_cierre_recibe_un_solo_recordatorio(self):
        AsignacionEvaluador.objects.all().delete()
        AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.admin,
        )
        self.ejecutar_cada_hora(CIERRE - timedelta(hours=10), CIERRE)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.horas_antes_del_cierre_de_cada_envio(), [10])

    def test_si_el_evaluador_registra_la_evaluacion_no_recibe_el_segundo(self):
        self.ejecutar_cada_hora(CIERRE - timedelta(days=3), CIERRE - timedelta(hours=30))
        self.assertEqual(len(mail.outbox), 1)

        Evaluacion.objects.create(
            id_asignacion=self.asignacion, id_version=self.version, comentarios='Bien',
            decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
        )
        self.ejecutar_cada_hora(CIERRE - timedelta(hours=29), CIERRE)

        self.assertEqual(len(mail.outbox), 1)

    def test_un_envio_fallido_no_cuenta_para_el_maximo(self):
        with mock.patch('articulos.recordatorios.send_mail', side_effect=OSError('sin conexión')):
            generar_y_enviar_recordatorios(CIERRE - timedelta(hours=48))
        self.ejecutar_cada_hora(CIERRE - timedelta(hours=47), CIERRE)

        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(
            RecordatorioEvaluador.objects.filter(
                estado_envio=RecordatorioEvaluador.ESTADO_FALLIDO).count(),
            1,
        )

    def test_si_el_comite_amplia_la_fecha_limite_se_vuelve_a_recordar(self):
        self.ejecutar_cada_hora(CIERRE - timedelta(days=3), CIERRE - timedelta(hours=1))
        self.assertEqual(len(mail.outbox), 2)

        nuevo_cierre = CIERRE + timedelta(days=3)
        self.plazo.fecha_fin = nuevo_cierre
        self.plazo.save()
        self.ejecutar_cada_hora(CIERRE, nuevo_cierre)

        self.assertEqual(len(mail.outbox), 4)

    @override_settings(RECORDATORIO_MAXIMO_POR_EVALUACION=1)
    def test_el_maximo_se_puede_cambiar_por_configuracion(self):
        self.ejecutar_cada_hora(CIERRE - timedelta(days=3), CIERRE)

        self.assertEqual(len(mail.outbox), 1)
