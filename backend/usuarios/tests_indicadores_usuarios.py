"""SDGC-336 (HU-026): datos de usuarios habilitados para los indicadores del dashboard."""
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase

from articulos.models import AsignacionEvaluador
from articulos.tests_consulta import crear_articulo
from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia

from .indicadores_usuarios import indicadores_usuarios
from .roles import ADMIN, AUTOR, COMITE
from .tests_filtros_usuarios import crear


class IndicadoresUsuariosBase(APITestCase):
    def setUp(self):
        self.url = reverse('dashboard-indicadores-usuarios')
        self.admin = crear('admin@x.co', 'Laura', 'Admin', ADMIN)
        self.client.force_authenticate(self.admin)

    def consultar(self, **params):
        respuesta = self.client.get(self.url, params)
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data

    def por_rol(self, data):
        return {fila['rol']: fila for fila in data['usuarios']['por_rol']}


class UsuariosHabilitadosTests(IndicadoresUsuariosBase):
    def setUp(self):
        super().setUp()
        self.comite = crear('comite@x.co', 'Carlos', 'Gómez', COMITE)
        self.autor1 = crear('a1@x.co', 'Ana', 'Pérez', AUTOR)
        self.autor2 = crear('a2@x.co', 'Beto', 'Ruiz', AUTOR)

    def test_ca198a_cuenta_los_usuarios_habilitados_por_rol(self):
        data = self.consultar()
        roles = self.por_rol(data)
        self.assertEqual(data['usuarios']['total_habilitados'], 4)
        self.assertEqual(roles['ADMIN']['total'], 1)
        self.assertEqual(roles['COMITE']['total'], 1)
        self.assertEqual(roles['AUTOR']['total'], 2)

    def test_los_tres_roles_aparecen_siempre_y_en_orden(self):
        User.objects.exclude(pk=self.admin.pk).delete()
        data = self.consultar()
        self.assertEqual([f['rol'] for f in data['usuarios']['por_rol']], ['ADMIN', 'COMITE', 'AUTOR'])
        self.assertEqual(self.por_rol(data)['AUTOR']['total'], 0)
        self.assertEqual(self.por_rol(data)['AUTOR']['porcentaje'], 0)

    def test_cada_rol_trae_nombre_para_mostrar(self):
        nombres = {f['rol']: f['nombre'] for f in self.consultar()['usuarios']['por_rol']}
        self.assertEqual(nombres, {
            'ADMIN': 'Administradores', 'COMITE': 'Comité científico', 'AUTOR': 'Autores',
        })

    def test_porcentajes_sobre_el_total_de_habilitados(self):
        roles = self.por_rol(self.consultar())
        self.assertEqual(roles['ADMIN']['porcentaje'], 25.0)
        self.assertEqual(roles['AUTOR']['porcentaje'], 50.0)

    def test_porcentaje_redondeado_a_dos_decimales(self):
        crear('a3@x.co', 'Carla', 'Díaz', AUTOR)  # 5 habilitados -> 1/5 = 20 %, 3/5 = 60 %
        crear('a4@x.co', 'Dario', 'Mora', AUTOR)  # 6 habilitados -> 1/6 = 16.67 %
        roles = self.por_rol(self.consultar())
        self.assertEqual(roles['ADMIN']['porcentaje'], 16.67)
        self.assertEqual(roles['AUTOR']['porcentaje'], 66.67)

    def test_una_cuenta_con_varios_roles_se_cuenta_en_cada_uno(self):
        crear('multi@x.co', 'Mario', 'Multi', ADMIN, AUTOR)
        data = self.consultar()
        roles = self.por_rol(data)
        self.assertEqual(data['usuarios']['total_habilitados'], 5)
        self.assertEqual(roles['ADMIN']['total'], 2)
        self.assertEqual(roles['AUTOR']['total'], 3)

    def test_los_usuarios_desactivados_no_cuentan_pero_se_informan(self):
        crear('baja@x.co', 'Baja', 'Uno', AUTOR, activo=False)
        crear('baja2@x.co', 'Baja', 'Dos', COMITE, activo=False)
        data = self.consultar()
        self.assertEqual(data['usuarios']['total_habilitados'], 4)
        self.assertEqual(data['usuarios']['desactivados'], 2)
        self.assertEqual(self.por_rol(data)['AUTOR']['total'], 2)
        self.assertEqual(self.por_rol(data)['COMITE']['total'], 1)

    def test_cuentas_habilitadas_sin_rol_se_informan_aparte(self):
        crear('sinrol@x.co', 'Luis', 'Solo')
        data = self.consultar()
        self.assertEqual(data['usuarios']['sin_rol'], 1)
        self.assertEqual(data['usuarios']['total_habilitados'], 5)

    def test_ca197_se_actualiza_al_cambiar_los_datos(self):
        self.assertEqual(self.consultar()['usuarios']['total_habilitados'], 4)
        crear('nuevo@x.co', 'Nuevo', 'Autor', AUTOR)
        self.assertEqual(self.consultar()['usuarios']['total_habilitados'], 5)
        self.autor1.is_active = False
        self.autor1.save()
        data = self.consultar()
        self.assertEqual(data['usuarios']['total_habilitados'], 4)
        self.assertEqual(data['usuarios']['desactivados'], 1)

    def test_sin_conferencia_no_hay_participacion(self):
        data = self.consultar()
        self.assertIsNone(data['id_conferencia'])
        self.assertIsNone(data['participacion'])

    def test_no_expone_datos_personales(self):
        texto = str(self.consultar())
        for privado in ('@x.co', 'Pérez', 'username', 'password', 'email'):
            self.assertNotIn(privado, texto)

    def test_la_consulta_no_modifica_usuarios(self):
        antes = list(User.objects.order_by('pk').values_list('pk', 'is_active'))
        self.consultar()
        self.assertEqual(list(User.objects.order_by('pk').values_list('pk', 'is_active')), antes)

    def test_solo_acepta_get(self):
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
        self.assertEqual(self.client.delete(self.url).status_code, 405)


