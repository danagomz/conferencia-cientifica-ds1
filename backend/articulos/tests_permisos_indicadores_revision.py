"""SDGC-374 (HU-029): acceso y servicio de indicadores del proceso de revisión."""
from django.urls import reverse
from rest_framework.test import APITestCase

from usuarios.roles import ADMIN, AUTOR, COMITE
from usuarios.tests_filtros_usuarios import crear

from conferencias.tests_lineas import crear_conferencia, usuario_con_rol
from conferencias.models import LineaTematica

from .models import AsignacionEvaluador, Evaluacion, VersionArticulo
from .tests_consulta import crear_articulo

ASIGNADA = AsignacionEvaluador.ESTADO_ASIGNADA
ACEPTADA = AsignacionEvaluador.ESTADO_ACEPTADA


class RevisionServicioBase(APITestCase):
    def setUp(self):
        self.url = reverse('dashboard-indicadores-revision')
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2027')
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.linea_otra = LineaTematica.objects.create(id_conferencia=self.otra, nombre='Redes')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = crear('admin@x.co', 'Laura', 'Admin', ADMIN)
        self.comite = crear('comite@x.co', 'Carlos', 'Gómez', COMITE)
        self.evaluadores = [usuario_con_rol(f'ev{i}@x.co', 'COMITE') for i in range(1, 5)]
        self.n = 0

    def articulo(self, titulo, conf=None):
        conf = conf or self.conf
        linea = self.linea if conf == self.conf else self.linea_otra
        return crear_articulo(conf, linea, self.autor, titulo, 'EN EVALUACIÓN')

    def asignar(self, articulo, evaluador, estado=ACEPTADA, evaluada=False, decision='ACEPTAR'):
        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
            estado_asignacion=estado,
        )
        if evaluada:
            self.n += 1
            version = VersionArticulo.objects.create(
                id_articulo=articulo, numero_version=self.n, tipo_version='ORIGINAL',
                archivo_pdf_path=f'a/{self.n}.pdf', nombre_archivo='v.pdf', tamano_bytes=1,
                id_usuario_carga=self.autor,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=version, comentarios='privado',
                decision=decision, estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            )
        return asignacion

    def consultar(self, usuario=None, rol_activo=None, **params):
        self.client.force_authenticate(usuario or self.admin)
        extra = {'HTTP_X_ROL_ACTIVO': rol_activo} if rol_activo else {}
        return self.client.get(self.url, params, **extra)

    def datos(self, **params):
        respuesta = self.consultar(**params)
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        return respuesta.data


