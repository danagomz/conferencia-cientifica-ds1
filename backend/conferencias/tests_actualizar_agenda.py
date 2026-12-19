
from datetime import time

from rest_framework import status

from .models import SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import usuario_con_rol


class ActualizarAgendaTests(AgendaBase):

    def setUp(self):
        super().setUp()
        self.comite = usuario_con_rol('comite_edicion@x.co', 'COMITE')
        self.client.force_authenticate(user=self.comite)

    def url(self, presentacion):
        return (
            f'/api/conferencias/{self.conf.pk}/agenda/'
            f'presentaciones/{presentacion.pk}/'
        )

    def test_mover_presentacion_a_otra_sesion(self):
        articulo = self.articulo(titulo='Artículo para mover')
        presentacion = self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        sala2 = SalaAgenda.objects.create(
            id_conferencia=self.conf,
            nombre='Sala 2',
            capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2)

        respuesta = self.client.patch(
            self.url(presentacion),
            {'id_sesion': sesion2.pk},
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['id_sesion'], sesion2.pk)
        self.assertEqual(presentacion.id_sesion_id, sesion2.pk)
        self.assertEqual(presentacion.orden, 1)

    def test_cambiar_articulo_de_presentacion(self):
        articulo_original = self.articulo(titulo='Artículo original')
        articulo_nuevo = self.articulo(titulo='Artículo nuevo')

        presentacion = self.presentar(
            articulo=articulo_original,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.patch(
            self.url(presentacion),
            {'id_articulo': articulo_nuevo.pk},
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(presentacion.id_articulo_id, articulo_nuevo.pk)

    def test_modificar_horario_de_presentacion(self):
        articulo = self.articulo(titulo='Artículo con nuevo horario')
        presentacion = self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.patch(
            self.url(presentacion),
            {
                'hora_inicio': '09:30',
                'hora_fin': '10:00',
            },
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(presentacion.hora_inicio, time(9, 30))
        self.assertEqual(presentacion.hora_fin, time(10, 0))

    def test_conflicto_no_guarda_cambios(self):
        articulo = self.articulo(titulo='Artículo que se edita')
        presentacion = self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        otro_articulo = self.articulo(titulo='Artículo que ocupa la sala')
        self.presentar(
            articulo=otro_articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.patch(
            self.url(presentacion),
            {
                'hora_inicio': '09:15',
                'hora_fin': '09:45',
            },
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(presentacion.hora_inicio, time(9, 0))
        self.assertEqual(presentacion.hora_fin, time(9, 30))

    def test_usuario_sin_permiso_no_puede_editar(self):
        articulo = self.articulo(titulo='Artículo protegido')
        presentacion = self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        self.client.force_authenticate(user=self.autor)

        respuesta = self.client.patch(
            self.url(presentacion),
            {
                'hora_inicio': '09:30',
                'hora_fin': '10:00',
            },
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(presentacion.hora_inicio, time(9, 0))

    def test_no_permite_editar_presentacion_de_otra_conferencia(self):
        articulo = self.articulo(titulo='Artículo de mi conferencia')
        presentacion = self.presentar(
            articulo=articulo,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.patch(
            f'/api/conferencias/999999/agenda/'
            f'presentaciones/{presentacion.pk}/',
            {
                'hora_inicio': '09:30',
                'hora_fin': '10:00',
            },
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(presentacion.hora_inicio, time(9, 0))


    def test_rechaza_articulo_de_otra_linea_tematica(self):
        articulo = self.articulo(
            titulo='Artículo de redes',
            linea=self.otra_linea,
        )
        presentacion = self.presentar(
            articulo=self.articulo(titulo='Artículo original'),
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        respuesta = self.client.patch(
            self.url(presentacion),
            {'id_articulo': articulo.pk},
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotEqual(presentacion.id_articulo_id, articulo.pk)

    def test_rechaza_articulo_sin_aval_para_presentacion(self):
        articulo = self.articulo(
            titulo='Artículo sin aval',
            estado='ACEPTADO',
        )
        presentacion = self.presentar(
            articulo=self.articulo(titulo='Artículo original'),
            inicio=time(9, 0),
            fin=time(9, 30),
        )
        articulo_original_id = presentacion.id_articulo_id

        respuesta = self.client.patch(
            self.url(presentacion),
            {'id_articulo': articulo.pk},
            format='json',
        )

        presentacion.refresh_from_db()

        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(presentacion.id_articulo_id, articulo_original_id)
