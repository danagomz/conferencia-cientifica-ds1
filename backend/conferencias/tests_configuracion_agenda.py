from datetime import time

from rest_framework.test import APITestCase

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.tests_consulta import crear_articulo

from .configuracion_agenda import bloques_de_jornada, repartir_lineas
from .models import (
    ConfiguracionAgenda, DescansoAgenda, DiaAgenda, LineaTematica, PresentacionAgenda, SalaAgenda,
    SesionAgenda,
)
from .tests_lineas import crear_conferencia, usuario_con_rol
from .validaciones_agenda import problemas_agenda


class BloquesYRepartoTests(APITestCase):
    """Funciones puras que arman los bloques de la jornada y reparten las líneas."""

    def test_sin_descansos_hay_un_solo_bloque(self):
        self.assertEqual(
            bloques_de_jornada(time(8, 0), time(12, 0), [], 30), [(time(8, 0), time(12, 0))],
        )

    def test_el_descanso_parte_la_jornada(self):
        bloques = bloques_de_jornada(
            time(8, 0), time(12, 0), [(time(10, 0), time(10, 30))], 30,
        )
        self.assertEqual(bloques, [(time(8, 0), time(10, 0)), (time(10, 30), time(12, 0))])

    def test_descarta_bloques_donde_no_cabe_una_presentacion(self):
        bloques = bloques_de_jornada(
            time(8, 0), time(10, 40), [(time(8, 10), time(10, 30))], 30,
        )
        self.assertEqual(bloques, [])

    def test_reparto_empieza_por_la_linea_con_mas_articulos(self):
        asignacion = repartir_lineas([0, 1, 2], {1: 2, 2: 6}, lambda b: 2)
        self.assertEqual(asignacion, {0: 2, 1: 2, 2: 1})

    def test_reparto_deja_sin_linea_los_bloques_sobrantes(self):
        asignacion = repartir_lineas([0, 1, 2], {1: 2}, lambda b: 2)
        self.assertEqual(asignacion, {0: 1})

    def test_reparto_sin_demanda_no_asigna(self):
        self.assertEqual(repartir_lineas([0, 1], {}, lambda b: 2), {})


