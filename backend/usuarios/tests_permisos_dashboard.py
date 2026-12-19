"""SDGC-347 (HU-026): el dashboard administrativo solo lo consultan administrador y comité."""
from django.urls import reverse
from rest_framework.test import APITestCase

from .roles import ADMIN, AUTOR, COMITE
from .tests_filtros_usuarios import crear


class PermisosDashboardTests(APITestCase):
    def setUp(self):
        self.url = reverse('dashboard-indicadores-usuarios')
        self.admin = crear('admin@x.co', 'Laura', 'Admin', ADMIN)
        self.comite = crear('comite@x.co', 'Carlos', 'Gómez', COMITE)
        self.autor = crear('autor@x.co', 'Ana', 'Pérez', AUTOR)
        self.admin_autor = crear('adminautor@x.co', 'Mario', 'Multi', ADMIN, AUTOR)
        self.comite_autor = crear('comiteautor@x.co', 'Sara', 'Multi', COMITE, AUTOR)
        self.sin_rol = crear('sinrol@x.co', 'Luis', 'Solo')

    def consultar(self, usuario, rol_activo=None):
        self.client.force_authenticate(usuario)
        extra = {'HTTP_X_ROL_ACTIVO': rol_activo} if rol_activo else {}
        return self.client.get(self.url, **extra)

    def test_ca189_accede_el_administrador(self):
        self.assertEqual(self.consultar(self.admin).status_code, 200)

    def test_ca190_accede_el_comite(self):
        self.assertEqual(self.consultar(self.comite).status_code, 200)

    def test_ca196_el_autor_no_accede(self):
        respuesta = self.consultar(self.autor)
        self.assertEqual(respuesta.status_code, 403)
        self.assertIn('administrador', respuesta.data['detail'])

    def test_sin_sesion_no_accede(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_cuenta_sin_roles_no_accede(self):
        self.assertEqual(self.consultar(self.sin_rol).status_code, 403)

    def test_cuenta_desactivada_no_accede(self):
        self.admin.is_active = False
        self.admin.save()
        self.assertIn(self.consultar(self.admin).status_code, (401, 403))

    def test_ca195_administrador_que_trabaja_como_autor_no_accede(self):
        self.assertEqual(self.consultar(self.admin_autor, AUTOR).status_code, 403)

    def test_comite_que_trabaja_como_autor_no_accede(self):
        self.assertEqual(self.consultar(self.comite_autor, AUTOR).status_code, 403)

    def test_cuenta_con_dos_roles_accede_con_su_rol_de_administracion(self):
        self.assertEqual(self.consultar(self.admin_autor, ADMIN).status_code, 200)
        self.assertEqual(self.consultar(self.comite_autor, COMITE).status_code, 200)

    def test_sin_cabecera_se_usan_todos_los_roles_de_la_cuenta(self):
        self.assertEqual(self.consultar(self.admin_autor).status_code, 200)

    def test_no_se_puede_pedir_un_rol_que_la_cuenta_no_tiene(self):
        self.assertEqual(self.consultar(self.autor, ADMIN).status_code, 403)
        self.assertEqual(self.consultar(self.comite, ADMIN).status_code, 403)

    def test_la_cabecera_no_distingue_mayusculas(self):
        self.assertEqual(self.consultar(self.admin_autor, 'admin').status_code, 200)
        self.assertEqual(self.consultar(self.admin_autor, 'autor').status_code, 403)

    def test_superusuario_sin_cabecera_accede_pero_como_autor_no(self):
        root = crear('root@x.co', 'Root', 'Root')
        root.is_superuser = True
        root.save()
        self.assertEqual(self.consultar(root).status_code, 200)
        self.assertEqual(self.consultar(root, AUTOR).status_code, 403)

    def test_la_clase_de_permiso_es_reutilizable(self):
        from .permisos_dashboard import (
            PuedeConsultarDashboardAdministrativo,
            puede_consultar_dashboard_administrativo,
        )
        from rest_framework.test import APIRequestFactory

        peticion = APIRequestFactory().get('/')
        peticion.user = self.comite
        self.assertTrue(puede_consultar_dashboard_administrativo(peticion))
        self.assertTrue(PuedeConsultarDashboardAdministrativo().has_permission(peticion, None))
        peticion.user = self.autor
        self.assertFalse(PuedeConsultarDashboardAdministrativo().has_permission(peticion, None))
