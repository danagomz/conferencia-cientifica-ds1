from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from usuarios.tests_filtros_usuarios import crear

from .models import AutorArticulo
from .permisos_deshabilitacion import MENSAJE_ES_AUTOR, MENSAJE_SOLO_COMITE
from .tests_consulta import crear_articulo


class PermisosDeshabilitarArticuloTests(APITestCase):
    """SDGC-168 (HU-013): solo miembros autorizados del comité científico."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.otro_comite = usuario_con_rol('comite2@x.co', 'COMITE')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.multirol = crear('multi@x.co', 'Mia', 'Multi', 'COMITE', 'AUTOR')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor)
        self.url = f'/api/articulos/{self.articulo.pk}/deshabilitar/'

    def intentar(self, usuario, **extra):
        self.client.force_authenticate(usuario)
        return self.client.post(self.url, {'confirmar': True}, format='json', **extra)

    def assertIntacto(self):
        self.articulo.refresh_from_db()
        self.assertTrue(self.articulo.habilitado)
        self.assertIsNone(self.articulo.id_usuario_deshabilita)

    def assertDenegado(self, respuesta, mensaje):
        self.assertEqual(respuesta.status_code, 403, respuesta.data)
        self.assertEqual(str(respuesta.data['detail']), mensaje)
        self.assertIntacto()

    # --- quién sí ---

    def test_comite_puede(self):
        self.assertEqual(self.intentar(self.comite).status_code, 200)
        self.articulo.refresh_from_db()
        self.assertFalse(self.articulo.habilitado)

    def test_cualquier_miembro_del_comite_puede(self):
        self.assertEqual(self.intentar(self.otro_comite).status_code, 200)

    def test_cuenta_multirol_con_rol_activo_comite_puede(self):
        respuesta = self.intentar(self.multirol, HTTP_X_ROL_ACTIVO='COMITE')
        self.assertEqual(respuesta.status_code, 200)

    def test_cuenta_multirol_sin_cabecera_usa_todos_sus_roles(self):
        self.assertEqual(self.intentar(self.multirol).status_code, 200)

    # --- quién no ---

    def test_autor_no_puede(self):
        self.assertDenegado(self.intentar(self.autor), MENSAJE_SOLO_COMITE)

    def test_administrador_sin_rol_de_comite_no_puede(self):
        self.assertDenegado(self.intentar(self.admin), MENSAJE_SOLO_COMITE)

    def test_rol_activo_distinto_de_comite_no_puede(self):
        respuesta = self.intentar(self.multirol, HTTP_X_ROL_ACTIVO='AUTOR')
        self.assertDenegado(respuesta, MENSAJE_SOLO_COMITE)

    def test_rol_activo_que_la_cuenta_no_tiene_no_puede(self):
        respuesta = self.intentar(self.comite, HTTP_X_ROL_ACTIVO='ADMIN')
        self.assertDenegado(respuesta, MENSAJE_SOLO_COMITE)

    def test_comite_inactivo_no_puede(self):
        self.comite.is_active = False
        self.comite.save()
        respuesta = self.intentar(self.comite)
        self.assertIn(respuesta.status_code, (401, 403))
        self.assertIntacto()

    def test_sin_sesion_no_puede(self):
        self.client.force_authenticate(None)
        respuesta = self.client.post(self.url, {'confirmar': True}, format='json')
        self.assertIn(respuesta.status_code, (401, 403))
        self.assertIntacto()

    def test_comite_autor_del_articulo_no_puede(self):
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=self.comite, nombres='Carlos', apellidos='C',
            email='comite@x.co', institucion='Univalle', orden_autoria=2,
        )
        self.assertDenegado(self.intentar(self.comite), MENSAJE_ES_AUTOR)

    def test_comite_autor_de_otro_articulo_si_puede(self):
        otro = crear_articulo(self.conf, self.linea, self.comite, titulo='Mio')
        self.assertEqual(self.intentar(self.comite).status_code, 200)
        otro.refresh_from_db()
        self.assertTrue(otro.habilitado)

    # --- la consulta previa tiene las mismas reglas ---

    def test_consulta_previa_solo_para_comite_autorizado(self):
        for usuario in (self.autor, self.admin):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_consulta_previa_de_su_propio_articulo_no_se_permite(self):
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=self.comite, nombres='Carlos', apellidos='C',
            email='comite@x.co', institucion='Univalle', orden_autoria=2,
        )
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    # --- el permiso se revisa antes que la existencia ---

    def test_autor_recibe_403_aunque_el_articulo_no_exista(self):
        self.client.force_authenticate(self.autor)
        respuesta = self.client.post('/api/articulos/99999/deshabilitar/', {'confirmar': True},
                                     format='json')
        self.assertEqual(respuesta.status_code, 403)

    def test_comite_recibe_404_si_el_articulo_no_existe(self):
        self.client.force_authenticate(self.comite)
        respuesta = self.client.post('/api/articulos/99999/deshabilitar/', {'confirmar': True},
                                     format='json')
        self.assertEqual(respuesta.status_code, 404)
