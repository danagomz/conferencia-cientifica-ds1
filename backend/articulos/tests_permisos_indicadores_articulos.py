"""SDGC-366 (HU-028): permisos y servicio de indicadores de artículos del dashboard."""
from django.urls import reverse
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol
from usuarios.roles import ADMIN, AUTOR, COMITE
from usuarios.tests_filtros_usuarios import crear

from .tests_consulta import crear_articulo


class IndicadoresArticulosBase(APITestCase):
    def setUp(self):
        self.url = reverse('dashboard-indicadores-articulos')
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2027')
        self.ia = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.bd = LineaTematica.objects.create(id_conferencia=self.conf, nombre='Bases de datos')
        self.redes = LineaTematica.objects.create(id_conferencia=self.otra, nombre='Redes')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = crear('admin@x.co', 'Laura', 'Admin', ADMIN)
        self.comite = crear('comite@x.co', 'Carlos', 'Gómez', COMITE)

    def consultar(self, usuario=None, rol_activo=None, **params):
        self.client.force_authenticate(usuario or self.admin)
        extra = {'HTTP_X_ROL_ACTIVO': rol_activo} if rol_activo else {}
        return self.client.get(self.url, params, **extra)

    def datos(self, **params):
        respuesta = self.consultar(**params)
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data


