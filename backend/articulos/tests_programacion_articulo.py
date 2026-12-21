from datetime import time

from conferencias.consultar_agenda_publicada import consultar_agenda_publicada
from conferencias.tests_agenda_validaciones_base import AgendaBase
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION
from .programacion_articulo import AGENDA_NO_PUBLICADA, PROGRAMADA, SIN_PROGRAMACION


class ProgramacionArticuloTests(AgendaBase):
    """SDGC-325 (HU-025): programación publicada de un artículo habilitado."""

    def setUp(self):
        super().setUp()
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.ajeno = usuario_con_rol('ajeno@x.co', 'AUTOR')
        self.art = self.articulo('Redes neuronales')
        self.presentacion = self.presentar(self.art, inicio=time(9, 30), fin=time(10, 0), orden=2)
        self.publicar()
        self.client.force_authenticate(self.autor)

    def publicar(self, valor=True):
        self.conf.agenda_publicada = valor
        self.conf.save()

    def url(self, articulo=None):
        return f'/api/articulos/{(articulo or self.art).pk}/programacion/'

    def consultar(self, articulo=None):
        return self.client.get(self.url(articulo))

    # --- artículo programado (CA-183 a CA-188A) ---

    def test_devuelve_la_programacion_del_articulo(self):
        data = self.consultar().data
        self.assertEqual(data['estado_programacion'], PROGRAMADA)
        self.assertEqual(data['id_articulo'], self.art.pk)
        self.assertEqual(data['titulo'], 'Redes neuronales')
        self.assertIsNone(data['mensaje'])

    def test_incluye_dia_horario_sala_sesion_y_linea(self):
        programacion = self.consultar().data['programacion']
        self.assertEqual(programacion['dia']['fecha'], '2027-03-01')
        self.assertEqual(programacion['dia']['orden'], 1)
        self.assertEqual((programacion['hora_inicio'], programacion['hora_fin']), ('09:30', '10:00'))
        self.assertEqual(programacion['orden'], 2)
        self.assertEqual(programacion['sala']['nombre'], 'Sala 1')
        self.assertEqual(programacion['linea_tematica']['nombre'], 'IA')
        self.assertEqual(programacion['sesion']['id_sesion'], self.sesion.pk)
        self.assertEqual(
            (programacion['sesion']['hora_inicio'], programacion['sesion']['hora_fin']),
            ('09:00', '10:00'),
        )

    def test_solo_trae_la_programacion_de_ese_articulo(self):
        otro = self.articulo('Otro artículo')
        self.presentar(otro, inicio=time(9, 0), fin=time(9, 30), orden=1)
        data = self.consultar(otro).data
        self.assertEqual(data['id_articulo'], otro.pk)
        self.assertEqual(data['programacion']['hora_inicio'], '09:00')

    def test_funciona_con_salas_paralelas(self):
        sala2 = self.sala.__class__.objects.create(
            id_conferencia=self.conf, nombre='Sala 2', capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2, linea=self.otra_linea)
        otro = self.articulo('Paralelo', linea=self.otra_linea)
        self.presentar(otro, sesion=sesion2, inicio=time(9, 30), fin=time(10, 0), orden=1)
        data = self.consultar(otro).data['programacion']
        self.assertEqual(data['sala']['nombre'], 'Sala 2')
        self.assertEqual(data['linea_tematica']['nombre'], 'Redes')

    # --- coincide con la agenda general (CA-187) ---

    def test_coincide_con_la_agenda_general(self):
        programacion = self.consultar().data['programacion']
        agenda = consultar_agenda_publicada(self.conf.pk)
        encontrada = None
        for dia in agenda['dias']:
            for sesion in dia['sesiones']:
                for presentacion in sesion['presentaciones']:
                    if presentacion['articulo']['id_articulo'] == self.art.pk:
                        encontrada = (dia, sesion, presentacion)
        self.assertIsNotNone(encontrada)
        dia, sesion, presentacion = encontrada
        self.assertEqual(programacion['dia']['id_dia'], dia['id_dia'])
        self.assertEqual(str(dia['fecha']), programacion['dia']['fecha'])
        self.assertEqual(programacion['sesion']['id_sesion'], sesion['id_sesion'])
        self.assertEqual(programacion['sala']['id_sala'], sesion['sala']['id_sala'])
        self.assertEqual(
            programacion['linea_tematica']['id_linea'], sesion['linea_tematica']['id_linea'],
        )
        self.assertEqual(programacion['id_presentacion'], presentacion['id_presentacion'])
        self.assertEqual(programacion['hora_inicio'], presentacion['hora_inicio'])
        self.assertEqual(programacion['hora_fin'], presentacion['hora_fin'])
        self.assertEqual(programacion['orden'], presentacion['orden'])

    def test_con_aval_para_publicacion_sigue_en_la_agenda_general_y_en_su_programacion(self):
        self.art.estado_articulo = ESTADO_CON_AVAL_PUBLICACION
        self.art.save()
        self.assertEqual(self.consultar().data['estado_programacion'], PROGRAMADA)
        ids = [
            p['articulo']['id_articulo']
            for dia in consultar_agenda_publicada(self.conf.pk)['dias']
            for sesion in dia['sesiones']
            for p in sesion['presentaciones']
        ]
        self.assertIn(self.art.pk, ids)

    # --- sin programación / agenda no publicada (CA-188) ---

    def test_articulo_sin_presentacion(self):
        sin = self.articulo('Sin lugar')
        data = self.consultar(sin).data
        self.assertEqual(data['estado_programacion'], SIN_PROGRAMACION)
        self.assertIsNone(data['programacion'])
        self.assertTrue(data['mensaje'])

    def test_agenda_no_publicada_no_muestra_la_programacion(self):
        self.publicar(False)
        data = self.consultar().data
        self.assertEqual(data['estado_programacion'], AGENDA_NO_PUBLICADA)
        self.assertIsNone(data['programacion'])
        self.assertTrue(data['mensaje'])

    def test_agenda_no_publicada_tampoco_para_el_comite(self):
        self.publicar(False)
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.consultar().data['estado_programacion'], AGENDA_NO_PUBLICADA)

    def test_estado_sin_aval_no_muestra_programacion(self):
        self.art.estado_articulo = 'EN EVALUACIÓN'
        self.art.save()
        self.assertEqual(self.consultar().data['estado_programacion'], SIN_PROGRAMACION)

    def test_presentacion_de_otra_conferencia_no_cuenta(self):
        otra = crear_conferencia('Otro congreso', '2030')
        otra.agenda_publicada = True
        otra.save()
        self.art.id_conferencia = otra
        self.art.save()
        self.assertEqual(self.consultar().data['estado_programacion'], SIN_PROGRAMACION)

    # --- artículo deshabilitado ---

    def test_articulo_deshabilitado_no_existe(self):
        self.art.habilitado = False
        self.art.save()
        for usuario in (self.autor, self.comite, self.admin):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.consultar().status_code, 404)

    def test_articulo_inexistente(self):
        self.assertEqual(self.client.get('/api/articulos/99999/programacion/').status_code, 404)

    # --- permisos ---

    def test_comite_y_admin_consultan_cualquier_articulo(self):
        for usuario in (self.comite, self.admin):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.consultar().data['estado_programacion'], PROGRAMADA)

    def test_autor_no_ve_el_articulo_de_otro(self):
        self.client.force_authenticate(self.ajeno)
        self.assertEqual(self.consultar().status_code, 403)

    def test_sin_sesion(self):
        self.client.force_authenticate(None)
        self.assertIn(self.consultar().status_code, (401, 403))

    def test_consulta_no_modifica_nada(self):
        antes = self.presentacion.__class__.objects.count()
        self.consultar()
        self.assertEqual(self.presentacion.__class__.objects.count(), antes)


class PublicarConAvalParaPublicacionTests(AgendaBase):
    """Un artículo que ya recibió el aval para publicación no bloquea la publicación de la agenda."""

    def test_se_puede_publicar_la_agenda(self):
        admin = usuario_con_rol('admin@x.co', 'ADMIN')
        articulo = self.articulo('Con aval final', estado=ESTADO_CON_AVAL_PUBLICACION)
        self.presentar(articulo, inicio=time(9, 0), fin=time(9, 30), orden=1)
        self.client.force_authenticate(admin)
        respuesta = self.client.post(f'/api/conferencias/{self.conf.pk}/publicar-agenda/')
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.conf.refresh_from_db()
        self.assertTrue(self.conf.agenda_publicada)
