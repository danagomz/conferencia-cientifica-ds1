from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .decision_comite import (
    MENSAJE_DECISION_NO_COINCIDE,
    MENSAJE_EVALUACIONES_PENDIENTES,
    MENSAJE_SIN_DECISION,
    MENSAJE_SIN_MAYORIA,
    MENSAJE_SOLO_COMITE,
    MENSAJE_YA_DECIDIDO,
)
from .models import AsignacionEvaluador, DecisionComite, Evaluacion
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class DecisionComiteTests(APITestCase):
    """SDGC-221: registrar la decisión del comité y actualizar el estado del artículo."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor, estado='EN_REVISION')
        self.version = crear_version(self.articulo, self.autor)
        self.evaluadores = [usuario_con_rol(f'eva{i}@x.co', 'COMITE') for i in range(3)]
        self.asignaciones = [
            AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=e, id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            for e in self.evaluadores
        ]
        self.url = f'/api/articulos/{self.articulo.pk}/decision-comite/'
        self.client.force_authenticate(self.comite)

    def evaluar(self, *decisiones):
        for asignacion, decision in zip(self.asignaciones, decisiones):
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.version, comentarios='c',
                decision=decision, estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
            )

    def decidir(self, decision='ACEPTADO', fundamentos='La mayoría lo aprobó.'):
        return self.client.post(
            self.url, {'decision': decision, 'fundamentos': fundamentos}, format='json'
        )

    def test_registra_la_aceptacion_con_mayoria_de_dos_de_tres(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'RECHAZAR')
        respuesta = self.decidir('ACEPTADO')
        self.assertEqual(respuesta.status_code, 201)
        decision = DecisionComite.objects.get()
        self.assertEqual(decision.id_articulo, self.articulo)
        self.assertEqual(decision.id_usuario_decide, self.comite)
        self.assertEqual(decision.decision, 'ACEPTADO')
        self.assertEqual(decision.fundamentos, 'La mayoría lo aprobó.')
        self.assertEqual((decision.total_aceptaciones, decision.total_rechazos), (2, 1))
        self.assertEqual(respuesta.json()['decision']['decision'], 'ACEPTADO')

    def test_actualiza_el_estado_del_articulo_a_aceptado(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'ACEPTAR')
        self.decidir('ACEPTADO')
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'ACEPTADO')

    def test_con_mayoria_de_rechazo_el_articulo_queda_rechazado(self):
        self.evaluar('RECHAZAR', 'RECHAZAR', 'ACEPTAR')
        self.assertEqual(self.decidir('RECHAZADO').status_code, 201)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'RECHAZADO')

    def test_la_decision_debe_coincidir_con_la_mayoria(self):
        self.evaluar('RECHAZAR', 'RECHAZAR', 'ACEPTAR')
        respuesta = self.decidir('ACEPTADO')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(
            respuesta.json()['decision'],
            [MENSAJE_DECISION_NO_COINCIDE.format(mayoria='RECHAZADO')],
        )
        self.assertEqual(DecisionComite.objects.count(), 0)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'EN_REVISION')


    def test_no_se_puede_decidir_si_falta_una_de_las_tres_evaluaciones(self):
        self.evaluar('ACEPTAR', 'ACEPTAR')

        respuesta = self.decidir('ACEPTADO')

        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(
            respuesta.json()['decision'],
            [MENSAJE_EVALUACIONES_PENDIENTES],
        )
        self.assertEqual(DecisionComite.objects.count(), 0)

        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'EN_REVISION')

    def test_exige_decision_valida_y_fundamentos(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'ACEPTAR')
        self.assertIn('decision', self.decidir('TAL_VEZ').json())
        for fundamentos in ('', '   '):
            respuesta = self.decidir('ACEPTADO', fundamentos)
            self.assertEqual(respuesta.status_code, 400)
            self.assertIn('fundamentos', respuesta.json())
        respuesta = self.client.post(self.url, {}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(DecisionComite.objects.count(), 0)

    def test_no_se_puede_decidir_dos_veces(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'ACEPTAR')
        self.decidir('ACEPTADO')
        respuesta = self.decidir('ACEPTADO')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['decision'], [MENSAJE_YA_DECIDIDO])
        self.assertEqual(DecisionComite.objects.count(), 1)

    def test_el_comite_consulta_la_decision_y_sus_fundamentos(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'RECHAZAR')
        self.decidir('ACEPTADO', 'Cumple los criterios.')
        cuerpo = self.client.get(self.url).json()
        self.assertEqual(cuerpo['decision'], 'ACEPTADO')
        self.assertEqual(cuerpo['fundamentos'], 'Cumple los criterios.')
        self.assertEqual(cuerpo['total_aceptaciones'], 2)
        self.assertEqual(cuerpo['total_rechazos'], 1)

    def test_consultar_sin_decision_responde_404(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_SIN_DECISION)

    def test_solo_el_comite_puede_registrar_o_consultar(self):
        self.evaluar('ACEPTAR', 'ACEPTAR', 'ACEPTAR')
        for usuario in (self.autor, self.admin):
            self.client.force_authenticate(usuario)
            for respuesta in (self.decidir('ACEPTADO'), self.client.get(self.url)):
                self.assertEqual(respuesta.status_code, 403)
                self.assertEqual(respuesta.json()['detail'], MENSAJE_SOLO_COMITE)
        self.assertEqual(DecisionComite.objects.count(), 0)

    def test_exige_sesion_iniciada(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.decidir().status_code, 401)

    def test_articulo_inexistente_o_deshabilitado_responde_404(self):
        self.assertEqual(
            self.client.post('/api/articulos/99999/decision-comite/', {}, format='json').status_code,
            404,
        )
        self.articulo.habilitado = False
        self.articulo.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)