class PermisosIndicadoresArticulosTests(IndicadoresArticulosBase):
    """CA-213: el sistema impide el acceso a usuarios no autorizados."""

    def setUp(self):
        super().setUp()
        crear_articulo(self.conf, self.ia, self.autor, 'Uno', 'ACEPTADO')

    def test_ca208_accede_el_administrador(self):
        self.assertEqual(self.consultar(self.admin).status_code, 200)

    def test_ca208_accede_el_comite(self):
        self.assertEqual(self.consultar(self.comite).status_code, 200)

    def test_ca213_el_autor_no_accede(self):
        respuesta = self.consultar(self.autor)
        self.assertEqual(respuesta.status_code, 403)
        self.assertNotIn('total_articulos', respuesta.data)

    def test_ca213_sin_sesion_no_accede(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_ca213_cuenta_sin_roles_no_accede(self):
        self.assertEqual(self.consultar(crear('sinrol@x.co', 'Luis', 'Solo')).status_code, 403)

    def test_ca213_cuenta_desactivada_no_accede(self):
        self.comite.is_active = False
        self.comite.save()
        self.assertIn(self.consultar(self.comite).status_code, (401, 403))

    def test_ca213_cuenta_admin_y_autor_trabajando_como_autor_no_accede(self):
        multi = crear('multi@x.co', 'Mario', 'Multi', ADMIN, AUTOR)
        self.assertEqual(self.consultar(multi, AUTOR).status_code, 403)
        self.assertEqual(self.consultar(multi, ADMIN).status_code, 200)
        self.assertEqual(self.consultar(multi).status_code, 200)

    def test_ca213_no_se_puede_pedir_un_rol_que_la_cuenta_no_tiene(self):
        self.assertEqual(self.consultar(self.autor, COMITE).status_code, 403)

    def test_solo_acepta_get(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
        self.assertEqual(self.client.delete(self.url).status_code, 405)

    def test_usa_la_clase_de_permiso_compartida_del_dashboard(self):
        from usuarios.permisos_dashboard import PuedeConsultarDashboardAdministrativo

        from .servicio_indicadores import IndicadoresArticulosDashboardView

        self.assertEqual(
            IndicadoresArticulosDashboardView.permission_classes,
            [PuedeConsultarDashboardAdministrativo],
        )


class ContenidoIndicadoresArticulosTests(IndicadoresArticulosBase):
    def setUp(self):
        super().setUp()
        crear_articulo(self.conf, self.ia, self.autor, 'A1', 'ACEPTADO')
        crear_articulo(self.conf, self.ia, self.autor, 'A2', 'ACEPTADO')
        crear_articulo(self.conf, self.bd, self.autor, 'A3', 'REGISTRADO')
        crear_articulo(self.conf, self.bd, self.autor, 'A4', 'EN_REVISION')
        crear_articulo(self.otra, self.redes, self.autor, 'B1', 'ACEPTADO')

    def por_linea(self, data):
        return {f['id_linea__nombre']: f for f in data['por_linea']}

    def por_estado(self, data):
        return {f['estado_articulo']: f for f in data['por_estado']}

    def test_ca214a_cantidad_por_linea_tematica_de_la_conferencia(self):
        data = self.datos(conferencia=self.conf.pk)
        lineas = self.por_linea(data)
        self.assertEqual(set(lineas), {'IA', 'Bases de datos'})
        self.assertEqual(lineas['IA']['total'], 2)
        self.assertEqual(lineas['Bases de datos']['total'], 2)

    def test_ca214b_cantidad_por_estado_de_la_conferencia(self):
        estados = self.por_estado(self.datos(conferencia=self.conf.pk))
        self.assertEqual({e: f['total'] for e, f in estados.items()},
                         {'ACEPTADO': 2, 'REGISTRADO': 1, 'EN_REVISION': 1})

    def test_ca210_porcentajes_sobre_los_articulos_de_la_conferencia(self):
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(self.por_linea(data)['IA']['porcentaje'], 50.0)
        estados = self.por_estado(data)
        self.assertEqual(estados['ACEPTADO']['porcentaje'], 50.0)
        self.assertEqual(estados['REGISTRADO']['porcentaje'], 25.0)

    def test_los_porcentajes_de_cada_vista_suman_100(self):
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(round(sum(f['porcentaje'] for f in data['por_linea']), 2), 100.0)
        self.assertEqual(round(sum(f['porcentaje'] for f in data['por_estado']), 2), 100.0)

    def test_ca209_total_de_articulos(self):
        self.assertEqual(self.datos(conferencia=self.conf.pk)['total_articulos'], 4)
        self.assertEqual(self.datos(conferencia=self.otra.pk)['total_articulos'], 1)

    def test_sin_conferencia_incluye_todas_con_porcentaje_propio(self):
        data = self.datos()
        self.assertIsNone(data['id_conferencia'])
        self.assertEqual(data['total_articulos'], 5)
        redes = self.por_linea(data)['Redes']
        self.assertEqual((redes['total'], redes['porcentaje']), (1, 100.0))

    def test_con_conferencia_no_mezcla_otras(self):
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(data['id_conferencia'], self.conf.pk)
        self.assertNotIn('Redes', self.por_linea(data))
        self.assertEqual({f['id_conferencia_id'] for f in data['por_linea']}, {self.conf.pk})

    def test_ca214c_excluye_articulos_deshabilitados(self):
        crear_articulo(self.conf, self.ia, self.autor, 'Fuera', 'ACEPTADO', habilitado=False)
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(data['total_articulos'], 4)
        self.assertEqual(self.por_linea(data)['IA']['total'], 2)
        self.assertEqual(self.por_estado(data)['ACEPTADO']['total'], 2)

    def test_ca211_refleja_los_cambios_de_datos(self):
        self.assertEqual(self.datos(conferencia=self.conf.pk)['total_articulos'], 4)
        crear_articulo(self.conf, self.bd, self.autor, 'Nuevo', 'ACEPTADO')
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(data['total_articulos'], 5)
        self.assertEqual(self.por_estado(data)['ACEPTADO']['total'], 3)

    def test_ca214_conferencia_sin_articulos_da_estado_vacio(self):
        vacia = crear_conferencia('Vacía', '2030')
        data = self.datos(conferencia=vacia.pk)
        self.assertTrue(data['sin_datos'])
        self.assertEqual((data['total_articulos'], data['por_linea'], data['por_estado']), (0, [], []))

    def test_con_articulos_no_marca_sin_datos(self):
        self.assertFalse(self.datos(conferencia=self.conf.pk)['sin_datos'])

    def test_conferencia_inexistente_da_404(self):
        self.assertEqual(self.consultar(conferencia=99999).status_code, 404)

    def test_conferencia_no_numerica_da_400(self):
        respuesta = self.consultar(conferencia='abc')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('conferencia', respuesta.data)

    def test_no_expone_datos_privados(self):
        texto = str(self.datos(conferencia=self.conf.pk))
        for privado in ('A1', 'A2', 'ana@x.co', 'autor@x.co', 'resumen', 'evaluador'):
            self.assertNotIn(privado, texto)
