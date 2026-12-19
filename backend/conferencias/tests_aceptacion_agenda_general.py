"""SDGC-322 (HU-024): pruebas de aceptación de la consulta de la agenda general publicada.

Cada prueba indica el criterio de aceptación (CA) de la historia que verifica. Cubren agenda
publicada y no publicada, exclusiones (artículos deshabilitados o sin aval), salas paralelas,
orden de días, sesiones y presentaciones, aislamiento entre conferencias, datos privados y
permisos.
"""
from datetime import date, time

from django.urls import reverse

from articulos.estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION
from articulos.models import AutorArticulo

from .models import DiaAgenda, SalaAgenda, SesionAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import crear_conferencia, usuario_con_rol


class AceptacionAgendaGeneralBase(AgendaBase):
    def setUp(self):
        super().setUp()
        self.url = self.url_de(self.conf)
        self.cliente_autor = usuario_con_rol('lector@x.co', 'AUTOR')
        self.client.force_authenticate(self.cliente_autor)

    def url_de(self, conferencia):
        return reverse('consultar-agenda-publicada', kwargs={'id_conferencia': conferencia.pk})

    def publicar(self, conferencia=None):
        conferencia = conferencia or self.conf
        conferencia.agenda_publicada = True
        conferencia.save(update_fields=['agenda_publicada'])

    def consultar(self, conferencia=None):
        respuesta = self.client.get(self.url_de(conferencia or self.conf))
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data

    def presentaciones(self, data):
        return [
            p for dia in data['dias'] for s in dia['sesiones'] for p in s['presentaciones']
        ]

    def titulos(self, data):
        return [p['articulo']['titulo'] for p in self.presentaciones(data)]


class AgendaPublicadaYNoPublicadaTests(AceptacionAgendaGeneralBase):
    """CA-174, CA-179 y CA-181: solo se consulta una agenda efectivamente publicada."""

    def test_ca174_se_puede_acceder_a_la_agenda_general(self):
        self.publicar()
        self.presentar()
        data = self.consultar()
        self.assertEqual(data['id_conferencia'], self.conf.pk)
        self.assertEqual(data['nombre'], self.conf.nombre)
        self.assertEqual(data['edicion'], self.conf.edicion)

    def test_ca179_agenda_publicada_muestra_su_contenido(self):
        self.publicar()
        self.presentar(self.articulo('Publicado'))
        data = self.consultar()
        self.assertTrue(data['agenda_publicada'])
        self.assertEqual(data['estado'], 'PUBLICADA')
        self.assertEqual(self.titulos(data), ['Publicado'])

    def test_ca181_sin_publicar_informa_y_no_muestra_programacion(self):
        self.presentar(self.articulo('Borrador'))
        data = self.consultar()
        self.assertFalse(data['agenda_publicada'])
        self.assertEqual(data['estado'], 'NO_PUBLICADA')
        self.assertEqual(data['dias'], [])
        self.assertTrue(data['mensaje'])
        self.assertNotIn('Borrador', str(data))

    def test_ca181_sin_ninguna_presentacion_publicada_devuelve_dias_vacios_de_presentaciones(self):
        self.publicar()
        data = self.consultar()
        self.assertEqual(self.presentaciones(data), [])

    def test_conferencia_inexistente(self):
        respuesta = self.client.get('/api/conferencias/99999/agenda-publicada/')
        self.assertEqual(respuesta.status_code, 404)

    def test_fecha_de_publicacion_se_informa(self):
        from django.utils import timezone
        self.conf.agenda_publicada = True
        self.conf.fecha_publicacion_agenda = timezone.now()
        self.conf.save()
        self.assertIsNotNone(self.consultar()['fecha_publicacion_agenda'])

    def test_despublicar_vuelve_a_ocultar_la_agenda(self):
        self.publicar()
        self.presentar(self.articulo('Visible'))
        self.assertEqual(self.titulos(self.consultar()), ['Visible'])
        self.conf.agenda_publicada = False
        self.conf.save(update_fields=['agenda_publicada'])
        self.assertEqual(self.consultar()['dias'], [])


