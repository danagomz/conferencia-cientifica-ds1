from rest_framework.test import APITestCase

from .models import Conferencia
from .tests_lineas import crear_conferencia, usuario_con_rol

URL = '/api/conferencias/'


def datos(**cambios):
    base = {
        'nombre': 'Congreso Nuevo', 'edicion': '2027', 'descripcion': 'Descripción',
        'fecha_inicio': '2028-03-01', 'fecha_fin': '2028-03-05', 'zona_horaria': 'America/Bogota',
    }
    base.update(cambios)
    return base


class RegistroConferenciaTests(APITestCase):
    """SDGC-405 (HU-034): validaciones del endpoint para registrar conferencias."""

    def setUp(self):
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.client.force_authenticate(self.admin)
        self.client.defaults['HTTP_X_ROL_ACTIVO'] = 'ADMIN'

    def crear(self, **cambios):
        return self.client.post(URL, datos(**cambios), format='json')

    def assertRechazada(self, respuesta, campo):
        self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.assertIn(campo, respuesta.data)
        self.assertEqual(Conferencia.objects.count(), 0)

    # --- registro correcto ---

    def test_admin_registra_la_conferencia(self):
        respuesta = self.crear()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['nombre'], 'Congreso Nuevo')
        self.assertEqual(Conferencia.objects.count(), 1)

    def test_comite_registra_la_conferencia(self):
        self.client.force_authenticate(self.comite)
        self.client.defaults['HTTP_X_ROL_ACTIVO'] = 'COMITE'
        self.assertEqual(self.crear().status_code, 201)

    def test_nace_en_borrador_y_con_agenda_sin_publicar(self):
        respuesta = self.crear()
        self.assertEqual(respuesta.data['estado'], 'BORRADOR')
        self.assertFalse(respuesta.data['agenda_publicada'])
        self.assertIsNone(respuesta.data['fecha_publicacion_agenda'])

    def test_ignora_estado_y_agenda_enviados_en_el_registro(self):
        respuesta = self.crear(
            estado='ACTIVA', agenda_publicada=True, fecha_publicacion_agenda='2028-01-01T00:00:00Z',
        )
        self.assertEqual(respuesta.status_code, 201)
        conferencia = Conferencia.objects.get()
        self.assertEqual(conferencia.estado, 'BORRADOR')
        self.assertFalse(conferencia.agenda_publicada)
        self.assertIsNone(conferencia.fecha_publicacion_agenda)

    def test_aparece_en_la_lista_de_conferencias(self):
        self.crear()
        nombres = [c['nombre'] for c in self.client.get(URL).data]
        self.assertIn('Congreso Nuevo', nombres)

    def test_una_fecha_de_un_solo_dia_es_valida(self):
        self.assertEqual(self.crear(fecha_fin='2028-03-01').status_code, 201)

    def test_mismo_nombre_con_otra_edicion_es_valido(self):
        self.crear()
        self.assertEqual(self.crear(edicion='2028').status_code, 201)

    def test_misma_edicion_con_otro_nombre_es_valido(self):
        self.crear()
        self.assertEqual(self.crear(nombre='Otro Congreso').status_code, 201)

    # --- campos obligatorios (CA-264) ---

    def test_campos_obligatorios(self):
        for campo in ('nombre', 'edicion', 'descripcion', 'fecha_inicio', 'fecha_fin',
                      'zona_horaria'):
            cuerpo = datos()
            del cuerpo[campo]
            respuesta = self.client.post(URL, cuerpo, format='json')
            self.assertEqual(respuesta.status_code, 400, campo)
            self.assertIn(campo, respuesta.data)
        self.assertEqual(Conferencia.objects.count(), 0)

    def test_campos_vacios_o_con_solo_espacios(self):
        for campo in ('nombre', 'edicion', 'descripcion', 'zona_horaria'):
            for vacio in ('', '   '):
                respuesta = self.crear(**{campo: vacio})
                self.assertEqual(respuesta.status_code, 400, (campo, vacio))
                self.assertIn(campo, respuesta.data)
        self.assertEqual(Conferencia.objects.count(), 0)

    def test_fecha_con_formato_invalido(self):
        self.assertRechazada(self.crear(fecha_inicio='01/03/2028'), 'fecha_inicio')

    def test_nombre_demasiado_largo(self):
        self.assertRechazada(self.crear(nombre='x' * 201), 'nombre')

    # --- fechas (CA-265) ---

    def test_fecha_fin_anterior_a_la_de_inicio(self):
        self.assertRechazada(
            self.crear(fecha_inicio='2028-03-05', fecha_fin='2028-03-01'), 'fecha_fin',
        )

    # --- duplicados (CA-266) ---

    def test_mismo_nombre_y_edicion(self):
        self.crear()
        respuesta = self.crear()
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('nombre', respuesta.data)
        self.assertIn('edicion', respuesta.data)
        self.assertEqual(Conferencia.objects.count(), 1)

    def test_duplicado_sin_importar_mayusculas_ni_espacios(self):
        self.crear()
        respuesta = self.crear(nombre='  CONGRESO nuevo ', edicion=' 2027 ')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(Conferencia.objects.count(), 1)

    # --- zona horaria ---

    def test_zona_horaria_invalida(self):
        for zona in ('Bogota', 'GMT-5', 'Marte/Olimpo'):
            self.assertRechazada(self.crear(zona_horaria=zona), 'zona_horaria')

    def test_otras_zonas_validas(self):
        for edicion, zona in enumerate(('Europe/Madrid', 'UTC', 'America/Mexico_City')):
            self.assertEqual(
                self.crear(edicion=str(edicion), zona_horaria=zona).status_code, 201, zona,
            )

    # --- permisos (CA-270) ---

    def test_autor_no_puede_registrar(self):
        self.client.force_authenticate(self.autor)
        self.client.defaults['HTTP_X_ROL_ACTIVO'] = 'AUTOR'
        self.assertEqual(self.crear().status_code, 403)
        self.assertEqual(Conferencia.objects.count(), 0)

    def test_sin_sesion_no_puede_registrar(self):
        self.client.force_authenticate(None)
        self.assertIn(self.crear().status_code, (401, 403))
        self.assertEqual(Conferencia.objects.count(), 0)


