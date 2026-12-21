from rest_framework.test import APITestCase

from articulos.models import AsignacionEvaluador, Evaluacion
from articulos.tests_avales import crear_version
from articulos.tests_consulta import crear_articulo
from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia

from .bloqueos_eliminacion import (
    CODIGO_EVALUACIONES_PENDIENTES, HISTORIAL_ARTICULOS, HISTORIAL_GESTION, HISTORIAL_JURADO,
    debe_desactivarse, evaluaciones_pendientes, historial_del_usuario,
    validar_sin_evaluaciones_pendientes,
)
from .permisos_eliminacion import EliminacionBloqueada
from .roles import AUTOR, COMITE
from .tests_filtros_usuarios import crear


class BloqueosEliminacionTests(APITestCase):
    """SDGC-93 (HU-005): evaluaciones pendientes e historial de jurado."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = crear('autor@x.co', 'Laura', 'Autor', AUTOR)
        self.comite = crear('comite@x.co', 'Carlos', 'Comite', COMITE)
        self.evaluador = crear('eval@x.co', 'Eva', 'Evaluadora', COMITE)
        self.libre = crear('libre@x.co', 'Lia', 'Libre', AUTOR)

    def asignar(self, articulo, estado=AsignacionEvaluador.ESTADO_ACEPTADA):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.comite,
            estado_asignacion=estado,
        )

    def articulo(self, **kw):
        return crear_articulo(self.conf, self.linea, self.autor, **kw)

    def evaluar(self, asignacion):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=crear_version(asignacion.id_articulo, self.autor),
            comentarios='ok', decision='ACEPTADO', estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
        )

    # --- evaluaciones pendientes ---

    def test_sin_asignaciones_no_hay_pendientes(self):
        self.assertEqual(list(evaluaciones_pendientes(self.evaluador)), [])
        validar_sin_evaluaciones_pendientes(self.evaluador)

    def test_asignada_o_aceptada_sin_evaluar_es_pendiente(self):
        a1 = self.asignar(self.articulo(titulo='Uno'), AsignacionEvaluador.ESTADO_ASIGNADA)
        a2 = self.asignar(self.articulo(titulo='Dos'))
        pendientes = list(evaluaciones_pendientes(self.evaluador))
        self.assertEqual([p.pk for p in pendientes], [a1.pk, a2.pk])

    def test_bloquea_con_detalle_de_pendientes(self):
        asignacion = self.asignar(self.articulo(titulo='Redes'))
        with self.assertRaises(EliminacionBloqueada) as contexto:
            validar_sin_evaluaciones_pendientes(self.evaluador)
        detalle = contexto.exception.detail
        self.assertEqual(detalle['codigo'], CODIGO_EVALUACIONES_PENDIENTES)
        self.assertEqual(detalle['total_pendientes'], 1)
        self.assertEqual(detalle['evaluaciones_pendientes'][0]['id_asignacion'], asignacion.pk)
        self.assertEqual(detalle['evaluaciones_pendientes'][0]['titulo'], 'Redes')
        self.assertEqual(contexto.exception.status_code, 409)

    def test_evaluacion_ya_registrada_no_es_pendiente(self):
        self.evaluar(self.asignar(self.articulo()))
        self.assertEqual(list(evaluaciones_pendientes(self.evaluador)), [])

    def test_articulo_deshabilitado_no_cuenta_como_pendiente(self):
        self.asignar(self.articulo(habilitado=False))
        self.assertEqual(list(evaluaciones_pendientes(self.evaluador)), [])

    def test_pendientes_de_otro_usuario_no_cuentan(self):
        self.asignar(self.articulo())
        self.assertEqual(list(evaluaciones_pendientes(self.libre)), [])

    def test_reasignar_desbloquea(self):
        asignacion = self.asignar(self.articulo())
        asignacion.id_evaluador = self.libre
        asignacion.save()
        validar_sin_evaluaciones_pendientes(self.evaluador)

    # --- historial ---

    def test_cuenta_sin_historial_se_puede_eliminar(self):
        self.assertEqual(historial_del_usuario(self.libre), [])
        self.assertFalse(debe_desactivarse(self.libre))

    def test_historial_de_jurado_se_desactiva(self):
        self.evaluar(self.asignar(self.articulo()))
        self.assertEqual(historial_del_usuario(self.evaluador), [HISTORIAL_JURADO])
        self.assertTrue(debe_desactivarse(self.evaluador))

    def test_autor_con_articulos_se_desactiva(self):
        self.articulo()
        self.assertIn(HISTORIAL_ARTICULOS, historial_del_usuario(self.autor))
        self.assertTrue(debe_desactivarse(self.autor))

    def test_quien_asigno_evaluadores_se_desactiva(self):
        self.asignar(self.articulo())
        self.assertEqual(historial_del_usuario(self.comite), [HISTORIAL_GESTION])
        self.assertTrue(debe_desactivarse(self.comite))

    def test_asignacion_ya_evaluada_y_otro_historial(self):
        self.evaluar(self.asignar(self.articulo()))
        self.assertEqual(
            historial_del_usuario(self.comite), [HISTORIAL_GESTION],
        )
