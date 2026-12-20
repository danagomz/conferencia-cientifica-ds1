from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from usuarios.models import Rol, UsuarioRol

from .models import Conferencia
from .permisos_registro import PuedeRegistrarConferencia, puede_registrar_conferencia
from .tests_lineas import crear_conferencia, usuario_con_rol
from .tests_registro_conferencia import URL, datos


def agregar_rol(usuario, nombre):
    rol, _ = Rol.objects.get_or_create(nombre_rol=nombre, defaults={'descripcion': nombre})
    UsuarioRol.objects.create(usuario=usuario, rol=rol)


class RolActivoRegistroConferenciaTests(APITestCase):
    """SDGC-405 (HU-034): el registro exige un rol activo ADMIN o COMITE que sea de la cuenta."""

    def setUp(self):
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.mixto = usuario_con_rol('mixto@x.co', 'AUTOR')
        agregar_rol(self.mixto, 'ADMIN')
        self.mixto_comite = usuario_con_rol('mixto2@x.co', 'AUTOR')
        agregar_rol(self.mixto_comite, 'COMITE')

    def registrar(self, usuario, rol=None, **cambios):
        self.client.force_authenticate(usuario)
        extra = {'HTTP_X_ROL_ACTIVO': rol} if rol is not None else {}
        return self.client.post(URL, datos(**cambios), format='json', **extra)

    def assertRechazado(self, respuesta):
        self.assertEqual(respuesta.status_code, 403, respuesta.data)
        self.assertEqual(Conferencia.objects.count(), 0)

    # --- casos autorizados ---

    def test_administrador_con_rol_activo_admin_registra(self):
        self.assertEqual(self.registrar(self.admin, 'ADMIN').status_code, 201)

    def test_comite_con_rol_activo_comite_registra(self):
        self.assertEqual(self.registrar(self.comite, 'COMITE').status_code, 201)

    def test_cuenta_con_varios_roles_registra_si_trabaja_como_admin(self):
        self.assertEqual(self.registrar(self.mixto, 'ADMIN').status_code, 201)

    def test_cuenta_con_varios_roles_registra_si_trabaja_como_comite(self):
        self.assertEqual(self.registrar(self.mixto_comite, 'COMITE').status_code, 201)

    def test_el_rol_activo_se_acepta_en_minusculas(self):
        self.assertEqual(self.registrar(self.admin, 'admin').status_code, 201)

    # --- cuenta con varios roles que trabaja como autor ---

    def test_cuenta_admin_y_autor_con_rol_activo_autor_es_rechazada(self):
        self.assertRechazado(self.registrar(self.mixto, 'AUTOR'))

    def test_cuenta_comite_y_autor_con_rol_activo_autor_es_rechazada(self):
        self.assertRechazado(self.registrar(self.mixto_comite, 'AUTOR'))

    def test_autor_con_rol_activo_autor_es_rechazado(self):
        self.assertRechazado(self.registrar(self.autor, 'AUTOR'))

    # --- cabecera ausente o inválida ---

    def test_sin_cabecera_es_rechazado_aunque_la_cuenta_sea_admin(self):
        self.assertRechazado(self.registrar(self.admin))

    def test_cabecera_vacia_es_rechazada(self):
        self.assertRechazado(self.registrar(self.admin, ''))

    def test_cabecera_con_solo_espacios_es_rechazada(self):
        self.assertRechazado(self.registrar(self.admin, '   '))

    def test_rol_desconocido_es_rechazado(self):
        self.assertRechazado(self.registrar(self.admin, 'SUPERVISOR'))

    # --- rol que no pertenece a la cuenta ---

    def test_rol_activo_admin_en_cuenta_solo_comite_es_rechazado(self):
        self.assertRechazado(self.registrar(self.comite, 'ADMIN'))

    def test_rol_activo_comite_en_cuenta_solo_admin_es_rechazado(self):
        self.assertRechazado(self.registrar(self.admin, 'COMITE'))

    def test_autor_que_declara_ser_admin_es_rechazado(self):
        self.assertRechazado(self.registrar(self.autor, 'ADMIN'))

    # --- cuentas especiales ---

    def test_cuenta_desactivada_es_rechazada(self):
        User.objects.filter(pk=self.admin.pk).update(is_active=False)
        self.admin.refresh_from_db()
        self.assertRechazado(self.registrar(self.admin, 'ADMIN'))

    def test_superusuario_registra_si_declara_admin(self):
        super_usuario = User.objects.create_superuser('root@x.co', 'root@x.co', 'Clave#12345')
        self.assertEqual(self.registrar(super_usuario, 'ADMIN').status_code, 201)

    def test_superusuario_sin_cabecera_es_rechazado(self):
        super_usuario = User.objects.create_superuser('root@x.co', 'root@x.co', 'Clave#12345')
        self.assertRechazado(self.registrar(super_usuario))

    def test_superusuario_declarando_autor_es_rechazado(self):
        super_usuario = User.objects.create_superuser('root@x.co', 'root@x.co', 'Clave#12345')
        self.assertRechazado(self.registrar(super_usuario, 'AUTOR'))

    def test_sin_sesion_es_rechazado(self):
        self.client.force_authenticate(None)
        respuesta = self.client.post(URL, datos(), format='json', HTTP_X_ROL_ACTIVO='ADMIN')
        self.assertIn(respuesta.status_code, (401, 403))
        self.assertEqual(Conferencia.objects.count(), 0)

    # --- el rechazo no valida ni guarda nada y el mensaje orienta ---

    def test_el_rechazo_ocurre_antes_de_validar_los_datos(self):
        respuesta = self.registrar(self.mixto, 'AUTOR', nombre='')
        self.assertEqual(respuesta.status_code, 403)

    def test_el_mensaje_de_rechazo_menciona_la_cabecera(self):
        respuesta = self.registrar(self.mixto, 'AUTOR')
        self.assertIn('X-Rol-Activo', str(respuesta.data['detail']))

    # --- la consulta no cambia ---

    def test_cualquier_usuario_con_sesion_consulta_con_o_sin_cabecera(self):
        crear_conferencia()
        for usuario, rol in ((self.autor, 'AUTOR'), (self.mixto, 'AUTOR'), (self.admin, None)):
            self.client.force_authenticate(usuario)
            extra = {'HTTP_X_ROL_ACTIVO': rol} if rol else {}
            self.assertEqual(self.client.get(URL, **extra).status_code, 200)

    def test_sin_sesion_no_consulta(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(URL).status_code, (401, 403))

    # --- la regla se puede usar sola ---

    def test_funcion_y_permiso_coinciden(self):
        class Peticion:
            def __init__(self, usuario, rol):
                self.user = usuario
                self.META = {'HTTP_X_ROL_ACTIVO': rol} if rol else {}
                self.method = 'POST'

        for usuario, rol, esperado in (
            (self.admin, 'ADMIN', True), (self.mixto, 'AUTOR', False), (self.admin, None, False),
        ):
            peticion = Peticion(usuario, rol)
            self.assertEqual(puede_registrar_conferencia(peticion), esperado)
            self.assertEqual(PuedeRegistrarConferencia().has_permission(peticion, None), esperado)