class ActualizarConferenciaTests(APITestCase):
    """Las mismas reglas también protegen la actualización de una conferencia."""

    def setUp(self):
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.conf = crear_conferencia()  # 2027-03-01 a 2027-03-05
        self.otra = crear_conferencia('Otro', '2030')
        self.url = f'/api/conferencias/{self.conf.pk}/'
        self.client.force_authenticate(self.admin)

    def test_actualizar_sin_cambiar_nombre_ni_edicion_no_es_duplicado(self):
        respuesta = self.client.patch(self.url, {'descripcion': 'Nueva'}, format='json')
        self.assertEqual(respuesta.status_code, 200)

    def test_renombrar_como_otra_conferencia_es_duplicado(self):
        respuesta = self.client.patch(
            self.url, {'nombre': 'Otro', 'edicion': '2030'}, format='json',
        )
        self.assertEqual(respuesta.status_code, 400)

    def test_cambiar_solo_la_fecha_de_fin_se_valida_con_la_de_inicio_guardada(self):
        respuesta = self.client.patch(self.url, {'fecha_fin': '2027-02-01'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('fecha_fin', respuesta.data)

    def test_zona_horaria_invalida_al_actualizar(self):
        respuesta = self.client.patch(self.url, {'zona_horaria': 'Bogota'}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_la_agenda_publicada_no_se_cambia_desde_la_actualizacion(self):
        self.client.patch(self.url, {'agenda_publicada': True}, format='json')
        self.conf.refresh_from_db()
        self.assertFalse(self.conf.agenda_publicada)
