from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .evaluaciones import (
    cumple_mayoria_aceptacion,
    cumple_mayoria_rechazo,
    MENSAJE_NO_ACEPTADA,
    MENSAJE_SIN_ACCESO_EVALUACIONES,
    MENSAJE_NO_ASIGNADO,
    MENSAJE_SIN_VERSION,
    MENSAJE_VERSION_INVALIDA,
    MENSAJE_YA_EVALUADA,
)
from .models import AsignacionEvaluador, Evaluacion, VersionArticulo
from .plazo_evaluacion import MENSAJE_VENCIDO
from .tests_consulta import crear_articulo


def crear_version(articulo, usuario, numero=1):
    return VersionArticulo.objects.create(
        id_articulo=articulo, numero_version=numero,
        tipo_version='ORIGINAL' if numero == 1 else 'CORREGIDA',
        archivo_pdf_path=f'a/{articulo.pk}/v{numero}.pdf', nombre_archivo=f'v{numero}.pdf',
        tamano_bytes=1000, id_usuario_carga=usuario,
    )


def datos(**cambios):
    base = {
        'comentarios': 'Buen trabajo, falta profundizar en la metodología.',
        'decision': 'ACEPTAR',
        'calificaciones_por_dimension': [
            {'dimension': 'Originalidad', 'calificacion': 4},
            {'dimension': 'Claridad', 'calificacion': 3, 'comentario': 'Mejorar la redacción'},
        ],
    }
    base.update(cambios)
    return base


