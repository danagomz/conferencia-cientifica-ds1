from datetime import datetime, timedelta, timezone as tz
from unittest import mock
from zoneinfo import ZoneInfo

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AsignacionEvaluador, Evaluacion, RecordatorioEvaluador
from .recordatorios import generar_y_enviar_recordatorios
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class RecordatoriosEvaluadoresTests(APITestCase):
    """SDGC-287: generación y envío de recordatorios a evaluadores con evaluación pendiente."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, titulo='Redes neuronales')
        self.version = crear_version(self.articulo, self.autor)
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=self.ahora - timedelta(days=10), fecha_fin=self.ahora + timedelta(days=1),
        )
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.evaluador.first_name = 'Marta'
        self.evaluador.save()
        self.asignacion = self.asignar(self.evaluador)

    def asignar(self, evaluador, articulo=None):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo or self.articulo, id_evaluador=evaluador,
            id_usuario_asigna=self.admin,
        )

    def mover_plazo(self, dias):
        self.plazo.fecha_fin = self.ahora + timedelta(days=dias)
        self.plazo.save()

    def test_envia_un_recordatorio_al_correo_del_evaluador_con_articulo_y_fecha_limite(self):
        resumen = generar_y_enviar_recordatorios(self.ahora)

        self.assertEqual(resumen['enviados'], 1)
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['eva@x.co'])
        self.assertIn('Redes neuronales', correo.subject)
        self.assertIn('Marta', correo.body)
        self.assertIn('Redes neuronales', correo.body)
        limite = self.plazo.fecha_fin.astimezone(ZoneInfo('America/Bogota')).strftime('%d/%m/%Y %H:%M')
        self.assertIn(limite, correo.body)

    def test_la_fecha_limite_se_muestra_en_la_zona_horaria_de_la_conferencia(self):
        self.plazo.fecha_fin = datetime(2026, 12, 5, 15, 0, tzinfo=tz.utc)
        self.plazo.save()
        ahora = datetime(2026, 12, 4, 15, 0, tzinfo=tz.utc)
        generar_y_enviar_recordatorios(ahora)
        self.assertIn('05/12/2026 10:00', mail.outbox[0].body)

    def test_el_correo_no_revela_autores_ni_otros_jurados(self):
        otro = usuario_con_rol('otro@x.co', 'COMITE')
        otro.first_name = 'Pedro'
        otro.save()
        self.asignar(otro)
        generar_y_enviar_recordatorios(self.ahora)

        for correo in mail.outbox:
            self.assertNotIn('Ana', correo.body)
            self.assertNotIn('Pérez', correo.body)
            self.assertNotIn('ana@x.co', correo.body)
            self.assertNotIn('autor@x.co', correo.body)
        cuerpos = {c.to[0]: c.body for c in mail.outbox}
        self.assertNotIn('Pedro', cuerpos['eva@x.co'])
        self.assertNotIn('Marta', cuerpos['otro@x.co'])

    def test_cada_evaluador_recibe_solo_la_informacion_de_sus_articulos(self):
        otro_articulo = crear_articulo(self.conf, self.linea, self.autor, titulo='Bases de datos')
        otro = usuario_con_rol('otro@x.co', 'COMITE')
        self.asignar(otro, otro_articulo)
        generar_y_enviar_recordatorios(self.ahora)

        cuerpos = {c.to[0]: c.body for c in mail.outbox}
        self.assertIn('Redes neuronales', cuerpos['eva@x.co'])
        self.assertNotIn('Bases de datos', cuerpos['eva@x.co'])
        self.assertIn('Bases de datos', cuerpos['otro@x.co'])
        self.assertNotIn('Redes neuronales', cuerpos['otro@x.co'])

    def test_guarda_el_registro_del_envio(self):
        generar_y_enviar_recordatorios(self.ahora)
        registro = RecordatorioEvaluador.objects.get()
        self.assertEqual(registro.id_asignacion, self.asignacion)
        self.assertEqual(registro.destinatario, 'eva@x.co')
        self.assertEqual(registro.estado_envio, RecordatorioEvaluador.ESTADO_ENVIADO)
        self.assertEqual(registro.fecha_limite, self.plazo.fecha_fin)

    def test_no_envia_si_el_plazo_aun_esta_lejos(self):
        self.mover_plazo(10)
        resumen = generar_y_enviar_recordatorios(self.ahora)
        self.assertEqual(resumen['enviados'], 0)
        self.assertEqual(resumen['lejanos'], 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_envia_cuando_faltan_exactamente_los_dias_de_anticipacion(self):
        self.mover_plazo(2)
        self.assertEqual(generar_y_enviar_recordatorios(self.ahora)['enviados'], 1)

    def test_no_envia_si_la_evaluacion_ya_fue_registrada(self):
        Evaluacion.objects.create(
            id_asignacion=self.asignacion, id_version=self.version, comentarios='c',
            decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
        )
        resumen = generar_y_enviar_recordatorios(self.ahora)
        self.assertEqual(resumen['revisadas'], 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_envia_despues_de_vencido_el_plazo(self):
        resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(days=2))
        self.assertEqual(resumen['revisadas'], 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_repite_el_recordatorio_dentro_del_intervalo(self):
        generar_y_enviar_recordatorios(self.ahora)
        resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(hours=3))
        self.assertEqual(resumen['enviados'], 0)
        self.assertEqual(resumen['repetidos'], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(RecordatorioEvaluador.objects.count(), 1)

    def test_vuelve_a_recordar_pasado_el_intervalo(self):
        self.mover_plazo(3)
        generar_y_enviar_recordatorios(self.ahora + timedelta(days=1))
        resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(days=1, hours=25))
        self.assertEqual(resumen['enviados'], 1)
        self.assertEqual(len(mail.outbox), 2)

    def test_un_correo_fallido_queda_registrado_y_se_reintenta_despues(self):
        with mock.patch('articulos.recordatorios.send_mail', side_effect=Exception('Brevo caído')):
            resumen = generar_y_enviar_recordatorios(self.ahora)
        self.assertEqual(resumen['fallidos'], 1)
        self.assertEqual(
            RecordatorioEvaluador.objects.get().estado_envio, RecordatorioEvaluador.ESTADO_FALLIDO
        )

        resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(minutes=5))
        self.assertEqual(resumen['enviados'], 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_un_correo_fallido_no_detiene_a_los_demas_evaluadores(self):
        otro = usuario_con_rol('otro@x.co', 'COMITE')
        self.asignar(otro)
        enviar_real = mail.send_mail
        llamadas = []

        def falla_el_primero(*args, **kwargs):
            llamadas.append(args)
            if len(llamadas) == 1:
                raise Exception('Brevo caído')
            return enviar_real(*args, **kwargs)

        with mock.patch('articulos.recordatorios.send_mail', side_effect=falla_el_primero):
            resumen = generar_y_enviar_recordatorios(self.ahora)
        self.assertEqual((resumen['enviados'], resumen['fallidos']), (1, 1))

    def test_la_politica_se_puede_cambiar_por_configuracion(self):
        self.mover_plazo(5)
        self.assertEqual(generar_y_enviar_recordatorios(self.ahora)['enviados'], 0)
        with override_settings(RECORDATORIO_ANTICIPACION_DIAS=7):
            self.assertEqual(generar_y_enviar_recordatorios(self.ahora)['enviados'], 1)

        with override_settings(RECORDATORIO_ANTICIPACION_DIAS=7, RECORDATORIO_INTERVALO_HORAS=1):
            resumen = generar_y_enviar_recordatorios(self.ahora + timedelta(hours=2))
        self.assertEqual(resumen['enviados'], 1)

    def test_sin_evaluaciones_pendientes_no_envia_nada(self):
        AsignacionEvaluador.objects.all().delete()
        self.assertEqual(
            generar_y_enviar_recordatorios(self.ahora),
            {'revisadas': 0, 'enviados': 0, 'fallidos': 0, 'lejanos': 0, 'repetidos': 0},
        )
        self.assertEqual(len(mail.outbox), 0)