class EstadoVacioTests(IndicadoresUsuariosBase):
    def test_ca198_sin_usuarios_habilitados_informa_estado_vacio(self):
        self.client.force_authenticate(None)
        self.assertEqual(indicadores_usuarios()['sin_datos'], False)
        User.objects.all().delete()
        data = indicadores_usuarios()
        self.assertTrue(data['sin_datos'])
        self.assertEqual(data['usuarios']['total_habilitados'], 0)
        self.assertEqual(data['usuarios']['desactivados'], 0)
        self.assertEqual([f['total'] for f in data['usuarios']['por_rol']], [0, 0, 0])
        self.assertEqual([f['porcentaje'] for f in data['usuarios']['por_rol']], [0, 0, 0])

    def test_con_usuarios_no_marca_sin_datos(self):
        self.assertFalse(self.consultar()['sin_datos'])


class ParticipacionPorConferenciaTests(IndicadoresUsuariosBase):
    def setUp(self):
        super().setUp()
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2027')
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.linea_otra = LineaTematica.objects.create(id_conferencia=self.otra, nombre='Redes')
        self.autor1 = crear('a1@x.co', 'Ana', 'Pérez', AUTOR)
        self.autor2 = crear('a2@x.co', 'Beto', 'Ruiz', AUTOR)
        self.eval1 = crear('e1@x.co', 'Eva', 'Uno', COMITE)
        self.eval2 = crear('e2@x.co', 'Eli', 'Dos', COMITE)
        self.art1 = crear_articulo(self.conf, self.linea, self.autor1, 'Uno')
        self.art2 = crear_articulo(self.conf, self.linea, self.autor2, 'Dos')
        self.art_otra = crear_articulo(self.otra, self.linea_otra, self.autor1, 'Otra')

    def asignar(self, articulo, evaluador):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
        )

    def participacion(self, conf=None):
        data = self.consultar(conferencia=(conf or self.conf).pk)
        self.assertEqual(data['id_conferencia'], (conf or self.conf).pk)
        return data['participacion']

    def test_cuenta_autores_y_evaluadores_de_la_conferencia(self):
        self.asignar(self.art1, self.eval1)
        self.asignar(self.art2, self.eval1)
        self.asignar(self.art2, self.eval2)
        self.assertEqual(self.participacion(), {'autores': 2, 'evaluadores': 2})

    def test_un_autor_con_varios_articulos_cuenta_una_vez(self):
        crear_articulo(self.conf, self.linea, self.autor1, 'Otro de Ana')
        self.assertEqual(self.participacion()['autores'], 2)

    def test_no_mezcla_otras_conferencias(self):
        self.asignar(self.art_otra, self.eval2)
        self.assertEqual(self.participacion(), {'autores': 2, 'evaluadores': 0})
        self.assertEqual(self.participacion(self.otra), {'autores': 1, 'evaluadores': 1})

    def test_ignora_articulos_deshabilitados(self):
        self.asignar(self.art1, self.eval1)
        self.art1.habilitado = False
        self.art1.save()
        self.assertEqual(self.participacion(), {'autores': 1, 'evaluadores': 0})

    def test_ignora_cuentas_desactivadas(self):
        self.asignar(self.art1, self.eval1)
        self.eval1.is_active = False
        self.eval1.save()
        self.autor2.is_active = False
        self.autor2.save()
        self.assertEqual(self.participacion(), {'autores': 1, 'evaluadores': 0})

    def test_conferencia_sin_actividad_devuelve_ceros(self):
        vacia = crear_conferencia('Vacía', '2030')
        self.assertEqual(self.participacion(vacia), {'autores': 0, 'evaluadores': 0})

    def test_los_totales_de_usuarios_no_dependen_de_la_conferencia(self):
        con = self.consultar(conferencia=self.conf.pk)['usuarios']
        sin = self.consultar()['usuarios']
        self.assertEqual(con, sin)

    def test_conferencia_inexistente_da_404(self):
        self.assertEqual(self.client.get(self.url, {'conferencia': 99999}).status_code, 404)

    def test_conferencia_no_numerica_da_400(self):
        respuesta = self.client.get(self.url, {'conferencia': 'abc'})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('conferencia', respuesta.data)

    def test_conferencia_vacia_se_trata_como_sin_conferencia(self):
        self.assertIsNone(self.consultar(conferencia='')['participacion'])
