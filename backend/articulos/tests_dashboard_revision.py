from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AsignacionEvaluador, Evaluacion, VersionArticulo
from .queries import consultar_datos_revision_dashboard
from .tests_consulta import crear_articulo


class DatosRevisionDashboardTests(APITestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.eva1 = usuario_con_rol('eva1@x.co', 'COMITE')
        self.eva2 = usuario_con_rol('eva2@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor
        )

        self.version = VersionArticulo.objects.create(
            id_articulo=self.articulo,
            numero_version=1,
            tipo_version='ORIGINAL',
            archivo_pdf_path='articulos/1/v1.pdf',
            nombre_archivo='v1.pdf',
            tamano_bytes=1000,
            id_usuario_carga=self.autor,
        )

        self.asignacion1 = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.eva1,
            id_usuario_asigna=self.eva2,
        )

        self.asignacion2 = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.eva2,
            id_usuario_asigna=self.eva1,
        )

    def test_incluye_asignaciones_sin_evaluaciones(self):
        resultados = list(consultar_datos_revision_dashboard())

        self.assertEqual(len(resultados), 2)

        asignacion = next(
            a for a in resultados
            if a.id_asignacion == self.asignacion1.id_asignacion
        )

        self.assertEqual(list(asignacion.evaluaciones.all()), [])

    def test_recupera_evaluaciones_de_cada_asignacion(self):
        evaluacion = Evaluacion.objects.create(
            id_asignacion=self.asignacion1,
            id_version=self.version,
            comentarios='Buen trabajo',
            decision='ACEPTAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[
                {'dimension': 'Claridad', 'calificacion': 4}
            ],
        )

        resultados = list(consultar_datos_revision_dashboard())

        asignacion = next(
            a for a in resultados
            if a.id_asignacion == self.asignacion1.id_asignacion
        )

        evaluaciones = list(asignacion.evaluaciones.all())

        self.assertEqual(len(evaluaciones), 1)
        self.assertEqual(evaluaciones[0].id_evaluacion, evaluacion.id_evaluacion)
        self.assertEqual(evaluaciones[0].decision, 'ACEPTAR')
        self.assertEqual(evaluaciones[0].id_version, self.version)

    def test_excluye_asignaciones_de_articulos_deshabilitados(self):
        deshabilitado = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
            titulo='Articulo deshabilitado',
            habilitado=False,
        )

        AsignacionEvaluador.objects.create(
            id_articulo=deshabilitado,
            id_evaluador=self.eva1,
            id_usuario_asigna=self.eva2,
        )

        resultados = list(consultar_datos_revision_dashboard())

        articulos = {a.id_articulo_id for a in resultados}

        self.assertEqual(articulos, {self.articulo.id_articulo})

    def test_consulta_vacia_si_no_hay_asignaciones(self):
        AsignacionEvaluador.objects.all().delete()

        resultados = consultar_datos_revision_dashboard()

        self.assertEqual(list(resultados), [])