class EstructuraDeLaAgendaTests(AceptacionAgendaGeneralBase):
    """CA-175 a CA-178 y CA-180: días, horarios, salas, líneas, artículos y presentaciones."""

    def setUp(self):
        super().setUp()
        self.publicar()

    def test_ca175_se_muestran_los_dias_en_orden(self):
        dia2 = DiaAgenda.objects.create(
            id_conferencia=self.conf, fecha=date(2027, 3, 3), orden=3,
        )
        dia1b = DiaAgenda.objects.create(
            id_conferencia=self.conf, fecha=date(2027, 3, 2), orden=2,
        )
        self.crear_sesion(dia=dia2)
        self.crear_sesion(dia=dia1b)
        fechas = [str(d['fecha']) for d in self.consultar()['dias']]
        self.assertEqual(fechas, ['2027-03-01', '2027-03-02', '2027-03-03'])

    def test_ca176_se_muestran_horarios_y_salas(self):
        self.presentar(self.articulo('A'), inicio=time(9, 0), fin=time(9, 30))
        sesion = self.consultar()['dias'][0]['sesiones'][0]
        self.assertEqual((sesion['hora_inicio'], sesion['hora_fin']), ('09:00', '10:00'))
        self.assertEqual(sesion['sala']['nombre'], 'Sala 1')
        presentacion = sesion['presentaciones'][0]
        self.assertEqual((presentacion['hora_inicio'], presentacion['hora_fin']), ('09:00', '09:30'))

    def test_ca177_se_muestra_la_linea_tematica_de_cada_sesion(self):
        sesion2 = self.crear_sesion(inicio=time(11, 0), fin=time(12, 0), linea=self.otra_linea)
        self.presentar(self.articulo('IA'))
        self.presentar(
            self.articulo('Redes', linea=self.otra_linea), sesion=sesion2,
            inicio=time(11, 0), fin=time(11, 30),
        )
        lineas = [s['linea_tematica']['nombre'] for s in self.consultar()['dias'][0]['sesiones']]
        self.assertEqual(lineas, ['IA', 'Redes'])

    def test_ca178_se_muestran_los_articulos_programados_con_su_titulo(self):
        self.presentar(self.articulo('Primero'), orden=1, inicio=time(9, 0), fin=time(9, 30))
        self.presentar(self.articulo('Segundo'), orden=2, inicio=time(9, 30), fin=time(10, 0))
        self.assertEqual(self.titulos(self.consultar()), ['Primero', 'Segundo'])

    def test_ca180_cada_horario_identifica_su_presentacion(self):
        a = self.presentar(self.articulo('A'), orden=1, inicio=time(9, 0), fin=time(9, 30))
        b = self.presentar(self.articulo('B'), orden=2, inicio=time(9, 30), fin=time(10, 0))
        presentaciones = self.presentaciones(self.consultar())
        por_hora = {p['hora_inicio']: p for p in presentaciones}
        self.assertEqual(por_hora['09:00']['id_presentacion'], a.pk)
        self.assertEqual(por_hora['09:00']['articulo']['id_articulo'], a.id_articulo_id)
        self.assertEqual(por_hora['09:30']['id_presentacion'], b.pk)

    def test_las_presentaciones_salen_ordenadas_aunque_se_creen_al_reves(self):
        self.presentar(self.articulo('Segundo'), orden=2, inicio=time(9, 30), fin=time(10, 0))
        self.presentar(self.articulo('Primero'), orden=1, inicio=time(9, 0), fin=time(9, 30))
        self.assertEqual(self.titulos(self.consultar()), ['Primero', 'Segundo'])

    def test_se_muestran_los_descansos_del_dia_ordenados(self):
        self.descanso(time(15, 0), time(15, 30), 'Tarde')
        self.descanso(time(10, 0), time(10, 30), 'Café')
        nombres = [d['nombre'] for d in self.consultar()['dias'][0]['descansos']]
        self.assertEqual(nombres, ['Café', 'Tarde'])


