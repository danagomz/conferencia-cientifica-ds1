from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .asignaciones_evaluador import MENSAJE_ESTADO_INVALIDO
from .models import AsignacionEvaluador, Evaluacion
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version


class MisAsignacionesTests(APITestCase):
    """SDGC-212: listado de asignaciones del evaluador autenticado."""

    URL = '/api/evaluador/asignaciones/'

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.eva = usuario_con_rol('eva@x.co', 'COMITE')
        self.otro = usuario_con_rol('otro@x.co', 'COMITE')
        ahora = timezone.now()
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=ahora - timedelta(days=1), fecha_fin=ahora + timedelta(days=5),
        )
        self.art1 = crear_articulo(self.conf, self.linea, self.autor, titulo='Uno')
        self.art2 = crear_articulo(self.conf, self.linea, self.autor, titulo='Dos')
        self.v1 = crear_version(self.art1, self.autor)
        self.v2 = crear_version(self.art1, self.autor, numero=2)
        crear_version(self.art2, self.autor)
        self.a1 = self.asignar(self.art1, self.eva, AsignacionEvaluador.ESTADO_ACEPTADA)
        self.a2 = self.asignar(self.art2, self.eva, AsignacionEvaluador.ESTADO_ASIGNADA)
        self.asignar(self.art1, self.otro, AsignacionEvaluador.ESTADO_ACEPTADA)
        self.client.force_authenticate(self.eva)

    def asignar(self, articulo, evaluador, estado):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
            estado_asignacion=estado,
        )

    def evaluar(self, asignacion, version):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=version, comentarios='c', decision='ACEPTAR',
            estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
        )

    def test_lista_solo_las_asignaciones_del_evaluador_autenticado(self):
        cuerpo = self.client.get(self.URL).json()
        self.assertEqual(cuerpo['total'], 2)
        ids = {a['id_asignacion'] for a in cuerpo['asignaciones']}
        self.assertEqual(ids, {self.a1.pk, self.a2.pk})

    def test_cada_asignacion_trae_articulo_version_plazo_y_si_ya_evaluo(self):
        fila = next(
            a for a in self.client.get(self.URL).json()['asignaciones']
            if a['id_asignacion'] == self.a1.pk
        )
        self.assertEqual(fila['estado_asignacion'], 'ACEPTADA')
        self.assertEqual(fila['articulo'], {'id': self.art1.pk, 'titulo': 'Uno'})
        self.assertEqual(fila['version']['id'], self.v2.pk)
        self.assertEqual(fila['version']['numero_version'], 2)
        self.assertTrue(fila['plazo_evaluacion']['abierto'])
        self.assertIn('fecha_fin', fila['plazo_evaluacion'])
        self.assertFalse(fila['ya_evaluo'])
        self.assertNotIn('archivo_pdf_path', str(fila))

    def test_ya_evaluo_es_true_solo_si_evaluo_la_version_a_evaluar(self):
        self.evaluar(self.a1, self.v1)  # versión anterior: no cuenta
        fila = next(a for a in self.client.get(self.URL).json()['asignaciones']
                    if a['id_asignacion'] == self.a1.pk)
        self.assertFalse(fila['ya_evaluo'])
        self.evaluar(self.a1, self.v2)
        fila = next(a for a in self.client.get(self.URL).json()['asignaciones']
                    if a['id_asignacion'] == self.a1.pk)
        self.assertTrue(fila['ya_evaluo'])

    def test_no_incluye_evaluaciones_de_otros_jurados(self):
        otra = AsignacionEvaluador.objects.get(id_articulo=self.art1, id_evaluador=self.otro)
        self.evaluar(otra, self.v2)
        cuerpo = self.client.get(self.URL).json()
        self.assertNotIn('evaluaciones', str(cuerpo))
        fila = next(a for a in cuerpo['asignaciones'] if a['id_asignacion'] == self.a1.pk)
        self.assertFalse(fila['ya_evaluo'])

    def test_filtra_por_estado(self):
        aceptadas = self.client.get(self.URL, {'estado': 'ACEPTADA'}).json()
        self.assertEqual([a['id_asignacion'] for a in aceptadas['asignaciones']], [self.a1.pk])
        asignadas = self.client.get(self.URL, {'estado': 'asignada'}).json()
        self.assertEqual([a['id_asignacion'] for a in asignadas['asignaciones']], [self.a2.pk])

    def test_estado_invalido_responde_400(self):
        respuesta = self.client.get(self.URL, {'estado': 'OTRO'})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['estado'], [MENSAJE_ESTADO_INVALIDO])

    def test_sin_plazo_configurado_devuelve_plazo_nulo(self):
        Plazo.objects.all().delete()
        fila = self.client.get(self.URL).json()['asignaciones'][0]
        self.assertIsNone(fila['plazo_evaluacion'])

    def test_no_lista_articulos_deshabilitados(self):
        self.art2.habilitado = False
        self.art2.save()
        self.assertEqual(self.client.get(self.URL).json()['total'], 1)

    def test_usuario_sin_asignaciones_recibe_lista_vacia(self):
        self.client.force_authenticate(self.autor)
        cuerpo = self.client.get(self.URL).json()
        self.assertEqual(cuerpo, {'total': 0, 'asignaciones': []})

    def test_exige_sesion_iniciada(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.URL).status_code, 401)
