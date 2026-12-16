
from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .deshabilitacion import ESTADO_DESHABILITADO
from .models import (
    Articulo,
    AsignacionEvaluador,
    AutorArticulo,
    Aval,
    DecisionComite,
    EntregaFinalArticulo,
    Evaluacion,
    NotificacionDecision,
    RecordatorioEvaluador,
    VersionArticulo,
)
from .tests_consulta import crear_articulo


class ConservacionHistorialDeshabilitacionTests(APITestCase):
    """SDGC-167 (HU-013): conservar los historiales al deshabilitar un artículo."""

    def setUp(self):
        self.conferencia = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='IA',
        )
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
            estado='ACEPTADO',
        )

        self.client.force_authenticate(self.comite)
        self.url = f'/api/articulos/{self.articulo.pk}/deshabilitar/'

    def test_conserva_todos_los_registros_historicos_al_deshabilitar(self):
        # Autoría
        autor_articulo = AutorArticulo.objects.create(
            id_articulo=self.articulo,
            id_usuario=self.autor,
            nombres='Autor',
            apellidos='Prueba',
            email='autor@x.co',
            institucion='Universidad',
            orden_autoria=1,
        )

        # Versión y asignación
        version = VersionArticulo.objects.create(
            id_articulo=self.articulo,
            numero_version=1,
            tipo_version='CORREGIDA',
            archivo_pdf_path=f'a/{self.articulo.pk}/v1.pdf',
            nombre_archivo='v1.pdf',
            tamano_bytes=1000,
            id_usuario_carga=self.autor,
        )

        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.comite,
            id_usuario_asigna=self.comite,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

        evaluacion = Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=version,
            comentarios='Evaluación conservada.',
            decision='ACEPTAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
        )

        aval = Aval.objects.create(
            id_version=version,
            id_usuario_emite=self.comite,
            id_asignacion=asignacion,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
            comentarios='Aval conservado.',
        )

        # Decisión y notificación
        decision = DecisionComite.objects.create(
            id_articulo=self.articulo,
            id_usuario_decide=self.comite,
            decision='ACEPTADO',
            fundamentos='Decisión conservada.',
            total_aceptaciones=3,
            total_rechazos=0,
        )

        notificacion = NotificacionDecision.objects.create(
            id_decision=decision,
            id_autor=autor_articulo,
            destinatario='autor@x.co',
            asunto='Decisión del artículo',
            estado_envio=NotificacionDecision.ESTADO_ENVIADA,
        )

        # Recordatorio
        recordatorio = RecordatorioEvaluador.objects.create(
            id_asignacion=asignacion,
            destinatario='comite@x.co',
            asunto='Recordatorio de evaluación',
            estado_envio=RecordatorioEvaluador.ESTADO_ENVIADO,
            fecha_limite=timezone.now(),
        )

        # Entrega final
        entrega = EntregaFinalArticulo.objects.create(
            id_articulo=self.articulo,
            numero_entrega=1,
            archivo_final_path='articulos/1/entregas/final.pdf',
            nombre_archivo_final='final.pdf',
            tamano_archivo_final=1500,
            archivo_cesion_path='articulos/1/entregas/cesion.pdf',
            nombre_archivo_cesion='cesion.pdf',
            tamano_archivo_cesion=800,
            fecha_entrega=timezone.now(),
            id_usuario_carga=self.autor,
        )

        # Deshabilitar el artículo con confirmación
        respuesta = self.client.post(
            self.url,
            {'confirmar': True},
            format='json',
        )

        self.assertEqual(respuesta.status_code, 200, respuesta.data)

        self.articulo.refresh_from_db()
        self.assertFalse(self.articulo.habilitado)
        self.assertEqual(self.articulo.estado_articulo, ESTADO_DESHABILITADO)

        # Comprobar que todos los registros históricos siguen existiendo
        self.assertTrue(AutorArticulo.objects.filter(pk=autor_articulo.pk).exists())
        self.assertTrue(VersionArticulo.objects.filter(pk=version.pk).exists())
        self.assertTrue(AsignacionEvaluador.objects.filter(pk=asignacion.pk).exists())
        self.assertTrue(Evaluacion.objects.filter(pk=evaluacion.pk).exists())
        self.assertTrue(Aval.objects.filter(pk=aval.pk).exists())
        self.assertTrue(DecisionComite.objects.filter(pk=decision.pk).exists())
        self.assertTrue(NotificacionDecision.objects.filter(pk=notificacion.pk).exists())
        self.assertTrue(RecordatorioEvaluador.objects.filter(pk=recordatorio.pk).exists())
        self.assertTrue(EntregaFinalArticulo.objects.filter(pk=entrega.pk).exists())

        # Comprobar que las relaciones siguen apuntando al artículo y sus registros
        self.assertEqual(version.id_articulo, self.articulo)
        self.assertEqual(asignacion.id_articulo, self.articulo)
        self.assertEqual(evaluacion.id_asignacion, asignacion)
        self.assertEqual(aval.id_version, version)
        self.assertEqual(decision.id_articulo, self.articulo)
        self.assertEqual(notificacion.id_decision, decision)
        self.assertEqual(recordatorio.id_asignacion, asignacion)
        self.assertEqual(entrega.id_articulo, self.articulo)

        # El artículo continúa existiendo
        self.assertTrue(Articulo.objects.filter(pk=self.articulo.pk).exists())
