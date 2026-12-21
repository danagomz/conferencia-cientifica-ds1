from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import AsignacionEvaluador, DecisionComite, Evaluacion
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version
from .version_corregida import (
    MENSAJE_NO_ACEPTADO,
    MENSAJE_SIN_DECISION,
    articulo_aceptado,
    validar_articulo_aceptado,
)


class ValidarArticuloAceptadoTests(APITestCase):
    """SDGC-233: solo un artículo ACEPTADO por decisión registrada del comité entrega correcciones."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor, estado='EN_REVISION')
        self.version = crear_version(self.articulo, self.autor)

    def registrar_decision(self, decision, estado_articulo=None):
        DecisionComite.objects.create(
            id_articulo=self.articulo, id_usuario_decide=self.comite, decision=decision,
            fundamentos='Fundamentos.', total_aceptaciones=2, total_rechazos=1,
        )
        self.articulo.estado_articulo = estado_articulo or decision
        self.articulo.save()

    def assert_rechaza(self, mensaje):
        with self.assertRaises(ValidationError) as contexto:
            validar_articulo_aceptado(self.articulo)
        self.assertEqual(contexto.exception.detail['articulo'], [mensaje])
        self.assertFalse(articulo_aceptado(self.articulo))

    def test_acepta_un_articulo_con_decision_aceptado_registrada(self):
        self.registrar_decision('ACEPTADO')
        validar_articulo_aceptado(self.articulo)
        self.assertTrue(articulo_aceptado(self.articulo))

    def test_rechaza_un_articulo_sin_decision_registrada(self):
        self.assert_rechaza(MENSAJE_SIN_DECISION)

    def test_rechaza_un_articulo_en_estado_aceptado_sin_decision_registrada(self):
        # El estado solo no basta: tiene que existir la decisión del comité.
        self.articulo.estado_articulo = 'ACEPTADO'
        self.articulo.save()
        self.assert_rechaza(MENSAJE_SIN_DECISION)

    def test_rechaza_un_articulo_rechazado_por_el_comite(self):
        self.registrar_decision('RECHAZADO')
        self.assert_rechaza(MENSAJE_NO_ACEPTADO)

    def test_rechaza_si_el_estado_no_coincide_con_la_decision_aceptado(self):
        self.registrar_decision('ACEPTADO', estado_articulo='EN_REVISION')
        self.assert_rechaza(MENSAJE_NO_ACEPTADO)

    def test_solo_cuenta_la_decision_del_articulo_indicado(self):
        linea = LineaTematica.objects.get(nombre='IA')
        otro = crear_articulo(self.conf, linea, self.autor, titulo='Otro', estado='ACEPTADO')
        DecisionComite.objects.create(
            id_articulo=otro, id_usuario_decide=self.comite, decision='ACEPTADO',
            fundamentos='x', total_aceptaciones=3, total_rechazos=0,
        )
        self.assert_rechaza(MENSAJE_SIN_DECISION)

    def test_un_articulo_aceptado_desde_el_endpoint_del_comite_queda_habilitado(self):
        # Flujo completo de la HU-017: tres evaluaciones, decisión del comité y luego validación.
        for i in range(3):
            evaluador = usuario_con_rol(f'eva{i}@x.co', 'COMITE')
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.version, comentarios='c',
                decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
            )
        self.assertFalse(articulo_aceptado(self.articulo))

        self.client.force_authenticate(self.comite)
        respuesta = self.client.post(
            f'/api/articulos/{self.articulo.pk}/decision-comite/',
            {'decision': 'ACEPTADO', 'fundamentos': 'Cumple los criterios.'}, format='json',
        )
        self.assertEqual(respuesta.status_code, 201)
        self.articulo.refresh_from_db()
        self.assertTrue(articulo_aceptado(self.articulo))
