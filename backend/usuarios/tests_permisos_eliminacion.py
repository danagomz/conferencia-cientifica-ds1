from types import SimpleNamespace

from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from .permisos_eliminacion import (
    CODIGO_UNICO_ADMINISTRADOR, MENSAJE_COMITE_NO_ELIMINA_ADMIN, MENSAJE_CUENTA_PROPIA,
    MENSAJE_SIN_PERMISO, EliminacionBloqueada, es_unico_administrador,
    puede_eliminar_usuarios, puede_gestionar_cuenta, validar_permiso_eliminacion,
)
from .roles import ADMIN, AUTOR, COMITE
from .tests_filtros_usuarios import crear


def peticion(usuario, rol_activo=None):
    meta = {'HTTP_X_ROL_ACTIVO': rol_activo} if rol_activo else {}
    return SimpleNamespace(user=usuario, META=meta)


class PermisosEliminacionTests(APITestCase):
    """SDGC-411 (HU-005): permisos y regla de administrador único."""

    def setUp(self):
        self.admin = crear('admin@x.co', 'Ana', 'Admin', ADMIN)
        self.otro_admin = crear('admin2@x.co', 'Beto', 'Admin', ADMIN)
        self.comite = crear('comite@x.co', 'Carlos', 'Comite', COMITE)
        self.otro_comite = crear('comite2@x.co', 'Clara', 'Comite', COMITE)
        self.autor = crear('autor@x.co', 'Laura', 'Autor', AUTOR)
        self.otro_autor = crear('autor2@x.co', 'Mario', 'Autor', AUTOR)
        self.multirol = crear('multi@x.co', 'Mia', 'Multi', ADMIN, AUTOR)

    def assertPermitido(self, quien, objetivo, **kw):
        validar_permiso_eliminacion(peticion(quien, **kw), objetivo)

    def assertDenegado(self, quien, objetivo, mensaje=None, **kw):
        with self.assertRaises(PermissionDenied) as contexto:
            validar_permiso_eliminacion(peticion(quien, **kw), objetivo)
        if mensaje:
            self.assertEqual(str(contexto.exception.detail), mensaje)

    # --- quién puede ---

    def test_admin_y_comite_pueden_eliminar(self):
        self.assertTrue(puede_eliminar_usuarios(peticion(self.admin)))
        self.assertTrue(puede_eliminar_usuarios(peticion(self.comite)))

    def test_autor_no_puede(self):
        self.assertFalse(puede_eliminar_usuarios(peticion(self.autor)))
        self.assertDenegado(self.autor, self.otro_autor, MENSAJE_SIN_PERMISO)

    def test_rol_activo_autor_de_un_admin_no_puede(self):
        self.assertDenegado(self.multirol, self.autor, MENSAJE_SIN_PERMISO, rol_activo='AUTOR')

    def test_rol_activo_admin_de_cuenta_multirol_puede(self):
        self.assertPermitido(self.multirol, self.autor, rol_activo='ADMIN')

    # --- a quién ---

    def test_admin_elimina_a_cualquier_cuenta(self):
        for objetivo in (self.otro_admin, self.comite, self.autor, self.multirol):
            self.assertPermitido(self.admin, objetivo)

    def test_comite_elimina_autores_y_comite(self):
        for objetivo in (self.autor, self.otro_comite):
            self.assertPermitido(self.comite, objetivo)

    def test_comite_no_elimina_administradores(self):
        for objetivo in (self.admin, self.multirol):
            self.assertDenegado(self.comite, objetivo, MENSAJE_COMITE_NO_ELIMINA_ADMIN)
            self.assertFalse(puede_gestionar_cuenta(peticion(self.comite), objetivo))

    def test_nadie_elimina_su_propia_cuenta(self):
        self.assertDenegado(self.admin, self.admin, MENSAJE_CUENTA_PROPIA)
        self.assertDenegado(self.comite, self.comite, MENSAJE_CUENTA_PROPIA)

    # --- administrador único ---

    def test_unico_administrador(self):
        self.otro_admin.is_active = False
        self.otro_admin.save()
        self.multirol.is_active = False
        self.multirol.save()
        self.assertTrue(es_unico_administrador(self.admin))
        self.assertFalse(es_unico_administrador(self.comite))

    def test_con_varios_administradores_activos_no_es_unico(self):
        self.assertFalse(es_unico_administrador(self.admin))

    def test_bloquea_eliminar_al_unico_administrador(self):
        self.otro_admin.is_active = False
        self.otro_admin.save()
        self.multirol.is_active = False
        self.multirol.save()
        quien = crear('super@x.co', 'Su', 'Per', COMITE)
        quien.is_superuser = True
        quien.save()
        with self.assertRaises(EliminacionBloqueada) as contexto:
            validar_permiso_eliminacion(peticion(quien), self.admin)
        self.assertEqual(contexto.exception.detail['codigo'], CODIGO_UNICO_ADMINISTRADOR)
        self.assertEqual(contexto.exception.status_code, 409)
