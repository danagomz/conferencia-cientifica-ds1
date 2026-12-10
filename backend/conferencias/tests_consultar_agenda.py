from datetime import time

from articulos.models import AutorArticulo

from .tests_agenda_validaciones_base import AgendaBase
from .tests_lineas import crear_conferencia, usuario_con_rol


class ConsultarAgendaTests(AgendaBase):
    """SDGC-312: consulta de la propuesta de agenda completa."""

    def setUp(self):
        super().setUp()
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.url = f'/api/conferencias/{self.conf.pk}/agenda/'
        self.client.force_authenticate(self.comite)

    def test_agenda_vacia(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['total_presentaciones'], 0)
        self.assertFalse(respuesta.data['lista_para_publicar'])
        self.assertEqual(respuesta.data['dias'][0]['sesiones'][0]['presentaciones'], [])

    def test_devuelve_dias_salas_sesiones_y_horarios(self):
        self.descanso(time(10, 0), time(10, 30))
        articulo = self.articulo('Redes neuronales')
        AutorArticulo.objects.create(
            id_articulo=articulo, nombres='Ana', apellidos='Pérez', email='ana@x.co',
            institucion='Univalle', orden_autoria=1,
        )
        self.presentar(articulo, inicio=time(9, 0), fin=time(9, 30))
        data = self.client.get(self.url).data
        dia = data['dias'][0]
        self.assertEqual(dia['fecha'], '2027-03-01')
        self.assertEqual(dia['descansos'][0]['nombre'], 'Café')
        sesion = dia['sesiones'][0]
        self.assertEqual(sesion['sala']['nombre'], 'Sala 1')
        self.assertEqual(sesion['linea_tematica']['nombre'], 'IA')
        self.assertEqual(sesion['tipo_presentacion']['duracion_minutos'], 30)
        self.assertEqual((sesion['hora_inicio'], sesion['hora_fin']), ('09:00', '10:00'))
        presentacion = sesion['presentaciones'][0]
        self.assertEqual((presentacion['hora_inicio'], presentacion['hora_fin']), ('09:00', '09:30'))
        self.assertEqual(presentacion['articulo']['titulo'], 'Redes neuronales')
        self.assertEqual(presentacion['articulo']['autores'][0]['nombre'], 'Ana Pérez')
        self.assertEqual(data['total_presentaciones'], 1)
        self.assertTrue(data['lista_para_publicar'])
        self.assertEqual(data['problemas'], [])

    def test_presentaciones_salen_en_orden(self):
        segundo = self.articulo('Segundo')
        primero = self.articulo('Primero')
        self.presentar(segundo, orden=2, inicio=time(9, 30), fin=time(10, 0))
        self.presentar(primero, orden=1, inicio=time(9, 0), fin=time(9, 30))
        titulos = [p['articulo']['titulo']
                   for p in self.client.get(self.url).data['dias'][0]['sesiones'][0]['presentaciones']]
        self.assertEqual(titulos, ['Primero', 'Segundo'])

    def test_lista_articulos_con_aval_sin_ubicar(self):
        self.presentar(self.articulo('Ubicado'))
        sin_ubicar = self.articulo('Sin lugar')
        self.articulo('En evaluación', estado='EN EVALUACIÓN')
        data = self.client.get(self.url).data
        self.assertEqual(data['total_pendientes'], 1)
        self.assertEqual(data['articulos_pendientes'][0]['id'], sin_ubicar.pk)

    def test_informa_problemas_de_la_agenda(self):
        self.presentar(inicio=time(9, 0), fin=time(9, 20))
        data = self.client.get(self.url).data
        self.assertTrue(data['problemas'])
        self.assertFalse(data['lista_para_publicar'])

    def test_indica_si_esta_publicada(self):
        self.presentar()
        self.conf.agenda_publicada = True
        self.conf.save()
        data = self.client.get(self.url).data
        self.assertTrue(data['agenda_publicada'])
        self.assertFalse(data['lista_para_publicar'])

    def test_no_incluye_agenda_de_otra_conferencia(self):
        self.presentar()
        otra = crear_conferencia(nombre='Otra', edicion='2027')
        data = self.client.get(f'/api/conferencias/{otra.pk}/agenda/').data
        self.assertEqual(data['dias'], [])
        self.assertEqual(data['total_presentaciones'], 0)

    def test_conferencia_inexistente(self):
        self.assertEqual(self.client.get('/api/conferencias/99999/agenda/').status_code, 404)

    def test_autor_no_puede_consultar(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_sin_sesion_no_puede_consultar(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_consulta_no_modifica_la_agenda(self):
        self.presentar()
        antes = self.sesion.presentaciones.count()
        self.client.get(self.url)
        self.assertEqual(self.sesion.presentaciones.count(), antes)
