
from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import Aval, AsignacionEvaluador, VersionArticulo
from .tests_consulta import crear_articulo


def crear_version(articulo, usuario):
    return VersionArticulo.objects.create(
        id_articulo=articulo,
        numero_version=1,
        tipo_version='CORREGIDA',
        archivo_pdf_path=f'a/{articulo.pk}/v1.pdf',
        nombre_archivo='v1.pdf',
        tamano_bytes=1000,
        id_usuario_carga=usuario,
    )


class AvalModeloTests(TestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )

        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
        )

        self.version = crear_version(
            self.articulo,
            self.autor,
        )

        self.asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.evaluador,
            id_usuario_asigna=self.comite,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

    def test_guarda_aval_favorable_asociado_a_version_y_evaluador(self):
        aval = Aval.objects.create(
            id_version=self.version,
            id_usuario_emite=self.evaluador,
            id_asignacion=self.asignacion,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
            comentarios='La versión corregida cumple las condiciones.',
        )

        self.assertEqual(Aval.objects.count(), 1)
        self.assertEqual(aval.id_version, self.version)
        self.assertEqual(aval.id_usuario_emite, self.evaluador)
        self.assertEqual(aval.id_asignacion, self.asignacion)
        self.assertEqual(aval.tipo_aval, 'PRESENTACION')
        self.assertEqual(aval.decision_aval, 'FAVORABLE')

    def test_guarda_aval_final_asociado_a_version_y_revisor(self):
        aval = Aval.objects.create(
            id_version=self.version,
            id_usuario_emite=self.comite,
            id_asignacion=None,
            tipo_aval=Aval.TIPO_PUBLICACION,
            decision_aval=Aval.DECISION_FAVORABLE,
            comentarios='La versión final y los documentos cumplen los requisitos.',
        )

        self.assertEqual(Aval.objects.count(), 1)
        self.assertEqual(aval.id_version, self.version)
        self.assertEqual(aval.id_usuario_emite, self.comite)
        self.assertIsNone(aval.id_asignacion)
        self.assertEqual(aval.tipo_aval, Aval.TIPO_PUBLICACION)
        self.assertEqual(aval.decision_aval, Aval.DECISION_FAVORABLE)

    def test_guarda_aval_no_favorable(self):
        aval = Aval.objects.create(
            id_version=self.version,
            id_usuario_emite=self.evaluador,
            id_asignacion=self.asignacion,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_NO_FAVORABLE,
            comentarios='La versión todavía requiere mejoras.',
        )

        self.assertEqual(aval.decision_aval, 'NO_FAVORABLE')

    def test_permite_guardar_aval_sin_asignacion(self):
        aval = Aval.objects.create(
            id_version=self.version,
            id_usuario_emite=self.evaluador,
            id_asignacion=None,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
            comentarios='Aval registrado sin asignación asociada.',
        )

        self.assertIsNone(aval.id_asignacion)
        self.assertEqual(Aval.objects.count(), 1)
