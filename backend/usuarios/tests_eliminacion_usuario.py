from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from articulos.models import AsignacionEvaluador, Evaluacion
from articulos.tests_avales import crear_version
from articulos.tests_consulta import crear_articulo
from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia

from .eliminacion_usuario import (
    ACCION_DESACTIVADO, ACCION_DESACTIVAR, ACCION_ELIMINADO, ACCION_ELIMINAR,
)
from .roles import ADMIN, AUTOR, COMITE
from .tests_filtros_usuarios import crear


class BaseEliminacion(APITestCase):
    """Datos y ayudas comunes de las pruebas de eliminación (HU-005)."""

    def setUp(self):
        self.admin = crear('admin@x.co', 'Ana', 'Admin', ADMIN)
        self.otro_admin = crear('admin2@x.co', 'Beto', 'Admin', ADMIN)
        self.comite = crear('comite@x.co', 'Carlos', 'Comite', COMITE)
        self.evaluador = crear('eval@x.co', 'Eva', 'Evaluadora', COMITE)
        self.autor = crear('autor@x.co', 'Laura', 'Autor', AUTOR)
        self.libre = crear('libre@x.co', 'Lia', 'Libre', AUTOR)
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.client.force_authenticate(self.admin)

    def url(self, usuario):
        return f'/api/usuarios/{usuario.pk}/'

    def eliminar(self, usuario, **extra):
        return self.client.delete(self.url(usuario), **extra)

    def asignar(self, estado=AsignacionEvaluador.ESTADO_ACEPTADA, **kw):
        articulo = crear_articulo(self.conf, self.linea, self.autor, **kw)
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.comite,
            estado_asignacion=estado,
        )

    def evaluar(self, asignacion):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=crear_version(asignacion.id_articulo, self.autor),
            comentarios='ok', decision='ACEPTADO', estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
        )



