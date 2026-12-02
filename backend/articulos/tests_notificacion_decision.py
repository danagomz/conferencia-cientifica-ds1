from unittest.mock import patch

from django.core import mail
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .decision_comite import MENSAJE_NO_ES_TU_ARTICULO, MENSAJE_SIN_DECISION, MENSAJE_SOLO_COMITE
from .models import AsignacionEvaluador, AutorArticulo, DecisionComite, Evaluacion, NotificacionDecision
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class NotificacionDecisionTests(APITestCase):
    """SDGC-379: correo de la decisión a los autores y registro de su envío y consulta."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.otro_autor = usuario_con_rol('otroautor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor, titulo='Redes neuronales',
                                       estado='EN_REVISION')
        self.coautor = AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=None, nombres='Luis', apellidos='Mora',
            email='luis@x.co', institucion='Univalle', orden_autoria=2,
        )
        self.version = crear_version(self.articulo, self.autor)
        self.evaluadores = [usuario_con_rol(f'jurado{i}@x.co', 'COMITE') for i in range(3)]
        for evaluador in self.evaluadores:
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.version,
                comentarios='Comentario privado del jurado', decision='ACEPTAR',
                estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
            )
        self.url = f'/api/articulos/{self.articulo.pk}/decision-comite/'
        self.url_autor = f'/api/articulos/{self.articulo.pk}/decision/'
        self.url_envios = self.url + 'notificaciones/'

    def decidir(self):
        self.client.force_authenticate(self.comite)
        return self.client.post(
            self.url, {'decision': 'ACEPTADO', 'fundamentos': 'Cumple los criterios.'},
            format='json',
        )

    def test_al_decidir_se_envia_un_correo_a_cada_autor(self):
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()['notificaciones'], {'enviadas': 2, 'fallidas': 0})
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ['ana@x.co', 'luis@x.co'])
        mensaje = mail.outbox[0]
        self.assertIn('Redes neuronales', mensaje.subject)
        self.assertIn('aceptado', mensaje.body)
        self.assertIn('Cumple los criterios.', mensaje.body)

    def test_el_correo_no_revela_datos_de_los_jurados(self):
        self.decidir()
        for mensaje in mail.outbox:
            texto = mensaje.subject + mensaje.body
            self.assertNotIn('jurado', texto)
            self.assertNotIn('Comentario privado del jurado', texto)
            self.assertNotIn('comite@x.co', texto)

    def test_cada_envio_queda_registrado(self):
        self.decidir()
        notificaciones = NotificacionDecision.objects.order_by('destinatario')
        self.assertEqual([n.destinatario for n in notificaciones], ['ana@x.co', 'luis@x.co'])
        for n in notificaciones:
            self.assertEqual(n.estado_envio, 'ENVIADA')
            self.assertIsNone(n.fecha_consulta)
            self.assertEqual(n.id_decision, DecisionComite.objects.get())

    def test_un_autor_repetido_recibe_un_solo_correo(self):
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=None, nombres='Ana', apellidos='Dup',
            email='ANA@x.co', institucion='U', orden_autoria=3,
        )
        self.decidir()
        self.assertEqual(len(mail.outbox), 2)

    def test_si_un_correo_falla_la_decision_se_conserva_y_queda_fallida(self):
        enviar = [None, Exception('Brevo no respondió')]

        def falla_el_segundo(*args, **kwargs):
            resultado = enviar.pop(0)
            if resultado:
                raise resultado
            return 1

        with patch('articulos.notificacion_decision.send_mail', side_effect=falla_el_segundo):
            respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()['notificaciones'], {'enviadas': 1, 'fallidas': 1})
        self.assertEqual(DecisionComite.objects.count(), 1)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'ACEPTADO')
        self.assertEqual(
            sorted(NotificacionDecision.objects.values_list('estado_envio', flat=True)),
            ['ENVIADA', 'FALLIDA'],
        )

    def test_una_decision_rechazada_no_envia_correos(self):
        self.client.force_authenticate(self.comite)
        respuesta = self.client.post(self.url, {'decision': 'RECHAZADO', 'fundamentos': 'x'},
                                     format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(NotificacionDecision.objects.count(), 0)

    def test_el_autor_consulta_la_decision_sin_datos_de_jurados_y_queda_registrado(self):
        self.decidir()
        self.client.force_authenticate(self.autor)
        respuesta = self.client.get(self.url_autor)
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['decision'], 'ACEPTADO')
        self.assertEqual(cuerpo['fundamentos'], 'Cumple los criterios.')
        for campo in ('id_usuario_decide', 'total_aceptaciones', 'total_rechazos'):
            self.assertNotIn(campo, cuerpo)
        propia = NotificacionDecision.objects.get(destinatario='ana@x.co')
        ajena = NotificacionDecision.objects.get(destinatario='luis@x.co')
        self.assertIsNotNone(propia.fecha_consulta)
        self.assertIsNone(ajena.fecha_consulta)

    def test_la_primera_consulta_es_la_que_se_registra(self):
        self.decidir()
        self.client.force_authenticate(self.autor)
        self.client.get(self.url_autor)
        primera = NotificacionDecision.objects.get(destinatario='ana@x.co').fecha_consulta
        self.client.get(self.url_autor)
        self.assertEqual(NotificacionDecision.objects.get(destinatario='ana@x.co').fecha_consulta,
                         primera)

    def test_autor_sin_decision_registrada_recibe_404(self):
        self.client.force_authenticate(self.autor)
        respuesta = self.client.get(self.url_autor)
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_SIN_DECISION)

    def test_autor_de_otro_articulo_no_puede_consultar_la_decision(self):
        self.decidir()
        self.client.force_authenticate(self.otro_autor)
        respuesta = self.client.get(self.url_autor)
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_NO_ES_TU_ARTICULO)

    def test_comite_y_admin_no_usan_la_consulta_del_autor(self):
        self.decidir()
        for usuario in (self.comite, self.admin):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.client.get(self.url_autor).status_code, 403)

    def test_el_comite_consulta_los_envios_y_las_consultas(self):
        self.decidir()
        self.client.force_authenticate(self.autor)
        self.client.get(self.url_autor)
        self.client.force_authenticate(self.comite)
        cuerpo = self.client.get(self.url_envios).json()
        self.assertEqual(cuerpo['total'], 2)
        por_correo = {n['destinatario']: n for n in cuerpo['notificaciones']}
        self.assertEqual(por_correo['ana@x.co']['estado_envio'], 'ENVIADA')
        self.assertIsNotNone(por_correo['ana@x.co']['fecha_consulta'])
        self.assertIsNone(por_correo['luis@x.co']['fecha_consulta'])

    def test_solo_el_comite_consulta_los_envios(self):
        self.decidir()
        for usuario in (self.autor, self.admin):
            self.client.force_authenticate(usuario)
            respuesta = self.client.get(self.url_envios)
            self.assertEqual(respuesta.status_code, 403)
            self.assertEqual(respuesta.json()['detail'], MENSAJE_SOLO_COMITE)

    def test_envios_sin_decision_responde_404(self):
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.client.get(self.url_envios).status_code, 404)

    def test_exigen_sesion_iniciada(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url_autor).status_code, 401)
        self.assertEqual(self.client.get(self.url_envios).status_code, 401)