class PermisosIndicadoresRevisionTests(RevisionServicioBase):
    """CA-220: el usuario no autorizado no accede."""

    def setUp(self):
        super().setUp()
        art = self.articulo('Uno')
        self.asignar(art, self.evaluadores[0], evaluada=True)

    def test_ca215_accede_el_administrador(self):
        self.assertEqual(self.consultar(self.admin).status_code, 200)

    def test_ca215_accede_el_comite(self):
        self.assertEqual(self.consultar(self.comite).status_code, 200)

    def test_ca220_el_autor_no_accede(self):
        respuesta = self.consultar(self.autor)
        self.assertEqual(respuesta.status_code, 403)
        self.assertNotIn('conferencias', respuesta.data)

    def test_ca220_un_evaluador_con_rol_de_autor_no_accede_como_autor(self):
        multi = crear('multi@x.co', 'Mario', 'Multi', COMITE, AUTOR)
        self.assertEqual(self.consultar(multi, AUTOR).status_code, 403)
        self.assertEqual(self.consultar(multi, COMITE).status_code, 200)

    def test_ca220_sin_sesion_no_accede(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_ca220_cuenta_sin_roles_no_accede(self):
        self.assertEqual(self.consultar(crear('sinrol@x.co', 'Luis', 'Solo')).status_code, 403)

    def test_ca220_cuenta_desactivada_no_accede(self):
        self.comite.is_active = False
        self.comite.save()
        self.assertIn(self.consultar(self.comite).status_code, (401, 403))

    def test_ca220_no_se_puede_pedir_un_rol_que_la_cuenta_no_tiene(self):
        self.assertEqual(self.consultar(self.autor, ADMIN).status_code, 403)
        self.assertEqual(self.consultar(self.autor, COMITE).status_code, 403)

    def test_cuenta_con_dos_roles_sin_cabecera_accede(self):
        multi = crear('adminautor@x.co', 'Ana', 'Multi', ADMIN, AUTOR)
        self.assertEqual(self.consultar(multi).status_code, 200)

    def test_solo_acepta_get(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
        self.assertEqual(self.client.put(self.url, {}).status_code, 405)
        self.assertEqual(self.client.delete(self.url).status_code, 405)

    def test_usa_la_clase_de_permiso_compartida_del_dashboard(self):
        from usuarios.permisos_dashboard import PuedeConsultarDashboardAdministrativo

        from .servicio_revision import IndicadoresRevisionDashboardView

        self.assertEqual(
            IndicadoresRevisionDashboardView.permission_classes,
            [PuedeConsultarDashboardAdministrativo],
        )

    def test_los_tres_servicios_del_dashboard_aplican_la_misma_regla(self):
        rutas = [
            self.url,
            reverse('dashboard-indicadores-articulos'),
            reverse('dashboard-indicadores-usuarios'),
        ]
        for usuario, esperado in ((self.admin, 200), (self.comite, 200), (self.autor, 403)):
            self.client.force_authenticate(usuario)
            for ruta in rutas:
                self.assertEqual(self.client.get(ruta).status_code, esperado, (usuario, ruta))


class ContenidoIndicadoresRevisionTests(RevisionServicioBase):
    def setUp(self):
        super().setUp()
        a1, a2 = self.articulo('Uno'), self.articulo('Dos')
        self.asignar(a1, self.evaluadores[0], ACEPTADA, evaluada=True, decision='ACEPTAR')
        self.asignar(a2, self.evaluadores[1], ACEPTADA, evaluada=True, decision='RECHAZAR')
        self.asignar(a2, self.evaluadores[2], ACEPTADA)
        self.asignar(a1, self.evaluadores[3], ASIGNADA)

    def fila(self, **params):
        data = self.datos(**params)
        self.assertEqual(len(data['conferencias']), 1)
        return data['conferencias'][0]

    def test_ca221abc_entrega_pendientes_completadas_y_estado_general(self):
        fila = self.fila(conferencia=self.conf.pk)
        self.assertEqual((fila['asignaciones_total'], fila['completadas'], fila['pendientes']), (4, 2, 2))
        self.assertEqual((fila['pendientes_por_aceptar'], fila['aceptadas_sin_evaluar']), (1, 1))
        self.assertEqual(fila['avance_porcentaje'], 50.0)
        self.assertEqual(fila['estado_avance'], 'EN_CURSO')
        self.assertEqual(fila['decisiones'], {'aceptar': 1, 'rechazar': 1})

    def test_con_conferencia_trae_solo_esa(self):
        data = self.datos(conferencia=self.conf.pk)
        self.assertEqual(data['id_conferencia'], self.conf.pk)
        self.assertEqual([f['id_conferencia'] for f in data['conferencias']], [self.conf.pk])
        self.assertFalse(data['sin_datos'])

    def test_sin_conferencia_trae_todas_incluso_las_vacias(self):
        data = self.datos()
        self.assertIsNone(data['id_conferencia'])
        filas = {f['id_conferencia']: f for f in data['conferencias']}
        self.assertEqual(set(filas), {self.conf.pk, self.otra.pk})
        self.assertEqual(filas[self.otra.pk]['estado_avance'], 'SIN_ASIGNACIONES')
        self.assertFalse(data['sin_datos'])

    def test_ca221_sin_asignaciones_informa_estado_vacio(self):
        data = self.datos(conferencia=self.otra.pk)
        self.assertTrue(data['sin_datos'])
        fila = data['conferencias'][0]
        self.assertEqual((fila['asignaciones_total'], fila['avance_porcentaje']), (0, 0))

    def test_todo_vacio_marca_sin_datos(self):
        Evaluacion.objects.all().delete()
        AsignacionEvaluador.objects.all().delete()
        self.assertTrue(self.datos()['sin_datos'])

    def test_ca219_se_actualiza_con_nuevas_evaluaciones(self):
        self.assertEqual(self.fila(conferencia=self.conf.pk)['avance_porcentaje'], 50.0)
        pendiente = AsignacionEvaluador.objects.get(id_evaluador=self.evaluadores[2])
        self.n += 1
        version = VersionArticulo.objects.create(
            id_articulo=pendiente.id_articulo, numero_version=self.n, tipo_version='ORIGINAL',
            archivo_pdf_path='a/x.pdf', nombre_archivo='v.pdf', tamano_bytes=1, id_usuario_carga=self.autor,
        )
        Evaluacion.objects.create(
            id_asignacion=pendiente, id_version=version, comentarios='ok', decision='ACEPTAR',
            estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
        )
        fila = self.fila(conferencia=self.conf.pk)
        self.assertEqual((fila['completadas'], fila['avance_porcentaje']), (3, 75.0))

    def test_excluye_articulos_deshabilitados(self):
        articulo = self.asignar(self.articulo('Fuera'), self.evaluadores[0], evaluada=True).id_articulo
        articulo.habilitado = False
        articulo.save()
        self.assertEqual(self.fila(conferencia=self.conf.pk)['asignaciones_total'], 4)

    def test_conferencia_inexistente_da_404(self):
        self.assertEqual(self.consultar(conferencia=99999).status_code, 404)

    def test_conferencia_no_numerica_da_400(self):
        respuesta = self.consultar(conferencia='abc')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('conferencia', respuesta.data)

    def test_no_expone_datos_de_evaluadores_ni_de_evaluaciones(self):
        texto = str(self.datos())
        for privado in ('ev1@x.co', 'ev2@x.co', 'privado', 'comentarios', 'id_evaluador', 'Uno', 'Dos'):
            self.assertNotIn(privado, texto)
