
from datetime import time

from rest_framework import status

from .models import ConfiguracionAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import usuario_con_rol


class ConsultarAgendaEdicionTests(AgendaBase):

    def consultar(self):
        return self.client.get(
            f'/api/conferencias/{self.conf.pk}/agenda/edicion/'
        )

    def test_comite_activo_consulta_agenda_en_preparacion(self):
        self.usuario_comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.client.force_authenticate(user=self.usuario_comite)

        articulo = self.articulo()
        self.presentar(articulo=articulo)

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertFalse(respuesta.data['agenda_publicada'])
        self.assertEqual(len(respuesta.data['dias']), 1)
        self.assertEqual(len(respuesta.data['dias'][0]['sesiones']), 1)

        presentacion = respuesta.data['dias'][0]['sesiones'][0]['presentaciones'][0]
        self.assertEqual(presentacion['articulo']['titulo'], articulo.titulo)
        self.assertEqual(
            presentacion['articulo']['autores'][0]['email'],
            'ana@x.co',
        )

    def test_comite_activo_consulta_agenda_publicada(self):
        self.usuario_comite = usuario_con_rol('comite2@x.co', 'COMITE')
        self.client.force_authenticate(user=self.usuario_comite)

        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertTrue(respuesta.data['agenda_publicada'])

    def test_incluye_configuracion_de_horario(self):
        self.usuario_comite = usuario_con_rol('comite3@x.co', 'COMITE')
        self.client.force_authenticate(user=self.usuario_comite)

        ConfiguracionAgenda.objects.create(
            id_conferencia=self.conf,
            hora_inicio_jornada=time(8, 0),
            hora_fin_jornada=time(18, 0),
        )

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            respuesta.data['configuracion']['hora_inicio_jornada'],
            '08:00:00',
        )
        self.assertEqual(
            respuesta.data['configuracion']['hora_fin_jornada'],
            '18:00:00',
        )

    def test_administrador_sin_rol_comite_no_puede_consultar(self):
        administrador = usuario_con_rol('admin@x.co', 'ADMIN')
        self.client.force_authenticate(user=administrador)

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_miembro_comite_inactivo_no_puede_consultar(self):
        comite = usuario_con_rol('comiteinactivo@x.co', 'COMITE')
        comite.is_active = False
        comite.save(update_fields=['is_active'])

        self.client.force_authenticate(user=comite)

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_autor_no_puede_consultar(self):
        self.client.force_authenticate(user=self.autor)

        respuesta = self.consultar()

        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_usuario_anonimo_no_puede_consultar(self):
        respuesta = self.consultar()

        self.assertIn(
            respuesta.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_conferencia_inexistente_responde_not_found(self):
        comite = usuario_con_rol('comite404@x.co', 'COMITE')
        self.client.force_authenticate(user=comite)

        respuesta = self.client.get(
            '/api/conferencias/999999/agenda/edicion/'
        )

        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_consultar_no_modifica_la_agenda(self):
        comite = usuario_con_rol('comitelectura@x.co', 'COMITE')
        self.client.force_authenticate(user=comite)

        articulo = self.articulo()
        presentacion = self.presentar(articulo=articulo)
        hora_original = presentacion.hora_inicio

        respuesta = self.consultar()

        presentacion.refresh_from_db()
        self.conf.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(presentacion.hora_inicio, hora_original)
        self.assertFalse(self.conf.agenda_publicada)
