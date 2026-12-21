from django.core import mail
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .decision_comite import MENSAJE_FUNDAMENTOS_CON_JURADO, MENSAJE_SOLO_COMITE
from .models import AsignacionEvaluador, DecisionComite, Evaluacion, NotificacionDecision
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class PermisosYAnonimatoDecisionTests(APITestCase):
    """SDGC-225: permisos del comité y que los autores no conozcan a los jurados."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor, estado='EN_REVISION')
        self.version = crear_version(self.articulo, self.autor)
        self.jurados = []
        for i, (nombre, apellido) in enumerate([('Marta', 'Quintero'), ('Pedro', 'Salazar'),
                                                ('Rosa', 'Cifuentes')]):
            jurado = usuario_con_rol(f'jurado{i}@univalle.edu.co', 'COMITE')
            jurado.first_name, jurado.last_name = nombre, apellido
            jurado.save()
            self.jurados.append(jurado)
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=jurado, id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.version, comentarios='Buen trabajo.',
                decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
            )
        self.url = f'/api/articulos/{self.articulo.pk}/decision-comite/'

    def decidir(self, fundamentos, usuario=None):
        self.client.force_authenticate(usuario or self.comite)
        return self.client.post(
            self.url, {'decision': 'ACEPTADO', 'fundamentos': fundamentos}, format='json'
        )

    def assert_no_se_registro_nada(self):
        self.assertEqual(DecisionComite.objects.count(), 0)
        self.assertEqual(NotificacionDecision.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'EN_REVISION')

    # --- permisos del comité -------------------------------------------------------------

    def test_solo_un_usuario_con_rol_comite_puede_registrar(self):
        for usuario in (self.autor, self.admin):
            respuesta = self.decidir('Cumple los criterios.', usuario)
            self.assertEqual(respuesta.status_code, 403)
            self.assertEqual(respuesta.json()['detail'], MENSAJE_SOLO_COMITE)
        self.assert_no_se_registro_nada()

    def test_un_usuario_autenticado_sin_roles_no_puede_registrar(self):
        from django.contrib.auth.models import User
        sin_rol = User.objects.create_user('sinrol@x.co', 'sinrol@x.co', 'Clave#12345')
        self.assertEqual(self.decidir('Cumple.', sin_rol).status_code, 403)
        self.assert_no_se_registro_nada()

    def test_un_comite_registra_aunque_no_sea_evaluador_del_articulo(self):
        self.assertEqual(self.decidir('Cumple los criterios.').status_code, 201)

    # --- los fundamentos no pueden revelar jurados ---------------------------------------

    def test_rechaza_fundamentos_que_mencionan_el_correo_de_un_jurado(self):
        respuesta = self.decidir('Según jurado1@univalle.edu.co el trabajo es sólido.')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['fundamentos'], [MENSAJE_FUNDAMENTOS_CON_JURADO])
        self.assert_no_se_registro_nada()

    def test_rechaza_fundamentos_que_mencionan_el_nombre_completo_de_un_jurado(self):
        for texto in ('La evaluadora Marta Quintero lo aprobó.',
                      'pedro   SALAZAR sugirió aceptarlo.',
                      'Rosa\nCifuentes estuvo de acuerdo.'):
            self.assertEqual(self.decidir(texto).status_code, 400, texto)
        self.assert_no_se_registro_nada()

    def test_un_nombre_suelto_o_un_texto_normal_no_se_rechaza(self):
        # Solo el nombre completo o el correo identifican al jurado; "Marta" sola no.
        self.assertEqual(
            self.decidir('Dos de tres evaluadores aceptaron. Marta es un nombre común.').status_code,
            201,
        )

    # --- los autores no ven a los jurados en ninguna respuesta de la HU ------------------

    def test_el_correo_y_las_respuestas_del_autor_no_incluyen_datos_de_jurados(self):
        self.assertEqual(self.decidir('Cumple los criterios.').status_code, 201)

        respuestas = [m.subject + m.body for m in mail.outbox]
        self.client.force_authenticate(self.autor)
        for url in (f'/api/articulos/{self.articulo.pk}/decision/',
                    f'/api/articulos/{self.articulo.pk}/evaluaciones/',
                    f'/api/articulos/{self.articulo.pk}/'):
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 200, url)
            respuestas.append(respuesta.content.decode())

        prohibido = ['jurado0@', 'jurado1@', 'jurado2@', 'Marta', 'Quintero', 'Pedro', 'Salazar',
                     'Rosa', 'Cifuentes', 'id_evaluador', 'id_asignacion', 'comite@x.co']
        for texto in respuestas:
            for dato in prohibido:
                self.assertNotIn(dato, texto, dato)

    def test_el_autor_no_puede_consultar_el_registro_de_envios_ni_la_decision_interna(self):
        self.decidir('Cumple los criterios.')
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get(self.url + 'notificaciones/').status_code, 403)
