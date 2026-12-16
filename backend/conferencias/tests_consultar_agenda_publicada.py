
"""SDGC-316 (HU-024): pruebas de consulta de agenda general publicada."""

from datetime import time

from django.urls import reverse
from rest_framework.test import APITestCase

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION

from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import usuario_con_rol


class ConsultarAgendaPublicadaTests(AgendaBase):
    """Verifica la consulta de la agenda publicada por usuarios autenticados."""

    def setUp(self):
        super().setUp()
        self.url = reverse(
            'consultar-agenda-publicada',
            kwargs={'id_conferencia': self.conf.pk},
        )
        self.usuario = usuario_con_rol('consulta@x.co', 'AUTOR')
        self.client.force_authenticate(self.usuario)

    def test_informa_cuando_la_agenda_no_esta_publicada(self):
        self.presentar()

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.data['agenda_publicada'])
        self.assertEqual(respuesta.data['estado'], 'NO_PUBLICADA')
        self.assertEqual(respuesta.data['dias'], [])
        self.assertIn('mensaje', respuesta.data)

    def test_consulta_dias_sesiones_descansos_y_presentaciones(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        self.descanso(time(10, 0), time(10, 15))
        articulo = self.articulo(titulo='Inteligencia artificial')
        self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.data['agenda_publicada'])
        self.assertEqual(respuesta.data['estado'], 'PUBLICADA')

        dia = respuesta.data['dias'][0]
        self.assertEqual(str(dia['fecha']), '2027-03-01')
        self.assertEqual(dia['orden'], 1)

        self.assertEqual(dia['descansos'][0]['nombre'], 'Café')
        self.assertEqual(dia['descansos'][0]['hora_inicio'], '10:00')

        sesion = dia['sesiones'][0]
        self.assertEqual(sesion['hora_inicio'], '09:00')
        self.assertEqual(sesion['hora_fin'], '10:00')
        self.assertEqual(sesion['sala']['nombre'], 'Sala 1')
        self.assertEqual(sesion['linea_tematica']['nombre'], 'IA')

        presentacion = sesion['presentaciones'][0]
        self.assertEqual(
            presentacion['articulo']['titulo'],
            'Inteligencia artificial',
        )
        self.assertEqual(
            presentacion['articulo']['autores'][0]['nombre'],
            'Ana Pérez',
        )

    def test_excluye_articulos_deshabilitados(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        habilitado = self.articulo(titulo='Artículo visible')
        deshabilitado = self.articulo(
            titulo='Artículo no visible',
            habilitado=False,
        )

        self.presentar(articulo=habilitado, orden=1)
        self.presentar(articulo=deshabilitado, orden=2)

        respuesta = self.client.get(self.url)

        presentaciones = respuesta.data['dias'][0]['sesiones'][0]['presentaciones']
        titulos = [
            p['articulo']['titulo']
            for p in presentaciones
        ]

        self.assertEqual(titulos, ['Artículo visible'])

    def test_excluye_articulos_que_perdieron_el_aval(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        con_aval = self.articulo(titulo='Artículo con aval')
        sin_aval = self.articulo(
            titulo='Artículo sin aval',
            estado='ACEPTADO',
        )

        self.presentar(articulo=con_aval, orden=1)
        self.presentar(articulo=sin_aval, orden=2)

        respuesta = self.client.get(self.url)

        presentaciones = respuesta.data['dias'][0]['sesiones'][0]['presentaciones']
        titulos = [
            p['articulo']['titulo']
            for p in presentaciones
        ]

        self.assertEqual(titulos, ['Artículo con aval'])

    def test_conserva_sesion_aunque_no_tenga_presentaciones_visibles(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        deshabilitado = self.articulo(
            titulo='Artículo deshabilitado',
            habilitado=False,
        )
        self.presentar(articulo=deshabilitado)

        respuesta = self.client.get(self.url)

        sesiones = respuesta.data['dias'][0]['sesiones']
        self.assertEqual(len(sesiones), 1)
        self.assertEqual(sesiones[0]['presentaciones'], [])

    def test_no_expone_datos_privados_de_autores_ni_evaluadores(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        self.presentar()

        respuesta = self.client.get(self.url)

        presentacion = respuesta.data['dias'][0]['sesiones'][0]['presentaciones'][0]
        autor = presentacion['articulo']['autores'][0]

        self.assertEqual(set(autor.keys()), {'nombre'})
        self.assertNotIn('email', autor)
        self.assertNotIn('institucion', autor)
        self.assertNotIn('evaluadores', presentacion['articulo'])

    def test_usuario_sin_autenticacion_no_puede_consultar(self):
        self.client.force_authenticate(user=None)

        respuesta = self.client.get(self.url)

        self.assertIn(respuesta.status_code, (401, 403))

    def test_consulta_refleja_cambios_actuales_de_la_agenda(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

        articulo = self.articulo(titulo='Artículo inicialmente visible')
        self.presentar(articulo=articulo)

        primera_respuesta = self.client.get(self.url)
        self.assertEqual(
            len(primera_respuesta.data['dias'][0]['sesiones'][0]['presentaciones']),
            1,
        )

        articulo.habilitado = False
        articulo.save(update_fields=['habilitado'])

        segunda_respuesta = self.client.get(self.url)
        self.assertEqual(
            segunda_respuesta.data['dias'][0]['sesiones'][0]['presentaciones'],
            [],
        )

    def test_administrador_puede_consultar_agenda(self):
        administrador = usuario_con_rol('admin_consulta@x.co', 'ADMIN')
        self.client.force_authenticate(administrador)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)

    def test_comite_puede_consultar_agenda(self):
        comite = usuario_con_rol('comite_consulta@x.co', 'COMITE')
        self.client.force_authenticate(comite)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
