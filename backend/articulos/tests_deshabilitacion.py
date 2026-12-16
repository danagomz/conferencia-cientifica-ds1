from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .deshabilitacion import ADVERTENCIA_IRREVERSIBLE, ESTADO_DESHABILITADO
from .models import Articulo, AsignacionEvaluador, AutorArticulo, Evaluacion
from .tests_avales import crear_version
from .tests_consulta import crear_articulo


class DeshabilitarArticuloTests(APITestCase):
    """SDGC-166 (HU-013): cambio irreversible del estado a DESHABILITADO."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, estado='ACEPTADO')
        self.url = f'/api/articulos/{self.articulo.pk}/deshabilitar/'
        self.client.force_authenticate(self.comite)

    def deshabilitar(self, **datos):
        return self.client.post(self.url, {'confirmar': True, **datos}, format='json')

    # --- deshabilitar ---

    def test_deshabilita_con_confirmacion(self):
        respuesta = self.deshabilitar()
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.assertEqual(respuesta.data['articulo']['estado_articulo'], ESTADO_DESHABILITADO)
        self.assertFalse(respuesta.data['articulo']['habilitado'])
        self.assertTrue(respuesta.data['mensaje'])

    def test_guarda_estado_fecha_y_usuario(self):
        self.deshabilitar()
        self.articulo.refresh_from_db()
        self.assertFalse(self.articulo.habilitado)
        self.assertEqual(self.articulo.estado_articulo, ESTADO_DESHABILITADO)
        self.assertIsNotNone(self.articulo.fecha_deshabilitacion)
        self.assertEqual(self.articulo.id_usuario_deshabilita, self.comite)

    def test_sin_confirmacion_no_cambia_nada_y_muestra_la_advertencia(self):
        for cuerpo in ({}, {'confirmar': False}, {'confirmar': 'true'}, {'confirmar': 1}):
            respuesta = self.client.post(self.url, cuerpo, format='json')
            self.assertEqual(respuesta.status_code, 400, cuerpo)
            self.assertIn('confirmar', respuesta.data)
            self.assertEqual(respuesta.data['advertencia'], ADVERTENCIA_IRREVERSIBLE)
        self.articulo.refresh_from_db()
        self.assertTrue(self.articulo.habilitado)
        self.assertEqual(self.articulo.estado_articulo, 'ACEPTADO')

    def test_deshabilitar_dos_veces_es_conflicto(self):
        self.deshabilitar()
        respuesta = self.deshabilitar()
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('no se puede reactivar', str(respuesta.data))

    def test_otros_articulos_no_cambian(self):
        otro = crear_articulo(self.conf, self.linea, self.autor, titulo='Otro')
        self.deshabilitar()
        otro.refresh_from_db()
        self.assertTrue(otro.habilitado)

    def test_articulo_inexistente(self):
        respuesta = self.client.post('/api/articulos/99999/deshabilitar/', {'confirmar': True},
                                     format='json')
        self.assertEqual(respuesta.status_code, 404)

    # --- historial (CA-089) ---

    def test_conserva_versiones_evaluaciones_asignaciones_y_autores(self):
        version = crear_version(self.articulo, self.autor)
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.comite, id_usuario_asigna=self.comite,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=version, comentarios='ok', decision='ACEPTADO',
            estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
        )
        antes = (
            self.articulo.versiones.count(), AsignacionEvaluador.objects.count(),
            Evaluacion.objects.count(), AutorArticulo.objects.count(),
        )
        self.deshabilitar()
        despues = (
            self.articulo.versiones.count(), AsignacionEvaluador.objects.count(),
            Evaluacion.objects.count(), AutorArticulo.objects.count(),
        )
        self.assertEqual(antes, despues)
        self.assertTrue(Articulo.objects.filter(pk=self.articulo.pk).exists())

    # --- no reactivar (CA-090A) ---

    def test_no_hay_operacion_para_reactivar(self):
        self.deshabilitar()
        for metodo in ('put', 'patch', 'delete'):
            respuesta = getattr(self.client, metodo)(self.url, {'habilitado': True}, format='json')
            self.assertEqual(respuesta.status_code, 405, metodo)
        self.articulo.refresh_from_db()
        self.assertFalse(self.articulo.habilitado)

    # --- consulta previa (advertencia) ---

    def test_get_muestra_la_advertencia(self):
        data = self.client.get(self.url).data
        self.assertTrue(data['puede_deshabilitar'])
        self.assertEqual(data['advertencia'], ADVERTENCIA_IRREVERSIBLE)
        self.assertEqual(data['titulo'], self.articulo.titulo)

    def test_get_no_cambia_nada(self):
        self.client.get(self.url)
        self.articulo.refresh_from_db()
        self.assertTrue(self.articulo.habilitado)

    def test_get_de_un_articulo_ya_deshabilitado(self):
        self.deshabilitar()
        data = self.client.get(self.url).data
        self.assertFalse(data['puede_deshabilitar'])
        self.assertIsNone(data['advertencia'])
        self.assertTrue(data['mensaje'])

    # --- permisos básicos ---

    def test_autor_no_puede(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.deshabilitar().status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.articulo.refresh_from_db()
        self.assertTrue(self.articulo.habilitado)

    def test_sin_sesion_no_puede(self):
        self.client.force_authenticate(None)
        self.assertIn(self.deshabilitar().status_code, (401, 403))