class ConfiguracionAgendaTests(APITestCase):
    """Guardado de la configuración de la agenda y reconstrucción de sesiones."""

    def setUp(self):
        self.conf = crear_conferencia()  # 2027-03-01 a 2027-03-05
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.linea_ia = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.linea_redes = LineaTematica.objects.create(id_conferencia=self.conf, nombre='Redes')
        self.url = f'/api/conferencias/{self.conf.pk}/configuracion-agenda/'
        self.client.force_authenticate(self.comite)

    def cuerpo(self, **cambios):
        cuerpo = {
            'hora_inicio_jornada': '08:00', 'hora_fin_jornada': '12:00',
            'duracion_presentacion_minutos': 30,
            'dias': [{'fecha': '2027-03-01'}, {'fecha': '2027-03-02'}],
            'salas': [{'nombre': 'Sala 1', 'capacidad': 40}, {'nombre': 'Sala 2'}],
            'descansos': [{'hora_inicio': '10:00', 'duracion_minutos': 30}],
        }
        cuerpo.update(cambios)
        return cuerpo

    def con_aval(self, linea, cantidad):
        for i in range(cantidad):
            autor = usuario_con_rol(f'autor-{linea.nombre}-{i}@x.co', 'AUTOR')
            articulo = crear_articulo(
                self.conf, linea, autor, titulo=f'{linea.nombre} {i}',
                estado=ESTADO_CON_AVAL_PRESENTACION,
            )
            # crear_articulo repite el mismo correo de autor; aquí cada artículo tiene el suyo.
            articulo.autores.update(email=f'autor-{linea.nombre}-{i}@x.co')

    def guardar(self, **cambios):
        return self.client.put(self.url, self.cuerpo(**cambios), format='json')

    # --- lectura ---

    def test_get_sin_configurar(self):
        data = self.client.get(self.url).data
        self.assertFalse(data['configurada'])
        self.assertEqual(data['dias'], [])
        self.assertIsNone(data['hora_inicio_jornada'])

    def test_get_devuelve_lo_guardado(self):
        self.guardar()
        data = self.client.get(self.url).data
        self.assertTrue(data['configurada'])
        self.assertEqual((data['hora_inicio_jornada'], data['hora_fin_jornada']), ('08:00', '12:00'))
        self.assertEqual([d['fecha'] for d in data['dias']], ['2027-03-01', '2027-03-02'])
        self.assertEqual([s['nombre'] for s in data['salas']], ['Sala 1', 'Sala 2'])
        self.assertEqual(data['salas'][0]['capacidad'], 40)
        self.assertEqual(
            data['descansos'], [{'nombre': 'Descanso', 'hora_inicio': '10:00', 'duracion_minutos': 30}],
        )

    # --- guardado ---

    def test_guarda_configuracion_y_modelos(self):
        respuesta = self.guardar()
        self.assertEqual(respuesta.status_code, 200)
        config = ConfiguracionAgenda.objects.get(id_conferencia=self.conf)
        self.assertEqual(config.hora_inicio_jornada, time(8, 0))
        self.assertEqual(DiaAgenda.objects.filter(id_conferencia=self.conf).count(), 2)
        self.assertEqual(SalaAgenda.objects.filter(id_conferencia=self.conf).count(), 2)
        self.assertEqual(DescansoAgenda.objects.filter(id_dia__id_conferencia=self.conf).count(), 2)

    def test_sala_sin_capacidad_recibe_la_predeterminada(self):
        self.guardar()
        self.assertEqual(SalaAgenda.objects.get(nombre='Sala 2').capacidad, 100)

    def test_acepta_formato_de_la_pantalla_hora_y_duracion(self):
        respuesta = self.guardar(descansos=[{'hora': '10:00', 'duracion': '20'}])
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['descansos'][0]['duracion_minutos'], 20)

    def test_acepta_dias_y_salas_como_texto(self):
        respuesta = self.guardar(dias=['2027-03-03'], salas=['Auditorio'])
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['salas'][0]['nombre'], 'Auditorio')

    def test_guardar_dos_veces_no_duplica(self):
        self.guardar()
        self.guardar()
        self.assertEqual(DiaAgenda.objects.filter(id_conferencia=self.conf).count(), 2)
        self.assertEqual(SalaAgenda.objects.filter(id_conferencia=self.conf).count(), 2)

    def test_conserva_la_sala_existente_y_quita_las_que_sobran(self):
        self.guardar()
        id_sala_1 = SalaAgenda.objects.get(nombre='Sala 1').pk
        self.guardar(salas=[{'nombre': 'Sala 1'}])
        self.assertEqual(SalaAgenda.objects.get(nombre='Sala 1').pk, id_sala_1)
        self.assertFalse(SalaAgenda.objects.filter(nombre='Sala 2').exists())
        self.assertEqual(SalaAgenda.objects.get(nombre='Sala 1').capacidad, 40)

    # --- sesiones ---

    def test_crea_sesiones_por_dia_sala_y_bloque(self):
        self.con_aval(self.linea_ia, 40)
        respuesta = self.guardar()
        # 2 días x 2 salas x 2 bloques (8-10 y 10:30-12)
        self.assertEqual(respuesta.data['sesiones_creadas'], 8)
        sesion = SesionAgenda.objects.filter(id_dia__orden=1, id_sala__nombre='Sala 1').first()
        self.assertEqual((sesion.hora_inicio, sesion.hora_fin), (time(8, 0), time(10, 0)))
        self.assertEqual(sesion.id_linea, self.linea_ia)

    def test_sesiones_cubren_solo_lo_necesario(self):
        self.con_aval(self.linea_ia, 4)  # caben 4 en el primer bloque
        respuesta = self.guardar()
        self.assertEqual(respuesta.data['sesiones_creadas'], 1)

    def test_sin_articulos_con_aval_no_crea_sesiones(self):
        self.assertEqual(self.guardar().data['sesiones_creadas'], 0)

    def test_reparte_lineas_segun_los_articulos(self):
        self.con_aval(self.linea_ia, 8)
        self.con_aval(self.linea_redes, 4)
        self.guardar()
        lineas = set(SesionAgenda.objects.values_list('id_linea__nombre', flat=True))
        self.assertEqual(lineas, {'IA', 'Redes'})

    def test_las_sesiones_no_se_cruzan_con_descansos_ni_dan_problemas(self):
        self.con_aval(self.linea_ia, 6)
        self.guardar()
        for sesion in SesionAgenda.objects.all():
            for descanso in sesion.id_dia.descansos.all():
                self.assertTrue(
                    sesion.hora_fin <= descanso.hora_inicio or sesion.hora_inicio >= descanso.hora_fin
                )
        self.assertEqual(problemas_agenda(self.conf.pk), [])

    def test_generar_agenda_usa_las_sesiones_creadas(self):
        self.con_aval(self.linea_ia, 6)
        self.guardar()
        respuesta = self.client.post(f'/api/conferencias/{self.conf.pk}/generar-agenda/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['total_asignados'], 6)
        self.assertEqual(respuesta.data['total_pendientes'], 0)

    # --- propuesta existente ---

    def test_con_propuesta_pide_confirmacion(self):
        self.con_aval(self.linea_ia, 2)
        self.guardar()
        self.client.post(f'/api/conferencias/{self.conf.pk}/generar-agenda/')
        respuesta = self.guardar()
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.data['presentaciones_existentes'], 2)
        self.assertEqual(PresentacionAgenda.objects.count(), 2)

    def test_con_confirmacion_reemplaza_la_propuesta(self):
        self.con_aval(self.linea_ia, 2)
        self.guardar()
        self.client.post(f'/api/conferencias/{self.conf.pk}/generar-agenda/')
        respuesta = self.guardar(reemplazar_propuesta=True, dias=[{'fecha': '2027-03-03'}])
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(PresentacionAgenda.objects.count(), 0)
        self.assertEqual(DiaAgenda.objects.get().fecha.isoformat(), '2027-03-03')

    def test_agenda_publicada_no_se_modifica(self):
        self.conf.agenda_publicada = True
        self.conf.save()
        respuesta = self.guardar(reemplazar_propuesta=True)
        self.assertEqual(respuesta.status_code, 409)
        self.assertFalse(DiaAgenda.objects.exists())

    # --- regenerar sesiones ---

    def test_regenerar_sesiones_con_nuevos_avales(self):
        self.guardar()
        self.assertEqual(SesionAgenda.objects.count(), 0)
        self.con_aval(self.linea_ia, 4)
        url = self.url + 'regenerar-sesiones/'
        respuesta = self.client.post(url, {}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['sesiones_creadas'], 1)

    def test_regenerar_sin_configuracion(self):
        respuesta = self.client.post(self.url + 'regenerar-sesiones/', {}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_regenerar_con_propuesta_pide_confirmacion(self):
        self.con_aval(self.linea_ia, 2)
        self.guardar()
        self.client.post(f'/api/conferencias/{self.conf.pk}/generar-agenda/')
        url = self.url + 'regenerar-sesiones/'
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 409)
        self.assertEqual(
            self.client.post(url, {'reemplazar_propuesta': True}, format='json').status_code, 200,
        )

    def test_regenerar_agenda_publicada(self):
        self.guardar()
        self.conf.agenda_publicada = True
        self.conf.save()
        respuesta = self.client.post(self.url + 'regenerar-sesiones/', {}, format='json')
        self.assertEqual(respuesta.status_code, 409)

    # --- validaciones ---

    def assertInvalido(self, campo, **cambios):
        respuesta = self.guardar(**cambios)
        self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.assertIn(campo, respuesta.data)
        self.assertFalse(DiaAgenda.objects.exists())

    def test_jornada_con_fin_antes_del_inicio(self):
        self.assertInvalido('hora_fin_jornada', hora_inicio_jornada='12:00', hora_fin_jornada='08:00')

    def test_hora_invalida(self):
        self.assertInvalido('hora_inicio_jornada', hora_inicio_jornada='ocho')

    def test_sin_dias(self):
        self.assertInvalido('dias', dias=[])

    def test_dia_fuera_de_la_conferencia(self):
        self.assertInvalido('dias', dias=[{'fecha': '2027-04-01'}])

    def test_dia_repetido(self):
        self.assertInvalido('dias', dias=[{'fecha': '2027-03-01'}, {'fecha': '2027-03-01'}])

    def test_fecha_con_formato_invalido(self):
        self.assertInvalido('dias', dias=[{'fecha': '01/03/2027'}])

    def test_sin_salas(self):
        self.assertInvalido('salas', salas=[])

    def test_sala_sin_nombre(self):
        self.assertInvalido('salas', salas=[{'nombre': '  '}])

    def test_sala_repetida(self):
        self.assertInvalido('salas', salas=[{'nombre': 'Sala'}, {'nombre': 'sala'}])

    def test_capacidad_invalida(self):
        self.assertInvalido('salas', salas=[{'nombre': 'A', 'capacidad': 0}])

    def test_descanso_fuera_de_la_jornada(self):
        self.assertInvalido('descansos', descansos=[{'hora_inicio': '11:50', 'duracion_minutos': 30}])

    def test_descansos_que_se_cruzan(self):
        self.assertInvalido('descansos', descansos=[
            {'hora_inicio': '10:00', 'duracion_minutos': 30},
            {'hora_inicio': '10:15', 'duracion_minutos': 30},
        ])

    def test_descanso_con_duracion_cero(self):
        self.assertInvalido('descansos', descansos=[{'hora_inicio': '10:00', 'duracion_minutos': 0}])

    def test_duracion_de_presentacion_invalida(self):
        self.assertInvalido('duracion_presentacion_minutos', duracion_presentacion_minutos=0)

    def test_jornada_mas_corta_que_una_presentacion(self):
        self.assertInvalido(
            'duracion_presentacion_minutos', hora_fin_jornada='08:20',
            descansos=[],
        )

    def test_sin_descansos_es_valido(self):
        self.assertEqual(self.guardar(descansos=[]).status_code, 200)

    # --- permisos ---

    def test_autor_no_puede(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.guardar().status_code, 403)
        self.assertEqual(self.client.post(self.url + 'regenerar-sesiones/').status_code, 403)

    def test_sin_sesion(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_conferencia_inexistente(self):
        self.assertEqual(self.client.get('/api/conferencias/99999/configuracion-agenda/').status_code, 404)
