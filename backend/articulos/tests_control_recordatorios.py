from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .control_recordatorios import (
    MOTIVO_ARTICULO_DESHABILITADO,
    MOTIVO_EVALUACION_REGISTRADA,
    MOTIVO_EVALUADOR_INACTIVO,
    MOTIVO_PLAZO_NO_INICIADO,
    MOTIVO_PLAZO_VENCIDO,
    MOTIVO_SIN_CORREO,
    MOTIVO_SIN_PLAZO,
    asignaciones_con_recordatorio,
    corresponde_recordatorio,
    motivo_sin_recordatorio,
)
from .models import AsignacionEvaluador, Evaluacion
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class ControlRecordatoriosTests(APITestCase):
    """SDGC-290: solo corresponde recordatorio a evaluaciones pendientes con plazo vigente."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor)
        self.version = crear_version(self.articulo, self.autor)
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=self.ahora - timedelta(days=5), fecha_fin=self.ahora + timedelta(days=2),
        )
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.asignacion = self.asignar(self.evaluador)

    def asignar(self, evaluador, articulo=None, estado=AsignacionEvaluador.ESTADO_ASIGNADA):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo or self.articulo, id_evaluador=evaluador,
            id_usuario_asigna=self.admin, estado_asignacion=estado,
        )

    def evaluar(self, asignacion, version=None):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=version or self.version, comentarios='c',
            decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
        )

    def assert_sin_recordatorio(self, motivo, ahora=None):
        self.assertEqual(motivo_sin_recordatorio(self.asignacion, ahora), motivo)
        self.assertFalse(corresponde_recordatorio(self.asignacion, ahora))
        self.assertNotIn(self.asignacion, asignaciones_con_recordatorio(ahora))

    def assert_con_recordatorio(self, ahora=None):
        self.assertIsNone(motivo_sin_recordatorio(self.asignacion, ahora))
        self.assertTrue(corresponde_recordatorio(self.asignacion, ahora))
        self.assertIn(self.asignacion, asignaciones_con_recordatorio(ahora))

    def test_corresponde_recordatorio_a_una_evaluacion_pendiente_con_plazo_vigente(self):
        self.assert_con_recordatorio()

    def test_corresponde_al_evaluador_que_aun_no_acepto_y_al_que_ya_acepto(self):
        self.assert_con_recordatorio()
        self.asignacion.estado_asignacion = AsignacionEvaluador.ESTADO_ACEPTADA
        self.asignacion.save()
        self.assert_con_recordatorio()

    def test_no_corresponde_si_el_evaluador_ya_registro_su_evaluacion(self):
        self.evaluar(self.asignacion)
        self.assert_sin_recordatorio(MOTIVO_EVALUACION_REGISTRADA)

    def test_la_evaluacion_de_otro_jurado_no_cuenta_como_completada(self):
        otro = usuario_con_rol('otro@x.co', 'COMITE')
        self.evaluar(self.asignar(otro))
        self.assert_con_recordatorio()

    def test_no_corresponde_si_el_plazo_de_evaluacion_ya_vencio(self):
        self.assert_sin_recordatorio(MOTIVO_PLAZO_VENCIDO, self.ahora + timedelta(days=3))

    def test_no_corresponde_si_el_plazo_aun_no_comienza(self):
        self.assert_sin_recordatorio(MOTIVO_PLAZO_NO_INICIADO, self.ahora - timedelta(days=6))

    def test_no_corresponde_si_la_conferencia_no_tiene_plazo_de_evaluacion(self):
        self.plazo.delete()
        self.assert_sin_recordatorio(MOTIVO_SIN_PLAZO)

    def test_solo_cuenta_el_plazo_de_evaluacion_no_otros_plazos(self):
        self.plazo.delete()
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.POSTULACION,
            fecha_inicio=self.ahora - timedelta(days=5), fecha_fin=self.ahora + timedelta(days=2),
        )
        self.assert_sin_recordatorio(MOTIVO_SIN_PLAZO)

    def test_los_limites_del_plazo_son_inclusivos(self):
        self.assert_con_recordatorio(self.plazo.fecha_inicio)
        self.assert_con_recordatorio(self.plazo.fecha_fin)

    def test_no_corresponde_si_el_articulo_esta_deshabilitado(self):
        self.articulo.habilitado = False
        self.articulo.save()
        self.assert_sin_recordatorio(MOTIVO_ARTICULO_DESHABILITADO)

    def test_no_corresponde_si_el_evaluador_esta_inactivo(self):
        self.evaluador.is_active = False
        self.evaluador.save()
        self.assert_sin_recordatorio(MOTIVO_EVALUADOR_INACTIVO)

    def test_no_corresponde_si_el_evaluador_no_tiene_correo(self):
        for correo in ('', '   '):
            self.evaluador.email = correo
            self.evaluador.save()
            self.assert_sin_recordatorio(MOTIVO_SIN_CORREO)

    def test_el_plazo_de_otra_conferencia_no_aplica(self):
        otra = crear_conferencia(nombre='Congreso B', edicion='2027')
        linea = LineaTematica.objects.create(id_conferencia=otra, nombre='Redes')
        articulo = crear_articulo(otra, linea, self.autor, titulo='De otra conferencia')
        asignacion = self.asignar(usuario_con_rol('eva2@x.co', 'COMITE'), articulo)
        self.assertEqual(motivo_sin_recordatorio(asignacion), MOTIVO_SIN_PLAZO)
        self.assertNotIn(asignacion, asignaciones_con_recordatorio())

    def test_la_consulta_y_la_regla_por_asignacion_coinciden(self):
        evaluadas = self.asignar(usuario_con_rol('b@x.co', 'COMITE'))
        self.evaluar(evaluadas)
        sin_correo = self.asignar(usuario_con_rol('c@x.co', 'COMITE'))
        sin_correo.id_evaluador.email = ''
        sin_correo.id_evaluador.save()
        pendiente = self.asignar(usuario_con_rol('d@x.co', 'COMITE'))

        for ahora in (None, self.ahora + timedelta(days=3)):
            esperadas = {
                a.pk for a in AsignacionEvaluador.objects.all()
                if corresponde_recordatorio(a, ahora)
            }
            self.assertEqual({a.pk for a in asignaciones_con_recordatorio(ahora)}, esperadas)

        self.assertEqual(
            {a.pk for a in asignaciones_con_recordatorio()},
            {self.asignacion.pk, pendiente.pk},
        )
