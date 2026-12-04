
from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import Aval, AsignacionEvaluador, VersionArticulo
from .tests_consulta import crear_articulo


class ActualizarEstadoPorAvalesTests(TestCase):

    def setUp(self):
        self.conf = crear_conferencia()

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA',
        )

        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.evaluador1 = usuario_con_rol('eva1@x.co', 'COMITE')
        self.evaluador2 = usuario_con_rol('eva2@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf,
            self.linea,
            self.autor,
        )

        self.version = self.crear_version(1)

        self.asignacion1 = self.crear_asignacion(self.evaluador1)
        self.asignacion2 = self.crear_asignacion(self.evaluador2)

    def crear_version(self, numero, tipo='CORREGIDA'):
        return VersionArticulo.objects.create(
            id_articulo=self.articulo,
            numero_version=numero,
            tipo_version=tipo,
            archivo_pdf_path=f'a/{self.articulo.pk}/v{numero}.pdf',
            nombre_archivo=f'v{numero}.pdf',
            tamano_bytes=1000,
            id_usuario_carga=self.autor,
        )

    def crear_asignacion(self, evaluador):
        return AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=evaluador,
            id_usuario_asigna=self.comite,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

    def crear_aval(
        self,
        evaluador,
        version=None,
        decision=Aval.DECISION_FAVORABLE,
        tipo=Aval.TIPO_PRESENTACION,
        asignacion=None,
    ):
        if asignacion is None:
            asignacion = (
                self.asignacion1
                if evaluador == self.evaluador1
                else self.asignacion2
            )

        return Aval.objects.create(
            id_version=version or self.version,
            id_usuario_emite=evaluador,
            id_asignacion=asignacion,
            tipo_aval=tipo,
            decision_aval=decision,
            comentarios='Resultado de la revisión.',
        )

    def test_un_aval_favorable_no_actualiza_estado(self):
        self.crear_aval(self.evaluador1)

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')

    def test_dos_avales_favorables_de_evaluadores_distintos_actualizan_estado(self):
        self.crear_aval(self.evaluador1)
        self.crear_aval(self.evaluador2)

        self.articulo.refresh_from_db()

        self.assertEqual(
            self.articulo.estado_articulo,
            'CON AVAL PARA PRESENTACIÓN',
        )

    def test_dos_avales_del_mismo_evaluador_no_actualizan_estado(self):
        self.crear_aval(self.evaluador1)

        self.crear_aval(
            self.evaluador1,
            asignacion=self.asignacion1,
        )

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')

    def test_aval_no_favorable_no_cuenta(self):
        self.crear_aval(
            self.evaluador1,
            decision=Aval.DECISION_NO_FAVORABLE,
        )
        self.crear_aval(self.evaluador2)

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')

    def test_aval_de_publicacion_no_cuenta(self):
        self.crear_aval(
            self.evaluador1,
            tipo=Aval.TIPO_PUBLICACION,
        )
        self.crear_aval(self.evaluador2)

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')

    def test_avales_de_versiones_diferentes_no_se_suman(self):
        otra_version = self.crear_version(2)

        self.crear_aval(self.evaluador1, version=self.version)
        self.crear_aval(self.evaluador2, version=otra_version)

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')

    def test_avales_de_version_original_no_actualizan_estado(self):
        version_original = self.crear_version(3, tipo='ORIGINAL')

        self.crear_aval(self.evaluador1, version=version_original)
        self.crear_aval(self.evaluador2, version=version_original)

        self.articulo.refresh_from_db()

        self.assertEqual(self.articulo.estado_articulo, 'REGISTRADO')