class RegistrarEvaluacionTests(APITestCase):
    """SDGC-214 y SDGC-226: consulta de evaluaciones propias y del artículo."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.otro = usuario_con_rol('otro@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor)
        self.v1 = crear_version(self.articulo, self.autor)
        self.asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.otro,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        ahora = timezone.now()
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=ahora - timedelta(days=2), fecha_fin=ahora + timedelta(days=5),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/evaluaciones/'
        self.client.force_authenticate(self.evaluador)

    def poner_plazo_vencido(self):
        ahora = timezone.now()
        Plazo.objects.filter(id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION).update(
            fecha_inicio=ahora - timedelta(days=10), fecha_fin=ahora - timedelta(days=1),
        )

    def registrar(self, **cambios):
        return self.client.post(self.url, datos(**cambios), format='json')

    def test_registra_la_evaluacion_y_queda_asociada_al_articulo_y_la_version(self):
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 201)
        evaluacion = Evaluacion.objects.get()
        self.assertEqual(evaluacion.id_asignacion, self.asignacion)
        self.assertEqual(evaluacion.id_version, self.v1)
        self.assertEqual(evaluacion.decision, 'ACEPTAR')
        self.assertEqual(evaluacion.estado_evaluacion, 'REGISTRADA')
        self.assertEqual(len(evaluacion.calificaciones_por_dimension), 2)
        self.assertEqual(respuesta.json()['evaluacion']['id_evaluacion'], evaluacion.pk)
        self.assertEqual(respuesta.json()['mensaje'], 'Evaluación registrada correctamente.')

    def test_usa_la_version_mas_reciente_si_no_se_indica(self):
        v2 = crear_version(self.articulo, self.autor, numero=2)
        self.registrar()
        self.assertEqual(Evaluacion.objects.get().id_version, v2)

    def test_permite_indicar_la_version_a_evaluar(self):
        crear_version(self.articulo, self.autor, numero=2)
        self.registrar(id_version=self.v1.pk)
        self.assertEqual(Evaluacion.objects.get().id_version, self.v1)

    def test_rechaza_una_version_de_otro_articulo(self):
        linea = LineaTematica.objects.get(nombre='IA')
        otro_articulo = crear_articulo(self.conf, linea, self.autor, titulo='Otro')
        ajena = crear_version(otro_articulo, self.autor)
        respuesta = self.registrar(id_version=ajena.pk)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['id_version'], [MENSAJE_VERSION_INVALIDA])

    def test_rechaza_si_el_articulo_no_tiene_versiones(self):
        VersionArticulo.objects.all().delete()
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['id_version'], [MENSAJE_SIN_VERSION])

    def test_acepta_la_decision_rechazar(self):
        self.assertEqual(self.registrar(decision='RECHAZAR').status_code, 201)
        self.assertEqual(Evaluacion.objects.get().decision, 'RECHAZAR')

    def test_rechaza_una_decision_que_no_es_aceptar_ni_rechazar(self):
        respuesta = self.registrar(decision='TAL_VEZ')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('decision', respuesta.json())

    def test_exige_decision_comentarios_y_calificaciones(self):
        for campo in ('decision', 'comentarios', 'calificaciones_por_dimension'):
            cuerpo = datos()
            del cuerpo[campo]
            respuesta = self.client.post(self.url, cuerpo, format='json')
            self.assertEqual(respuesta.status_code, 400, campo)
            self.assertIn(campo, respuesta.json())
        self.assertEqual(Evaluacion.objects.count(), 0)

    def test_rechaza_comentarios_vacios_o_solo_espacios(self):
        respuesta = self.registrar(comentarios='   ')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('comentarios', respuesta.json())

    def test_rechaza_una_lista_de_calificaciones_vacia(self):
        respuesta = self.registrar(calificaciones_por_dimension=[])
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('calificaciones_por_dimension', respuesta.json())

    def test_rechaza_calificaciones_fuera_de_la_escala(self):
        for valor in (0, 6, -1):
            respuesta = self.registrar(
                calificaciones_por_dimension=[{'dimension': 'Originalidad', 'calificacion': valor}]
            )
            self.assertEqual(respuesta.status_code, 400, valor)

    def test_rechaza_dimensiones_repetidas(self):
        respuesta = self.registrar(calificaciones_por_dimension=[
            {'dimension': 'Originalidad', 'calificacion': 4},
            {'dimension': ' originalidad ', 'calificacion': 2},
        ])
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('calificaciones_por_dimension', respuesta.json())

    def test_no_permite_evaluar_dos_veces_la_misma_version(self):
        self.assertEqual(self.registrar().status_code, 201)
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['id_version'], [MENSAJE_YA_EVALUADA])
        self.assertEqual(Evaluacion.objects.count(), 1)

    def test_permite_evaluar_una_version_nueva_despues(self):
        self.registrar()
        v2 = crear_version(self.articulo, self.autor, numero=2)
        self.assertEqual(self.registrar().status_code, 201)
        self.assertEqual(Evaluacion.objects.filter(id_version=v2).count(), 1)

    def test_rechaza_a_quien_no_esta_asignado_al_articulo(self):
        self.client.force_authenticate(self.otro)
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_NO_ASIGNADO)
        self.assertEqual(Evaluacion.objects.count(), 0)

    def test_rechaza_al_autor_del_articulo(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.registrar().status_code, 403)

    def test_exige_sesion_iniciada(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.registrar().status_code, 401)

    def test_rechaza_fuera_del_plazo_de_evaluacion(self):
        self.poner_plazo_vencido()
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()['plazo'], [MENSAJE_VENCIDO])
        self.assertEqual(Evaluacion.objects.count(), 0)

    def test_articulo_inexistente_responde_404(self):
        respuesta = self.client.post('/api/articulos/99999/evaluaciones/', datos(), format='json')
        self.assertEqual(respuesta.status_code, 404)


class ConsultarEvaluacionTests(APITestCase):
    """SDGC-214: el evaluador consulta las evaluaciones que él registró."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.eva1 = usuario_con_rol('eva1@x.co', 'COMITE')
        self.eva2 = usuario_con_rol('eva2@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor)
        self.version = crear_version(self.articulo, self.autor)
        self.a1 = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.eva1, id_usuario_asigna=self.eva2,
        )
        self.a2 = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.eva2, id_usuario_asigna=self.eva1,
        )
        ahora = timezone.now()
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=ahora - timedelta(days=1), fecha_fin=ahora + timedelta(days=5),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/evaluaciones/'

    def evaluar(self, asignacion, decision):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=self.version, comentarios='c',
            decision=decision, estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
        )


    def test_sin_evaluacion_propia_no_puede_consultar_evaluaciones_de_otros(self):
        # El segundo evaluador ya registró su evaluación.
        self.evaluar(self.a2, 'RECHAZAR')

        # El primero todavía no ha registrado la suya.
        self.client.force_authenticate(self.eva1)
        respuesta = self.client.get(self.url)
        cuerpo = respuesta.json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(cuerpo['total'], 0)
        self.assertEqual(cuerpo['evaluaciones'], [])
        self.assertTrue(cuerpo['plazo_evaluacion_abierto'])



    def test_despues_de_evaluar_consulta_todas_las_evaluaciones_sin_identificar_a_otros_jurados(self):
        propia = self.evaluar(self.a1, 'ACEPTAR')
        ajena = self.evaluar(self.a2, 'RECHAZAR')

        self.client.force_authenticate(self.eva1)
        respuesta = self.client.get(self.url)
        cuerpo = respuesta.json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(cuerpo['total'], 2)

        ids = {evaluacion['id_evaluacion'] for evaluacion in cuerpo['evaluaciones']}
        self.assertEqual(ids, {propia.id_evaluacion, ajena.id_evaluacion})

        evaluacion_propia = next(
            e for e in cuerpo['evaluaciones']
            if e['id_evaluacion'] == propia.id_evaluacion
        )
        evaluacion_ajena = next(
            e for e in cuerpo['evaluaciones']
            if e['id_evaluacion'] == ajena.id_evaluacion
        )

        self.assertEqual(evaluacion_propia['decision'], 'ACEPTAR')
        self.assertEqual(evaluacion_ajena['decision'], 'RECHAZAR')
        self.assertIn('id_asignacion', evaluacion_propia)
        self.assertNotIn('id_asignacion', evaluacion_ajena)


    def test_indica_si_el_plazo_ya_cerro(self):
        ahora = timezone.now()
        Plazo.objects.filter(id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION).update(
            fecha_inicio=ahora - timedelta(days=9), fecha_fin=ahora - timedelta(days=1),
        )
        self.client.force_authenticate(self.eva1)
        self.assertFalse(self.client.get(self.url).json()['plazo_evaluacion_abierto'])

    def test_exige_sesion_iniciada(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)


