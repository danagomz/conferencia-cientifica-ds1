"""SDGC-391 (HU-023): aviso por correo a los autores cuando cambia una agenda publicada."""
from datetime import time
from unittest.mock import patch

from django.core import mail
from rest_framework import status

from articulos.models import AutorArticulo

from .models import SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import usuario_con_rol


class AvisoCambiosAgendaTests(AgendaBase):

    def setUp(self):
        super().setUp()
        self.comite = usuario_con_rol('comite_aviso@x.co', 'COMITE')
        self.client.force_authenticate(user=self.comite)

    def publicar_agenda(self):
        self.conf.agenda_publicada = True
        self.conf.save(update_fields=['agenda_publicada'])

    def url(self, presentacion):
        return (
            f'/api/conferencias/{self.conf.pk}/agenda/'
            f'presentaciones/{presentacion.pk}/'
        )

    def agregar_coautor(self, articulo, correo='luis@x.co'):
        return AutorArticulo.objects.create(
            id_articulo=articulo, id_usuario=None, nombres='Luis', apellidos='Mora',
            email=correo, institucion='Univalle', orden_autoria=2,
        )

    def test_cambio_de_horario_en_agenda_publicada_avisa_a_cada_autor(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Redes neuronales')
        self.agregar_coautor(articulo)
        presentacion = self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))

        respuesta = self.client.patch(
            self.url(presentacion), {'hora_inicio': '09:30', 'hora_fin': '10:00'}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['avisos_autores'], {'enviados': 2, 'fallidos': 0})
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ['ana@x.co', 'luis@x.co'])

        mensaje = mail.outbox[0]
        self.assertIn('Redes neuronales', mensaje.subject)
        self.assertIn('09:00 - 09:30', mensaje.body)
        self.assertIn('09:30 - 10:00', mensaje.body)

    def test_cambio_de_sala_en_agenda_publicada_avisa_la_nueva_sala(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Artículo que cambia de sala')
        presentacion = self.presentar(articulo=articulo)
        sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=30)
        sesion2 = self.crear_sesion(sala=sala2)

        respuesta = self.client.patch(
            self.url(presentacion), {'id_sesion': sesion2.pk}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Sala 1', mail.outbox[0].body)
        self.assertIn('Sala 2', mail.outbox[0].body)

    def test_cambio_de_articulo_avisa_al_que_sale_y_al_que_entra(self):
        self.publicar_agenda()
        articulo_sale = self.articulo(titulo='Artículo que sale')
        articulo_entra = self.articulo(titulo='Artículo que entra')
        self.agregar_coautor(articulo_entra, correo='carla@x.co')
        presentacion = self.presentar(articulo=articulo_sale)

        respuesta = self.client.patch(
            self.url(presentacion), {'id_articulo': articulo_entra.pk}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        asuntos = sorted(m.subject for m in mail.outbox)
        self.assertEqual(len(asuntos), 3)
        self.assertEqual(sum('Artículo que sale' in a for a in asuntos), 1)
        self.assertEqual(sum('Artículo que entra' in a for a in asuntos), 2)

        aviso_sale = next(m for m in mail.outbox if 'Artículo que sale' in m.subject)
        self.assertIn('Programación nueva: Sin presentación programada', aviso_sale.body)

    def test_agenda_no_publicada_no_envia_correos(self):
        articulo = self.articulo(titulo='Agenda en preparación')
        presentacion = self.presentar(articulo=articulo)

        respuesta = self.client.patch(
            self.url(presentacion), {'hora_inicio': '09:30', 'hora_fin': '10:00'}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['avisos_autores'], {'enviados': 0, 'fallidos': 0})
        self.assertEqual(len(mail.outbox), 0)

    def test_sin_cambios_reales_no_envia_correos(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Sin cambios')
        presentacion = self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))

        respuesta = self.client.patch(
            self.url(presentacion), {'hora_inicio': '09:00', 'hora_fin': '09:30'}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_cambio_rechazado_por_conflicto_no_envia_correos(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Artículo con conflicto')
        presentacion = self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))
        self.presentar(articulo=self.articulo(titulo='Ocupa la sala'), inicio=time(9, 30),
                       fin=time(10, 0))

        respuesta = self.client.patch(
            self.url(presentacion), {'hora_inicio': '09:15', 'hora_fin': '09:45'}, format='json',
        )

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(len(mail.outbox), 0)

    def test_fallo_del_correo_no_deshace_el_cambio(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Correo caído')
        presentacion = self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))

        with patch('conferencias.aviso_cambios_agenda.send_mail', side_effect=Exception('caído')):
            respuesta = self.client.patch(
                self.url(presentacion), {'hora_inicio': '09:30', 'hora_fin': '10:00'},
                format='json',
            )

        presentacion.refresh_from_db()
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['avisos_autores'], {'enviados': 0, 'fallidos': 1})
        self.assertEqual(presentacion.hora_inicio, time(9, 30))

    def test_el_correo_no_incluye_datos_de_evaluacion(self):
        self.publicar_agenda()
        articulo = self.articulo(titulo='Privacidad')
        presentacion = self.presentar(articulo=articulo, inicio=time(9, 0), fin=time(9, 30))

        self.client.patch(
            self.url(presentacion), {'hora_inicio': '09:30', 'hora_fin': '10:00'}, format='json',
        )

        cuerpo = mail.outbox[0].body.lower()
        for palabra in ('evaluador', 'jurado', 'calificaci', 'comentario'):
            self.assertNotIn(palabra, cuerpo)
