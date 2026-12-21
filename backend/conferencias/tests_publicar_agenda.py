from datetime import time

from rest_framework.test import APIClient

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION

from .models import Conferencia
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import usuario_con_rol
from .publicar_agenda import (
    MENSAJE_SIN_PRESENTACIONES, MENSAJE_YA_PUBLICADA,
)


class PublicarAgendaTests(AgendaBase):
    """SDGC-385: aprobación y publicación explícita de la agenda."""

    def setUp(self):
        super().setUp()
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.url = f'/api/conferencias/{self.conf.pk}/publicar-agenda/'
        self.client.force_authenticate(self.admin)
        self.presentar(inicio=time(9, 0), fin=time(9, 30))

    def conferencia(self):
        return Conferencia.objects.get(pk=self.conf.pk)

    def test_administrador_publica_la_agenda(self):
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.data['agenda_publicada'])
        self.assertEqual(respuesta.data['total_presentaciones'], 1)
        conferencia = self.conferencia()
        self.assertTrue(conferencia.agenda_publicada)
        self.assertIsNotNone(conferencia.fecha_publicacion_agenda)

    def test_miembro_del_comite_tambien_publica(self):
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.client.post(self.url).status_code, 200)

    def test_agenda_ya_publicada_da_409_y_no_cambia_la_fecha(self):
        self.client.post(self.url)
        fecha = self.conferencia().fecha_publicacion_agenda
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.data['error'], MENSAJE_YA_PUBLICADA)
        self.assertEqual(self.conferencia().fecha_publicacion_agenda, fecha)

    def test_agenda_sin_presentaciones_no_se_publica(self):
        from .models import PresentacionAgenda
        PresentacionAgenda.objects.all().delete()
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['agenda'], [MENSAJE_SIN_PRESENTACIONES])
        self.assertFalse(self.conferencia().agenda_publicada)

    def test_agenda_con_problemas_no_se_publica_y_los_informa(self):
        self.presentar(inicio=time(9, 30), fin=time(9, 40))
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 400)
        self.assertTrue(any('dura 10 minutos' in p for p in respuesta.data['agenda']))
        self.assertFalse(self.conferencia().agenda_publicada)

    def test_articulo_deshabilitado_o_sin_aval_impide_publicar(self):
        articulo = self.sesion.presentaciones.first().id_articulo
        articulo.habilitado = False
        articulo.save()
        respuesta = self.client.post(self.url)
        self.assertEqual(respuesta.status_code, 400)
        self.assertTrue(any('ya no está habilitado' in p for p in respuesta.data['agenda']))
        articulo.habilitado = True
        articulo.estado_articulo = 'RECHAZADO'
        articulo.save()
        self.assertEqual(self.client.post(self.url).status_code, 400)
        articulo.estado_articulo = ESTADO_CON_AVAL_PRESENTACION
        articulo.save()
        self.assertEqual(self.client.post(self.url).status_code, 200)

    def test_autor_y_sin_sesion_no_pueden_publicar(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertFalse(self.conferencia().agenda_publicada)
        self.assertIn(APIClient().post(self.url).status_code, (401, 403))

    def test_conferencia_inexistente_da_404(self):
        self.assertEqual(self.client.post('/api/conferencias/99999/publicar-agenda/').status_code, 404)

    def test_una_agenda_publicada_ya_no_se_puede_regenerar(self):
        self.client.post(self.url)
        respuesta = self.client.post(f'/api/conferencias/{self.conf.pk}/generar-agenda/')
        self.assertEqual(respuesta.status_code, 409)