class EliminarUsuarioTests(BaseEliminacion):
    """SDGC-92 (HU-005): eliminar o desactivar preservando el historial."""

    # --- cuenta sin historial ---

    def test_elimina_cuenta_sin_historial(self):
        respuesta = self.eliminar(self.libre)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['accion'], ACCION_ELIMINADO)
        self.assertTrue(respuesta.data['mensaje'])
        self.assertFalse(User.objects.filter(pk=self.libre.pk).exists())

    def test_comite_elimina_cuenta_sin_historial(self):
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.eliminar(self.libre).status_code, 200)
        self.assertFalse(User.objects.filter(pk=self.libre.pk).exists())

    def test_eliminada_ya_no_existe_para_nueva_consulta(self):
        self.eliminar(self.libre)
        self.assertEqual(self.eliminar(self.libre).status_code, 404)

    # --- cuenta con historial ---

    def test_con_historial_de_jurado_se_desactiva(self):
        self.evaluar(self.asignar())
        respuesta = self.eliminar(self.evaluador)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['accion'], ACCION_DESACTIVADO)
        self.evaluador.refresh_from_db()
        self.assertFalse(self.evaluador.is_active)

    def test_desactivar_conserva_evaluaciones_y_asignaciones(self):
        asignacion = self.asignar()
        self.evaluar(asignacion)
        self.eliminar(self.evaluador)
        self.assertEqual(Evaluacion.objects.count(), 1)
        self.assertEqual(AsignacionEvaluador.objects.filter(pk=asignacion.pk).count(), 1)
        self.assertTrue(User.objects.filter(pk=self.evaluador.pk).exists())

    def test_cuenta_desactivada_no_inicia_sesion(self):
        self.evaluar(self.asignar())
        self.eliminar(self.evaluador)
        self.assertIsNone(authenticate(username='eval@x.co', password='Clave#12345'))

    def test_cuenta_desactivada_sale_de_los_listados(self):
        self.evaluar(self.asignar())
        self.eliminar(self.evaluador)
        correos = [u['email'] for u in self.client.get('/api/usuarios/').data]
        self.assertNotIn('eval@x.co', correos)

    def test_autor_con_articulos_se_desactiva(self):
        crear_articulo(self.conf, self.linea, self.autor)
        respuesta = self.eliminar(self.autor)
        self.assertEqual(respuesta.data['accion'], ACCION_DESACTIVADO)
        self.assertTrue(User.objects.filter(pk=self.autor.pk).exists())

    # --- bloqueos ---

    def test_bloquea_con_evaluaciones_pendientes(self):
        self.asignar(titulo='Redes')
        respuesta = self.eliminar(self.evaluador)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.data['codigo'], 'EVALUACIONES_PENDIENTES')
        self.assertEqual(respuesta.data['total_pendientes'], 1)
        self.assertEqual(respuesta.data['evaluaciones_pendientes'][0]['titulo'], 'Redes')
        self.evaluador.refresh_from_db()
        self.assertTrue(self.evaluador.is_active)

    def test_tras_reasignar_se_elimina_si_no_le_queda_historial(self):
        asignacion = self.asignar()
        self.assertEqual(self.eliminar(self.evaluador).status_code, 409)
        asignacion.id_evaluador = self.libre
        asignacion.save()
        respuesta = self.eliminar(self.evaluador)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['accion'], ACCION_ELIMINADO)

    def test_tras_reasignar_se_desactiva_si_ya_habia_evaluado(self):
        self.evaluar(self.asignar())
        pendiente = self.asignar(titulo='Otro')
        self.assertEqual(self.eliminar(self.evaluador).status_code, 409)
        pendiente.id_evaluador = self.libre
        pendiente.save()
        respuesta = self.eliminar(self.evaluador)
        self.assertEqual(respuesta.data['accion'], ACCION_DESACTIVADO)

    def test_bloquea_al_unico_administrador(self):
        self.otro_admin.is_active = False
        self.otro_admin.save()
        solicitante = crear('super@x.co', 'Su', 'Per', COMITE)
        solicitante.is_superuser = True
        solicitante.save()
        self.client.force_authenticate(solicitante)
        respuesta = self.eliminar(self.admin)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.data['codigo'], 'UNICO_ADMINISTRADOR')
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_active)

    def test_admin_elimina_a_otro_admin_si_hay_mas_de_uno(self):
        respuesta = self.eliminar(self.otro_admin)
        self.assertEqual(respuesta.status_code, 200)

    def test_no_elimina_su_propia_cuenta(self):
        self.assertEqual(self.eliminar(self.admin).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    # --- permisos ---

    def test_autor_no_puede_eliminar(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.eliminar(self.libre).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.libre.pk).exists())

    def test_comite_no_elimina_administradores(self):
        self.client.force_authenticate(self.comite)
        self.assertEqual(self.eliminar(self.otro_admin).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.otro_admin.pk).exists())

    def test_sin_sesion(self):
        self.client.force_authenticate(None)
        self.assertIn(self.eliminar(self.libre).status_code, (401, 403))

    def test_usuario_inexistente(self):
        self.assertEqual(self.client.delete('/api/usuarios/99999/').status_code, 404)

    def test_cancelar_no_modifica_la_cuenta(self):
        # Cancelar la confirmación no llama al endpoint; la consulta previa no cambia nada.
        self.client.get(f'/api/usuarios/{self.libre.pk}/eliminacion/')
        self.assertTrue(User.objects.get(pk=self.libre.pk).is_active)


class PrevisualizarEliminacionTests(BaseEliminacion):
    """GET /api/usuarios/<id>/eliminacion/: lo que ve la pantalla de confirmación."""

    def previa(self, usuario):
        return self.client.get(f'/api/usuarios/{usuario.pk}/eliminacion/')

    def test_sin_historial_se_eliminara(self):
        data = self.previa(self.libre).data
        self.assertTrue(data['puede_continuar'])
        self.assertEqual(data['accion_prevista'], ACCION_ELIMINAR)
        self.assertEqual(data['historial'], [])

    def test_con_historial_se_desactivara(self):
        self.evaluar(self.asignar())
        data = self.previa(self.evaluador).data
        self.assertTrue(data['puede_continuar'])
        self.assertEqual(data['accion_prevista'], ACCION_DESACTIVAR)
        self.assertEqual(data['historial'], ['HISTORIAL_JURADO'])

    def test_con_pendientes_informa_el_bloqueo(self):
        self.asignar()
        respuesta = self.previa(self.evaluador)
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.data['puede_continuar'])
        self.assertEqual(respuesta.data['bloqueo']['codigo'], 'EVALUACIONES_PENDIENTES')
        self.assertIsNone(respuesta.data['accion_prevista'])

    def test_previa_no_modifica_nada(self):
        self.evaluar(self.asignar())
        self.previa(self.evaluador)
        self.previa(self.libre)
        self.assertTrue(User.objects.get(pk=self.evaluador.pk).is_active)
        self.assertTrue(User.objects.filter(pk=self.libre.pk).exists())

    def test_previa_sin_permiso(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.previa(self.libre).status_code, 403)

    def test_previa_de_si_mismo(self):
        self.assertEqual(self.previa(self.admin).status_code, 403)
