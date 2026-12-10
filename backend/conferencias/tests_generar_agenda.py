
from datetime import date, time

from rest_framework.test import APITestCase

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.models import Articulo
from articulos.tests_consulta import crear_articulo


from .models import (
    Conferencia,
    LineaTematica,
    DiaAgenda,
    SalaAgenda,
    TipoPresentacionAgenda,
    SesionAgenda,
    DescansoAgenda,
    PresentacionAgenda,
)
from .servicio_generacion_agenda import (
    AgendaPublicadaError,
    generar_propuesta_agenda,
    _obtener_espacios,
)
from .tests_lineas import crear_conferencia, usuario_con_rol


class GenerarAgendaTests(APITestCase):

    def setUp(self):
        self.conferencia = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='Inteligencia artificial',
        )

        self.admin = usuario_con_rol('admin_agenda@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite_generar@x.co', 'COMITE')
        self.autor = usuario_con_rol('autor_generar@x.co', 'AUTOR')

        self.dia = DiaAgenda.objects.create(
            id_conferencia=self.conferencia,
            fecha=date(2027, 3, 1),
            orden=1,
        )

        self.sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala principal',
            capacidad=100,
        )

        self.tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Presentación estándar',
            duracion_minutos=30,
        )

        self.sesion = self.crear_sesion()

        self.url = (
            f'/api/conferencias/{self.conferencia.id_conferencia}/'
            'generar-agenda/'
        )

    def crear_sesion(
        self,
        sala=None,
        inicio=time(9, 0),
        fin=time(10, 0),
    ):
        return SesionAgenda.objects.create(
            id_dia=self.dia,
            id_sala=sala or self.sala,
            id_linea=self.linea,
            id_tipo_presentacion=self.tipo,
            hora_inicio=inicio,
            hora_fin=fin,
        )

    def crear_articulo(self, titulo):
        return crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
            titulo=titulo,
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )

    def agregar_coautor(self, articulo, usuario, email):
        from articulos.models import AutorArticulo

        return AutorArticulo.objects.create(
            id_articulo=articulo,
            id_usuario=usuario,
            nombres='Carlos',
            apellidos='Gómez',
            email=email,
            institucion='Univalle',
            orden_autoria=2,
            es_responsable=False,
        )

    def test_distribuye_articulos_en_sesiones_paralelas(self):
        segunda_sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala secundaria',
            capacidad=80,
        )
        segunda_sesion = self.crear_sesion(
            sala=segunda_sala,
            fin=time(9, 30),
        )

        self.sesion.hora_fin = time(9, 30)
        self.sesion.save(update_fields=['hora_fin'])

        segundo_autor = usuario_con_rol(
            'segundo_autor@x.co',
            'AUTOR',
        )

        articulo_uno = self.crear_articulo('Artículo uno')

        articulo_dos = crear_articulo(
            self.conferencia,
            self.linea,
            segundo_autor,
            titulo='Artículo dos',
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )

        articulo_dos.autores.update(email='carlos@x.co')

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        presentaciones = list(
            PresentacionAgenda.objects.order_by('id_sesion_id')
        )

        self.assertEqual(resultado['total_asignados'], 2)
        self.assertEqual(len(presentaciones), 2)
        self.assertEqual(
            {p.id_articulo_id for p in presentaciones},
            {articulo_uno.id_articulo, articulo_dos.id_articulo},
        )
        self.assertEqual(
            {p.id_sesion_id for p in presentaciones},
            {self.sesion.id_sesion, segunda_sesion.id_sesion},
        )

    def test_deja_articulos_pendientes_si_no_hay_espacio(self):
        self.sesion.hora_fin = time(9, 30)
        self.sesion.save()

        self.crear_articulo('Artículo uno')
        self.crear_articulo('Artículo dos')

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        self.assertEqual(resultado['total_asignados'], 1)
        self.assertEqual(resultado['total_pendientes'], 1)
        self.assertEqual(
            PresentacionAgenda.objects.count(),
            1,
        )

    def test_no_programa_presentaciones_durante_descansos(self):
        self.sesion.hora_fin = time(11, 0)
        self.sesion.save()

        DescansoAgenda.objects.create(
            id_dia=self.dia,
            nombre='Receso',
            hora_inicio=time(9, 30),
            hora_fin=time(10, 0),
        )

        self.crear_articulo('Artículo uno')
        self.crear_articulo('Artículo dos')

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        presentaciones = list(
            PresentacionAgenda.objects.order_by('hora_inicio')
        )

        self.assertEqual(resultado['total_asignados'], 2)
        self.assertEqual(
            [p.hora_inicio for p in presentaciones],
            [time(9, 0), time(10, 0)],
        )

    def test_regenerar_reemplaza_la_propuesta_anterior(self):
        articulo_uno = self.crear_articulo('Artículo uno')

        generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        articulo_dos = self.crear_articulo('Artículo dos')

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        ids_programados = set(
            PresentacionAgenda.objects.values_list(
                'id_articulo_id',
                flat=True,
            )
        )

        self.assertEqual(resultado['total_asignados'], 2)
        self.assertEqual(
            ids_programados,
            {articulo_uno.id_articulo, articulo_dos.id_articulo},
        )
        self.assertEqual(PresentacionAgenda.objects.count(), 2)

    def test_no_permite_regenerar_agenda_publicada(self):
        articulo = self.crear_articulo('Artículo publicado')

        PresentacionAgenda.objects.create(
            id_sesion=self.sesion,
            id_articulo=articulo,
            orden=1,
            hora_inicio=time(9, 0),
            hora_fin=time(9, 30),
        )

        self.conferencia.agenda_publicada = True
        self.conferencia.save()

        with self.assertRaises(AgendaPublicadaError):
            generar_propuesta_agenda(
                self.conferencia.id_conferencia
            )

        self.assertEqual(PresentacionAgenda.objects.count(), 1)

    def test_comite_puede_generar_agenda(self):
        self.client.force_authenticate(self.comite)

        respuesta = self.client.post(self.url, {}, format='json')

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('total_asignados', respuesta.data)

    def test_admin_puede_generar_agenda(self):
        self.client.force_authenticate(self.admin)

        respuesta = self.client.post(self.url, {}, format='json')

        self.assertEqual(respuesta.status_code, 200)

    def test_autor_no_puede_generar_agenda(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(self.url, {}, format='json')

        self.assertEqual(respuesta.status_code, 403)

    def test_conferencia_inexistente_devuelve_404(self):
        self.client.force_authenticate(self.comite)

        respuesta = self.client.post(
            '/api/conferencias/999999/generar-agenda/',
            {},
            format='json',
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_endpoint_no_regenera_agenda_publicada(self):
        self.conferencia.agenda_publicada = True
        self.conferencia.save()

        self.client.force_authenticate(self.comite)

        respuesta = self.client.post(self.url, {}, format='json')

        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('error', respuesta.data)

    def test_mismo_autor_no_se_programa_en_salas_simultaneas(self):
        segunda_sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala secundaria',
            capacidad=80,
        )

        self.crear_sesion(
            sala=segunda_sala,
            fin=time(9, 30),
        )

        self.sesion.hora_fin = time(9, 30)
        self.sesion.save(update_fields=['hora_fin'])

        articulo_uno = self.crear_articulo('Artículo uno')
        articulo_dos = self.crear_articulo('Artículo dos')


        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        self.assertEqual(resultado['total_asignados'], 1)
        self.assertEqual(resultado['total_pendientes'], 1)

    def test_autores_diferentes_pueden_presentar_simultaneamente(self):
        segundo_autor = usuario_con_rol(
            'segundo_autor@x.co',
            'AUTOR',
        )

        segunda_sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala secundaria',
            capacidad=80,
        )
        self.crear_sesion(sala=segunda_sala)

        self.crear_articulo('Artículo uno')
        crear_articulo(
            self.conferencia,
            self.linea,
            segundo_autor,
            titulo='Artículo dos',
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        self.assertEqual(resultado['total_asignados'], 2)

    def test_coautor_compartido_no_se_programa_simultaneamente(self):
        segundo_autor = usuario_con_rol(
            'segundo_autor@x.co',
            'AUTOR',
        )

        segunda_sala = SalaAgenda.objects.create(
            id_conferencia=self.conferencia,
            nombre='Sala secundaria',
            capacidad=80,
        )
        self.crear_sesion(
            sala=segunda_sala,
            fin=time(9, 30),
        )

        self.sesion.hora_fin = time(9, 30)
        self.sesion.save(update_fields=['hora_fin'])

        articulo_uno = self.crear_articulo('Artículo uno')

        articulo_dos = crear_articulo(
            self.conferencia,
            self.linea,
            segundo_autor,
            titulo='Artículo dos',
            estado=ESTADO_CON_AVAL_PRESENTACION,
        )
        articulo_dos.autores.filter(
            es_responsable=True
        ).update(email='carlos@x.co')

        self.agregar_coautor(
            articulo_dos,
            self.autor,
            'ana@x.co',
        )

        resultado = generar_propuesta_agenda(
            self.conferencia.id_conferencia
        )

        self.assertEqual(resultado['total_asignados'], 1)
        self.assertEqual(resultado['total_pendientes'], 1)

        presentacion = PresentacionAgenda.objects.get()

        self.assertEqual(
            presentacion.id_articulo_id,
            articulo_uno.id_articulo,
        )

    def test_presentacion_larga_dura_45_minutos(self):
        self.tipo.es_presentacion_larga = True
        self.tipo.duracion_minutos = 30
        self.tipo.save()

        espacios = _obtener_espacios(self.sesion)

        self.assertEqual(
            espacios[0],
            (time(9, 0), time(9, 45)),
        )

    def test_presentacion_estandar_respeta_duracion_configurada(self):
        self.tipo.es_presentacion_larga = False
        self.tipo.duracion_minutos = 30
        self.tipo.save()

        espacios = _obtener_espacios(self.sesion)

        self.assertEqual(
            espacios[0],
            (time(9, 0), time(9, 30)),
        )

    def test_presentacion_larga_respeta_descansos(self):
        self.tipo.es_presentacion_larga = True
        self.tipo.duracion_minutos = 30
        self.tipo.save()

        self.sesion.hora_fin = time(11, 0)
        self.sesion.save(update_fields=['hora_fin'])

        DescansoAgenda.objects.create(
            id_dia=self.dia,
            nombre='Receso',
            hora_inicio=time(9, 30),
            hora_fin=time(10, 0),
        )

        espacios = _obtener_espacios(self.sesion)

        self.assertEqual(
            espacios,
            [(time(10, 0), time(10, 45))],
        )