class SalasParalelasTests(AceptacionAgendaGeneralBase):
    """Sesiones al mismo tiempo en salas distintas."""

    def setUp(self):
        super().setUp()
        self.publicar()
        self.sala2 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 2', capacidad=30)
        self.sesion2 = self.crear_sesion(sala=self.sala2, linea=self.otra_linea)
        self.presentar(self.articulo('En sala 1'), inicio=time(9, 0), fin=time(9, 30))
        self.presentar(
            self.articulo('En sala 2', linea=self.otra_linea), sesion=self.sesion2,
            inicio=time(9, 0), fin=time(9, 30),
        )

    def test_dos_salas_a_la_misma_hora_aparecen_como_sesiones_separadas(self):
        sesiones = self.consultar()['dias'][0]['sesiones']
        self.assertEqual(len(sesiones), 2)
        self.assertEqual({s['hora_inicio'] for s in sesiones}, {'09:00'})
        self.assertEqual({s['sala']['nombre'] for s in sesiones}, {'Sala 1', 'Sala 2'})

    def test_cada_presentacion_queda_en_su_sala(self):
        sesiones = {s['sala']['nombre']: s for s in self.consultar()['dias'][0]['sesiones']}
        self.assertEqual(
            [p['articulo']['titulo'] for p in sesiones['Sala 1']['presentaciones']], ['En sala 1'],
        )
        self.assertEqual(
            [p['articulo']['titulo'] for p in sesiones['Sala 2']['presentaciones']], ['En sala 2'],
        )

    def test_cada_sala_muestra_su_linea_tematica(self):
        sesiones = {s['sala']['nombre']: s for s in self.consultar()['dias'][0]['sesiones']}
        self.assertEqual(sesiones['Sala 1']['linea_tematica']['nombre'], 'IA')
        self.assertEqual(sesiones['Sala 2']['linea_tematica']['nombre'], 'Redes')

    def test_el_orden_de_las_salas_paralelas_es_estable(self):
        primera = [s['sala']['nombre'] for s in self.consultar()['dias'][0]['sesiones']]
        segunda = [s['sala']['nombre'] for s in self.consultar()['dias'][0]['sesiones']]
        self.assertEqual(primera, segunda)
        self.assertEqual(primera, ['Sala 1', 'Sala 2'])

    def test_una_sala_sin_presentaciones_visibles_se_conserva(self):
        sala3 = SalaAgenda.objects.create(id_conferencia=self.conf, nombre='Sala 3', capacidad=20)
        self.crear_sesion(sala=sala3)
        salas = [s['sala']['nombre'] for s in self.consultar()['dias'][0]['sesiones']]
        self.assertIn('Sala 3', salas)


class ExclusionesTests(AceptacionAgendaGeneralBase):
    """Restricción: sin artículos deshabilitados ni sin aval para presentarse."""

    def setUp(self):
        super().setUp()
        self.publicar()
        self.presentar(self.articulo('Visible'), orden=1, inicio=time(9, 0), fin=time(9, 30))

    def test_excluye_articulos_deshabilitados(self):
        self.presentar(
            self.articulo('Deshabilitado', habilitado=False), orden=2,
            inicio=time(9, 30), fin=time(10, 0),
        )
        self.assertEqual(self.titulos(self.consultar()), ['Visible'])

    def test_excluye_articulos_que_perdieron_el_aval(self):
        self.presentar(
            self.articulo('Sin aval', estado='EN EVALUACIÓN'), orden=2,
            inicio=time(9, 30), fin=time(10, 0),
        )
        self.assertEqual(self.titulos(self.consultar()), ['Visible'])

    def test_incluye_articulos_con_aval_para_publicacion(self):
        self.presentar(
            self.articulo('Con aval final', estado=ESTADO_CON_AVAL_PUBLICACION), orden=2,
            inicio=time(9, 30), fin=time(10, 0),
        )
        self.assertEqual(self.titulos(self.consultar()), ['Visible', 'Con aval final'])

    def test_deshabilitar_despues_de_publicar_lo_quita_de_la_agenda(self):
        articulo = self.articulo('Se deshabilita')
        self.presentar(articulo, orden=2, inicio=time(9, 30), fin=time(10, 0))
        self.assertIn('Se deshabilita', self.titulos(self.consultar()))
        articulo.habilitado = False
        articulo.save()
        self.assertNotIn('Se deshabilita', self.titulos(self.consultar()))

    def test_el_resto_de_la_agenda_no_cambia_al_excluir_un_articulo(self):
        otro = self.articulo('Sale', habilitado=False)
        self.presentar(otro, orden=2, inicio=time(9, 30), fin=time(10, 0))
        data = self.consultar()
        self.assertEqual(len(data['dias'][0]['sesiones']), 1)
        self.assertEqual(data['dias'][0]['sesiones'][0]['sala']['nombre'], 'Sala 1')


