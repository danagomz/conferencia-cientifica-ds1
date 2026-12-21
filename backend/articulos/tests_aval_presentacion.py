from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .aval_presentacion import MENSAJE_SIN_VERSION_CORREGIDA, MENSAJE_YA_AVALADA
from .evaluadores_originales import MENSAJE_NO_ES_EVALUADOR, MENSAJE_SIN_EVALUACION_ORIGINAL
from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .models import AsignacionEvaluador, Aval, DecisionComite, Evaluacion
from .plazo_aval import MENSAJE_NO_INICIADO, MENSAJE_SIN_PLAZO, MENSAJE_VENCIDO
from .tests_consulta import crear_articulo
from .tests_evaluaciones import crear_version
from .version_corregida import MENSAJE_NO_ACEPTADO, MENSAJE_SIN_DECISION


class AvalPresentacionTests(APITestCase):
    """SDGC-241: registrar el aval favorable o desfavorable a la versión corregida."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.decide = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor, estado='ACEPTADO')
        self.v1 = crear_version(self.articulo, self.autor)
        DecisionComite.objects.create(
            id_articulo=self.articulo, id_usuario_decide=self.decide, decision='ACEPTADO',
            fundamentos='Fundamentos.', total_aceptaciones=3, total_rechazos=0,
        )
        self.evaluadores = []
        self.asignaciones = []
        for i in range(3):
            evaluador = usuario_con_rol(f'eva{i}@x.co', 'COMITE')
            self.evaluadores.append(evaluador)
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            self.asignaciones.append(asignacion)
            # Los tres evaluadores originales registraron su evaluación de la versión original.
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.v1, comentarios='c',
                decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            )
        self.v2 = crear_version(self.articulo, self.autor, numero=2)
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.AVALES,
            fecha_inicio=self.ahora - timedelta(days=2), fecha_fin=self.ahora + timedelta(days=5),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/aval/'
        self.client.force_authenticate(self.evaluadores[0])

    def avalar(self, decision='FAVORABLE', **extra):
        return self.client.post(self.url, {'decision_aval': decision, **extra}, format='json')

    # --- Registro --------------------------------------------------------------------------

    def test_registra_un_aval_favorable_a_la_version_corregida(self):
        respuesta = self.avalar('FAVORABLE', comentarios='  Cumple las correcciones.  ')

        self.assertEqual(respuesta.status_code, 201)
        guardado = Aval.objects.get()
        self.assertEqual(guardado.decision_aval, Aval.DECISION_FAVORABLE)
        self.assertEqual(guardado.tipo_aval, Aval.TIPO_PRESENTACION)
        self.assertEqual(guardado.comentarios, 'Cumple las correcciones.')
        self.assertEqual(guardado.id_version, self.v2)
        self.assertEqual(guardado.id_usuario_emite, self.evaluadores[0])
        self.assertEqual(guardado.id_asignacion, self.asignaciones[0])
        self.assertEqual(respuesta.data['aval']['id_version'], self.v2.pk)
        self.assertEqual(respuesta.data['aval']['numero_version'], 2)
        self.assertEqual(respuesta.data['aval']['decision_aval'], 'FAVORABLE')

    def test_registra_un_aval_no_favorable_sin_comentarios(self):
        respuesta = self.avalar('NO_FAVORABLE')
        self.assertEqual(respuesta.status_code, 201)
        guardado = Aval.objects.get()
        self.assertEqual(guardado.decision_aval, Aval.DECISION_NO_FAVORABLE)
        self.assertEqual(guardado.comentarios, '')

    def test_desfavorable_se_acepta_como_no_favorable(self):
        self.assertEqual(self.avalar('desfavorable').status_code, 201)
        self.assertEqual(Aval.objects.get().decision_aval, Aval.DECISION_NO_FAVORABLE)

    def test_el_aval_se_asocia_a_la_ultima_version_corregida(self):
        v3 = crear_version(self.articulo, self.autor, numero=3)
        self.avalar()
        self.assertEqual(Aval.objects.get().id_version, v3)

    def test_rechaza_una_decision_que_no_es_favorable_ni_no_favorable(self):
        respuesta = self.avalar('TAL_VEZ')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('decision_aval', respuesta.data)
        self.assertEqual(Aval.objects.count(), 0)

    def test_rechaza_cuando_no_se_indica_la_decision(self):
        respuesta = self.client.post(self.url, {}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('decision_aval', respuesta.data)

    def test_rechaza_un_segundo_aval_del_mismo_evaluador_a_la_misma_version(self):
        self.avalar('FAVORABLE')
        respuesta = self.avalar('NO_FAVORABLE')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['decision_aval'], [MENSAJE_YA_AVALADA])
        self.assertEqual(Aval.objects.get().decision_aval, 'FAVORABLE')

    def test_cada_evaluador_original_registra_su_propio_aval(self):
        for evaluador in self.evaluadores:
            self.client.force_authenticate(evaluador)
            self.assertEqual(self.avalar().status_code, 201)
        self.assertEqual(Aval.objects.count(), 3)

    def test_un_nuevo_aval_es_posible_para_una_nueva_version_corregida(self):
        self.avalar('NO_FAVORABLE')
        v3 = crear_version(self.articulo, self.autor, numero=3)
        self.assertEqual(self.avalar('FAVORABLE').status_code, 201)
        self.assertEqual(Aval.objects.filter(id_version=v3).count(), 1)

    # --- Quién puede avalar ----------------------------------------------------------------

    def test_rechaza_a_un_usuario_que_no_es_evaluador_del_articulo(self):
        self.client.force_authenticate(usuario_con_rol('otro@x.co', 'COMITE'))
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.data['detail'], MENSAJE_NO_ES_EVALUADOR)
        self.assertEqual(Aval.objects.count(), 0)

    def test_rechaza_a_un_evaluador_asignado_que_no_evaluo_la_version_original(self):
        sin_evaluar = usuario_con_rol('pendiente@x.co', 'COMITE')
        AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=sin_evaluar, id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        self.client.force_authenticate(sin_evaluar)
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.data['detail'], MENSAJE_SIN_EVALUACION_ORIGINAL)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(Aval.objects.count(), 0)

    def test_rechaza_al_autor_y_al_administrador(self):
        for usuario in (self.autor, self.admin):
            self.client.force_authenticate(usuario)
            self.assertIn(self.avalar().status_code, (403, 404))
        self.assertEqual(Aval.objects.count(), 0)

    def test_requiere_autenticacion(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.avalar().status_code, 401)

    def test_articulo_inexistente_responde_404(self):
        respuesta = self.client.post(
            '/api/articulos/99999/aval/', {'decision_aval': 'FAVORABLE'}, format='json'
        )
        self.assertEqual(respuesta.status_code, 404)

    # --- Condiciones del artículo ----------------------------------------------------------

    def test_rechaza_si_el_articulo_no_tiene_decision_del_comite(self):
        DecisionComite.objects.all().delete()
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_SIN_DECISION])

    def test_rechaza_si_el_comite_rechazo_el_articulo(self):
        DecisionComite.objects.update(decision='RECHAZADO')
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_NO_ACEPTADO])

    def test_rechaza_si_aun_no_hay_version_corregida(self):
        self.v2.delete()
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['version'], [MENSAJE_SIN_VERSION_CORREGIDA])
        self.assertEqual(Aval.objects.count(), 0)

    # --- Plazo de avales (SDGC-245) --------------------------------------------------------

    def test_rechaza_si_la_conferencia_no_tiene_plazo_de_avales(self):
        self.plazo.delete()
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['plazo'], [MENSAJE_SIN_PLAZO])
        self.assertEqual(Aval.objects.count(), 0)

    def test_rechaza_si_el_plazo_de_avales_ya_vencio(self):
        self.plazo.fecha_fin = self.ahora - timedelta(minutes=1)
        self.plazo.save()
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['plazo'], [MENSAJE_VENCIDO])
        self.assertEqual(Aval.objects.count(), 0)

    def test_rechaza_si_el_plazo_de_avales_aun_no_comienza(self):
        self.plazo.fecha_inicio = self.ahora + timedelta(days=1)
        self.plazo.save()
        respuesta = self.avalar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['plazo'], [MENSAJE_NO_INICIADO])

    # --- Estado del artículo (SDGC-246) ----------------------------------------------------

    def test_con_dos_avales_favorables_el_articulo_pasa_a_con_aval_para_presentacion(self):
        for evaluador in self.evaluadores[:2]:
            self.client.force_authenticate(evaluador)
            self.assertEqual(self.avalar('FAVORABLE').status_code, 201)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, ESTADO_CON_AVAL_PRESENTACION)

    def test_un_solo_aval_favorable_o_avales_no_favorables_no_cambian_el_estado(self):
        self.avalar('FAVORABLE')
        self.client.force_authenticate(self.evaluadores[1])
        self.avalar('NO_FAVORABLE')
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'ACEPTADO')

    def test_el_tercer_evaluador_puede_avalar_aunque_el_estado_del_articulo_ya_cambio(self):
        for evaluador in self.evaluadores[:2]:
            self.client.force_authenticate(evaluador)
            self.avalar('FAVORABLE')
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, ESTADO_CON_AVAL_PRESENTACION)

        self.client.force_authenticate(self.evaluadores[2])
        self.assertEqual(self.avalar('NO_FAVORABLE').status_code, 201)
        self.assertEqual(Aval.objects.count(), 3)

    # --- Consulta del aval propio ----------------------------------------------------------

    def test_get_devuelve_solo_el_aval_propio_y_el_plazo(self):
        self.avalar('FAVORABLE')
        self.client.force_authenticate(self.evaluadores[1])
        self.avalar('NO_FAVORABLE')

        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['id_version_corregida'], self.v2.pk)
        self.assertTrue(respuesta.data['ya_avalo'])
        self.assertEqual([a['decision_aval'] for a in respuesta.data['avales']], ['NO_FAVORABLE'])
        self.assertTrue(respuesta.data['plazo_aval']['abierto'])

    def test_get_indica_que_aun_no_avalo(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.data['ya_avalo'])
        self.assertEqual(respuesta.data['avales'], [])

    def test_get_sin_plazo_de_avales_devuelve_plazo_nulo(self):
        self.plazo.delete()
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.data['plazo_aval'])

    def test_get_rechaza_a_quien_no_es_evaluador_del_articulo(self):
        self.client.force_authenticate(usuario_con_rol('otro@x.co', 'COMITE'))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_dos_avales_favorables_no_cambian_estado_de_articulo_deshabilitado(self):
        self.articulo.habilitado = False
        self.articulo.estado_articulo = 'DESHABILITADO'
        self.articulo.save(update_fields=['habilitado', 'estado_articulo'])

        for evaluador, asignacion in zip(self.evaluadores[:2], self.asignaciones[:2]):
            Aval.objects.create(
                id_version=self.v2,
                id_usuario_emite=evaluador,
                id_asignacion=asignacion,
                tipo_aval=Aval.TIPO_PRESENTACION,
                decision_aval=Aval.DECISION_FAVORABLE,
                comentarios='Aval favorable.',
            )

        self.articulo.refresh_from_db()

        self.assertFalse(self.articulo.habilitado)
        self.assertEqual(self.articulo.estado_articulo, 'DESHABILITADO')
        self.assertEqual(
            Aval.objects.filter(
                id_version=self.v2,
                tipo_aval=Aval.TIPO_PRESENTACION,
                decision_aval=Aval.DECISION_FAVORABLE,
            ).count(),
            2,
        )