class AceptarEvaluacionTests(APITestCase):
    """SDGC-222: solo evalúa el evaluador asignado que aceptó evaluar el artículo."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.evaluador = usuario_con_rol('eva@x.co', 'COMITE')
        self.otro = usuario_con_rol('otro@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor)
        crear_version(self.articulo, self.autor)
        self.asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.evaluador, id_usuario_asigna=self.otro,
        )
        ahora = timezone.now()
        Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.EVALUACION,
            fecha_inicio=ahora - timedelta(days=2), fecha_fin=ahora + timedelta(days=5),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/evaluaciones/'
        self.url_aceptar = self.url + 'aceptar/'
        self.client.force_authenticate(self.evaluador)

    def test_asignado_que_no_ha_aceptado_no_puede_registrar(self):
        respuesta = self.client.post(self.url, datos(), format='json')
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_NO_ACEPTADA)
        self.assertEqual(Evaluacion.objects.count(), 0)

    def test_despues_de_aceptar_puede_registrar(self):
        self.assertEqual(self.client.post(self.url_aceptar).status_code, 200)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado_asignacion, AsignacionEvaluador.ESTADO_ACEPTADA)
        self.assertEqual(self.client.post(self.url, datos(), format='json').status_code, 201)

    def test_aceptar_dos_veces_no_falla(self):
        self.client.post(self.url_aceptar)
        self.assertEqual(self.client.post(self.url_aceptar).status_code, 200)

    def test_no_asignado_no_puede_aceptar_ni_evaluar(self):
        self.client.force_authenticate(self.otro)
        self.assertEqual(self.client.post(self.url_aceptar).status_code, 403)
        respuesta = self.client.post(self.url, datos(), format='json')
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_NO_ASIGNADO)

    def test_autor_no_puede_aceptar(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.post(self.url_aceptar).status_code, 403)

    def test_aceptar_exige_sesion_y_articulo_existente(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url_aceptar).status_code, 401)
        self.client.force_authenticate(self.evaluador)
        self.assertEqual(self.client.post('/api/articulos/99999/evaluaciones/aceptar/').status_code, 404)


class AccesoEvaluacionesPorRolTests(APITestCase):
    """SDGC-229: acceso a las evaluaciones según el rol; el autor no ve a los jurados."""

    def setUp(self):
        self.conf = crear_conferencia()
        linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.otro_autor = usuario_con_rol('otroautor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.eva = usuario_con_rol('eva@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, linea, self.autor)
        self.version = crear_version(self.articulo, self.autor)
        self.asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=self.eva, id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        Evaluacion.objects.create(
            id_asignacion=self.asignacion, id_version=self.version, comentarios='c',
            decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[{'dimension': 'Claridad', 'calificacion': 4}],
        )
        self.url = f'/api/articulos/{self.articulo.pk}/evaluaciones/'

    def crear_evaluacion_adicional(self, decision):
        otro_evaluador = usuario_con_rol('eva2@x.co', 'COMITE')
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=otro_evaluador,
            id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        return Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=self.version,
            comentarios='Evaluación adicional',
            decision=decision,
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[],
        )

    def test_comite_consulta_el_conteo_de_decisiones(self):
        self.crear_evaluacion_adicional('RECHAZAR')

        self.client.force_authenticate(self.comite)
        cuerpo = self.client.get(self.url).json()

        self.assertEqual(cuerpo['conteo_decisiones'], {
            'aceptar': 1,
            'rechazar': 1,
        })

    def test_autor_consulta_el_conteo_sin_identificar_a_los_jurados(self):
        self.crear_evaluacion_adicional('RECHAZAR')

        self.client.force_authenticate(self.autor)
        cuerpo = self.client.get(self.url).json()

        self.assertEqual(cuerpo['conteo_decisiones'], {
            'aceptar': 1,
            'rechazar': 1,
        })

    def test_administrador_ve_todas_las_evaluaciones_identificando_la_asignacion(self):
        self.client.force_authenticate(self.admin)
        cuerpo = self.client.get(self.url).json()
        self.assertEqual(cuerpo['total'], 1)
        self.assertEqual(cuerpo['evaluaciones'][0]['id_asignacion'], self.asignacion.pk)

    def test_comite_no_asignado_ve_todas_las_evaluaciones(self):
        self.client.force_authenticate(self.comite)
        cuerpo = self.client.get(self.url).json()
        self.assertEqual(cuerpo['total'], 1)
        self.assertEqual(cuerpo['evaluaciones'][0]['decision'], 'ACEPTAR')

    def test_autor_del_articulo_ve_las_evaluaciones_sin_identificar_al_jurado(self):
        self.client.force_authenticate(self.autor)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['total'], 1)
        evaluacion = cuerpo['evaluaciones'][0]
        self.assertEqual(evaluacion['decision'], 'ACEPTAR')
        self.assertNotIn('id_asignacion', evaluacion)
        self.assertNotIn(self.eva.email, str(cuerpo))

    def test_autor_de_otro_articulo_no_puede_consultar(self):
        self.client.force_authenticate(self.otro_autor)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['detail'], MENSAJE_SIN_ACCESO_EVALUACIONES)

    def test_evaluador_asignado_conserva_la_regla_de_evaluar_primero(self):
        otra = usuario_con_rol('eva2@x.co', 'COMITE')
        AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=otra, id_usuario_asigna=self.admin,
        )
        self.client.force_authenticate(otra)
        self.assertEqual(self.client.get(self.url).json()['total'], 0)

    def test_articulo_inexistente_o_sin_sesion(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/articulos/99999/evaluaciones/').status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_solo_el_evaluador_asignado_puede_registrar(self):
        for usuario in (self.admin, self.comite, self.autor):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.client.post(self.url, datos(), format='json').status_code, 403)

    def test_una_aceptacion_no_cumple_mayoria(self):
        self.assertFalse(cumple_mayoria_aceptacion(self.articulo))

    def test_dos_aceptaciones_cumplen_mayoria(self):
        self.crear_evaluacion_adicional('ACEPTAR')

        self.assertTrue(cumple_mayoria_aceptacion(self.articulo))

    def test_tres_aceptaciones_cumplen_mayoria(self):
        self.crear_evaluacion_adicional('ACEPTAR')

        otro_evaluador = usuario_con_rol('eva3@x.co', 'COMITE')
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=otro_evaluador,
            id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=self.version,
            comentarios='Evaluación adicional',
            decision='ACEPTAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[],
        )

        self.assertTrue(cumple_mayoria_aceptacion(self.articulo))

    def test_aceptaciones_de_version_corregida_no_cuentan(self):
        version_corregida = crear_version(
            self.articulo, self.autor, numero=2
        )

        for correo in ('eva2@x.co', 'eva3@x.co'):
            evaluador = usuario_con_rol(correo, 'COMITE')
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo,
                id_evaluador=evaluador,
                id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion,
                id_version=version_corregida,
                comentarios='Evaluación de versión corregida',
                decision='ACEPTAR',
                estado_evaluacion='REGISTRADA',
                tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[],
            )

        self.assertFalse(cumple_mayoria_aceptacion(self.articulo))

    def test_un_rechazo_no_cumple_mayoria(self):
        self.crear_evaluacion_adicional('RECHAZAR')

        self.assertFalse(cumple_mayoria_rechazo(self.articulo))

    def test_dos_rechazos_cumplen_mayoria(self):
        self.crear_evaluacion_adicional('RECHAZAR')

        otro_evaluador = usuario_con_rol('eva3@x.co', 'COMITE')
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=otro_evaluador,
            id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=self.version,
            comentarios='Evaluación adicional',
            decision='RECHAZAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[],
        )

        self.assertTrue(cumple_mayoria_rechazo(self.articulo))

    def test_tres_rechazos_cumplen_mayoria(self):
        Evaluacion.objects.filter(id_asignacion=self.asignacion).update(
            decision='RECHAZAR'
        )
        self.crear_evaluacion_adicional('RECHAZAR')

        otro_evaluador = usuario_con_rol('eva3@x.co', 'COMITE')
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=otro_evaluador,
            id_usuario_asigna=self.admin,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=self.version,
            comentarios='Evaluación adicional',
            decision='RECHAZAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[],
        )

        self.assertTrue(cumple_mayoria_rechazo(self.articulo))

    def test_rechazos_de_version_corregida_no_cuentan(self):
        version_corregida = crear_version(
            self.articulo, self.autor, numero=2
        )

        for correo in ('eva2@x.co', 'eva3@x.co'):
            evaluador = usuario_con_rol(correo, 'COMITE')
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo,
                id_evaluador=evaluador,
                id_usuario_asigna=self.admin,
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion,
                id_version=version_corregida,
                comentarios='Evaluación de versión corregida',
                decision='RECHAZAR',
                estado_evaluacion='REGISTRADA',
                tipo_evaluacion='INDIVIDUAL',
                calificaciones_por_dimension=[],
            )

        self.assertFalse(cumple_mayoria_rechazo(self.articulo))