class AislamientoYPrivacidadTests(AceptacionAgendaGeneralBase):
    """La agenda es la de la conferencia consultada y no expone datos privados."""

    def test_no_mezcla_la_agenda_de_otra_conferencia(self):
        self.publicar()
        self.presentar(self.articulo('De la A'))
        otra = crear_conferencia('Otro congreso', '2030')
        self.publicar(otra)
        dia = DiaAgenda.objects.create(id_conferencia=otra, fecha=date(2030, 5, 1), orden=1)
        sala = SalaAgenda.objects.create(id_conferencia=otra, nombre='Auditorio', capacidad=100)
        from .models import LineaTematica, TipoPresentacionAgenda
        linea = LineaTematica.objects.create(id_conferencia=otra, nombre='Otra línea')
        tipo = TipoPresentacionAgenda.objects.create(
            id_conferencia=otra, nombre='Estándar', duracion_minutos=30,
        )
        sesion = SesionAgenda.objects.create(
            id_dia=dia, id_sala=sala, id_linea=linea, id_tipo_presentacion=tipo,
            hora_inicio=time(9, 0), hora_fin=time(10, 0),
        )
        self.presentar(self.articulo('De la B', linea=linea, conf=otra), sesion=sesion)
        datos_a = self.consultar(self.conf)
        datos_b = self.consultar(otra)
        self.assertEqual(self.titulos(datos_a), ['De la A'])
        self.assertEqual(self.titulos(datos_b), ['De la B'])
        self.assertEqual([str(d['fecha']) for d in datos_b['dias']], ['2030-05-01'])

    def test_ca181a_se_muestran_autores_y_titulos_sin_datos_privados(self):
        self.publicar()
        articulo = self.articulo('Con autores')
        AutorArticulo.objects.create(
            id_articulo=articulo, id_usuario=None, nombres='Beto', apellidos='Gómez',
            email='beto@x.co', institucion='Univalle', orden_autoria=2,
        )
        self.presentar(articulo)
        presentacion = self.presentaciones(self.consultar())[0]
        self.assertEqual(presentacion['articulo']['titulo'], 'Con autores')
        autores = [a['nombre'] for a in presentacion['articulo']['autores']]
        self.assertEqual(autores, ['Ana Pérez', 'Beto Gómez'])
        for autor in presentacion['articulo']['autores']:
            self.assertEqual(set(autor), {'nombre'})

    def test_no_expone_estado_ni_datos_de_evaluacion(self):
        self.publicar()
        self.presentar(self.articulo('Privado'))
        texto = str(self.consultar())
        for prohibido in ('estado_articulo', 'evaluador', 'evaluacion', 'comentarios',
                          'email', 'institucion', 'ana@x.co', 'resumen', 'palabras_clave'):
            self.assertNotIn(prohibido, texto, prohibido)


class PermisosAgendaGeneralTests(AceptacionAgendaGeneralBase):
    """Restricción: la consulta se permite a los perfiles definidos (usuarios con sesión)."""

    def setUp(self):
        super().setUp()
        self.publicar()
        self.presentar(self.articulo('Visible'))

    def test_consultan_autor_comite_y_administrador(self):
        for rol in ('AUTOR', 'COMITE', 'ADMIN'):
            self.client.force_authenticate(usuario_con_rol(f'{rol.lower()}@y.co', rol))
            self.assertEqual(self.titulos(self.consultar()), ['Visible'], rol)

    def test_sin_sesion_no_se_consulta(self):
        self.client.force_authenticate(None)
        respuesta = self.client.get(self.url)
        self.assertIn(respuesta.status_code, (401, 403))

    def test_la_consulta_no_modifica_la_agenda(self):
        from .models import PresentacionAgenda
        antes = PresentacionAgenda.objects.count()
        self.consultar()
        self.consultar()
        self.assertEqual(PresentacionAgenda.objects.count(), antes)
        self.conf.refresh_from_db()
        self.assertTrue(self.conf.agenda_publicada)
