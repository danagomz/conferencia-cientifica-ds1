"""SDGC-367 (HU-029): consultas de asignaciones y evaluaciones, pendientes y completadas."""
from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .consultas_revision import (
    asignaciones_completadas,
    asignaciones_de_revision,
    asignaciones_pendientes,
    conteos_revision_por_conferencia,
)
from .models import AsignacionEvaluador, Evaluacion, VersionArticulo
from .tests_consulta import crear_articulo

ASIGNADA = AsignacionEvaluador.ESTADO_ASIGNADA
ACEPTADA = AsignacionEvaluador.ESTADO_ACEPTADA


class RevisionBase(TestCase):
    def setUp(self):
        self.conf = crear_conferencia()
        self.otra = crear_conferencia('Congreso B', '2027')
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.linea_otra = LineaTematica.objects.create(id_conferencia=self.otra, nombre='Redes')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin@x.co', 'ADMIN')
        self.evaluadores = [usuario_con_rol(f'ev{i}@x.co', 'COMITE') for i in range(1, 6)]
        self.numero = 0

    def articulo(self, titulo='Art', conf=None, habilitado=True):
        conf = conf or self.conf
        linea = self.linea if conf == self.conf else self.linea_otra
        return crear_articulo(conf, linea, self.autor, titulo, 'EN EVALUACIÓN', habilitado=habilitado)

    def asignar(self, articulo, evaluador, estado=ACEPTADA):
        return AsignacionEvaluador.objects.create(
            id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=self.admin,
            estado_asignacion=estado,
        )

    def version(self, articulo, tipo='ORIGINAL'):
        self.numero += 1
        return VersionArticulo.objects.create(
            id_articulo=articulo, numero_version=self.numero, tipo_version=tipo,
            archivo_pdf_path=f'a/{articulo.pk}/{self.numero}.pdf', nombre_archivo='v.pdf',
            tamano_bytes=10, id_usuario_carga=self.autor,
        )

    def evaluar(self, asignacion, decision='ACEPTAR', tipo_version='ORIGINAL', estado='REGISTRADA'):
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=self.version(asignacion.id_articulo, tipo_version),
            comentarios='ok', decision=decision, estado_evaluacion=estado, tipo_evaluacion='INDIVIDUAL',
        )

    def fila(self, conf=None):
        conf = conf or self.conf
        filas = conteos_revision_por_conferencia(conf.pk)
        self.assertEqual(len(filas), 1)
        return filas[0]


class PendientesYCompletadasTests(RevisionBase):
    def setUp(self):
        super().setUp()
        self.art1 = self.articulo('Uno')
        self.art2 = self.articulo('Dos')
        self.por_aceptar = self.asignar(self.art1, self.evaluadores[0], ASIGNADA)
        self.sin_evaluar = self.asignar(self.art1, self.evaluadores[1], ACEPTADA)
        self.completa = self.asignar(self.art2, self.evaluadores[2], ACEPTADA)
        self.evaluar(self.completa, 'ACEPTAR')

    def test_ca221a_pendientes_son_las_asignaciones_sin_evaluacion_registrada(self):
        pendientes = {a.pk for a in asignaciones_pendientes(self.conf.pk)}
        self.assertEqual(pendientes, {self.por_aceptar.pk, self.sin_evaluar.pk})

    def test_ca221b_completadas_son_las_que_tienen_evaluacion_registrada(self):
        self.assertEqual({a.pk for a in asignaciones_completadas(self.conf.pk)}, {self.completa.pk})

    def test_pendientes_y_completadas_son_una_particion_de_las_asignaciones(self):
        todas = {a.pk for a in asignaciones_de_revision(self.conf.pk)}
        pendientes = {a.pk for a in asignaciones_pendientes(self.conf.pk)}
        completadas = {a.pk for a in asignaciones_completadas(self.conf.pk)}
        self.assertEqual(pendientes | completadas, todas)
        self.assertEqual(pendientes & completadas, set())

    def test_conteos_de_la_conferencia(self):
        fila = self.fila()
        self.assertEqual(fila['asignaciones_total'], 3)
        self.assertEqual(fila['pendientes_por_aceptar'], 1)
        self.assertEqual(fila['aceptadas_sin_evaluar'], 1)
        self.assertEqual(fila['completadas'], 1)
        self.assertEqual(fila['evaluaciones_registradas'], 1)
        self.assertEqual(fila['articulos_con_asignaciones'], 2)

    def test_total_es_pendientes_mas_completadas(self):
        fila = self.fila()
        pendientes = fila['pendientes_por_aceptar'] + fila['aceptadas_sin_evaluar']
        self.assertEqual(fila['asignaciones_total'], pendientes + fila['completadas'])

    def test_los_conteos_coinciden_con_las_consultas_de_detalle(self):
        fila = self.fila()
        self.assertEqual(fila['completadas'], asignaciones_completadas(self.conf.pk).count())
        self.assertEqual(
            fila['pendientes_por_aceptar'] + fila['aceptadas_sin_evaluar'],
            asignaciones_pendientes(self.conf.pk).count(),
        )

    def test_decisiones_aceptar_y_rechazar(self):
        otra = self.asignar(self.art2, self.evaluadores[3], ACEPTADA)
        self.evaluar(otra, 'RECHAZAR')
        fila = self.fila()
        self.assertEqual((fila['decisiones_aceptar'], fila['decisiones_rechazar']), (1, 1))
        self.assertEqual(fila['evaluaciones_registradas'], 2)

    def test_una_asignacion_con_dos_evaluaciones_cuenta_una_vez_como_completada(self):
        self.evaluar(self.completa, 'ACEPTAR', tipo_version='CORREGIDA')
        fila = self.fila()
        self.assertEqual(fila['completadas'], 1)
        self.assertEqual(fila['evaluaciones_registradas'], 2)
        self.assertEqual(fila['asignaciones_total'], 3)

    def test_evaluacion_con_otro_estado_no_completa_la_asignacion(self):
        self.evaluar(self.sin_evaluar, estado='BORRADOR')
        fila = self.fila()
        self.assertEqual(fila['completadas'], 1)
        self.assertEqual(fila['aceptadas_sin_evaluar'], 1)
        self.assertEqual(fila['evaluaciones_registradas'], 1)

    def test_asignacion_aceptada_y_evaluada_deja_de_ser_pendiente(self):
        self.evaluar(self.sin_evaluar)
        fila = self.fila()
        self.assertEqual((fila['aceptadas_sin_evaluar'], fila['completadas']), (0, 2))

    def test_ca219_refleja_los_cambios_al_consultar_de_nuevo(self):
        self.assertEqual(self.fila()['completadas'], 1)
        self.evaluar(self.sin_evaluar)
        self.por_aceptar.estado_asignacion = ACEPTADA
        self.por_aceptar.save()
        fila = self.fila()
        self.assertEqual(fila['completadas'], 2)
        self.assertEqual(fila['pendientes_por_aceptar'], 0)
        self.assertEqual(fila['aceptadas_sin_evaluar'], 1)


class AlcanceTests(RevisionBase):
    def setUp(self):
        super().setUp()
        self.art = self.articulo('Uno')
        self.art_otra = self.articulo('De otra', conf=self.otra)
        self.a1 = self.asignar(self.art, self.evaluadores[0])
        self.evaluar(self.a1)
        self.a2 = self.asignar(self.art_otra, self.evaluadores[1], ASIGNADA)

    def test_cada_conferencia_cuenta_lo_suyo(self):
        propia = self.fila(self.conf)
        ajena = self.fila(self.otra)
        self.assertEqual((propia['asignaciones_total'], propia['completadas']), (1, 1))
        self.assertEqual((ajena['asignaciones_total'], ajena['pendientes_por_aceptar']), (1, 1))
        self.assertEqual(ajena['completadas'], 0)

    def test_sin_filtro_devuelve_una_fila_por_conferencia_ordenadas(self):
        filas = conteos_revision_por_conferencia()
        self.assertEqual([f['id_conferencia'] for f in filas], [self.conf.pk, self.otra.pk])

    def test_conferencia_sin_asignaciones_aparece_con_ceros(self):
        vacia = crear_conferencia('Vacía', '2030')
        fila = self.fila(vacia)
        self.assertEqual(fila['nombre'], 'Vacía')
        for campo, valor in fila.items():
            if campo not in ('id_conferencia', 'nombre', 'edicion'):
                self.assertEqual(valor, 0, campo)

    def test_conferencia_inexistente_no_devuelve_filas(self):
        self.assertEqual(conteos_revision_por_conferencia(99999), [])

    def test_excluye_asignaciones_y_evaluaciones_de_articulos_deshabilitados(self):
        self.art.habilitado = False
        self.art.save()
        fila = self.fila()
        self.assertEqual(fila['asignaciones_total'], 0)
        self.assertEqual(fila['completadas'], 0)
        self.assertEqual(fila['evaluaciones_registradas'], 0)
        self.assertEqual(fila['articulos_con_asignaciones'], 0)
        self.assertEqual(asignaciones_de_revision(self.conf.pk).count(), 0)

    def test_las_deshabilitadas_no_afectan_a_las_demas_del_mismo_conjunto(self):
        art2 = self.articulo('Dos')
        self.asignar(art2, self.evaluadores[2])
        art3 = self.articulo('Tres', habilitado=False)
        self.asignar(art3, self.evaluadores[3])
        fila = self.fila()
        self.assertEqual(fila['asignaciones_total'], 2)
        self.assertEqual(fila['articulos_con_asignaciones'], 2)

    def test_un_evaluador_desactivado_no_cambia_el_conteo(self):
        self.evaluadores[0].is_active = False
        self.evaluadores[0].save()
        self.assertEqual(self.fila()['completadas'], 1)

    def test_articulos_con_asignaciones_cuenta_cada_articulo_una_vez(self):
        self.asignar(self.art, self.evaluadores[2])
        self.asignar(self.art, self.evaluadores[3])
        fila = self.fila()
        self.assertEqual(fila['asignaciones_total'], 3)
        self.assertEqual(fila['articulos_con_asignaciones'], 1)

    def test_las_filas_no_traen_datos_de_evaluadores_ni_contenido(self):
        texto = str(conteos_revision_por_conferencia())
        for privado in ('ev1@x.co', 'ev2@x.co', 'comentarios', 'ok', 'id_evaluador'):
            self.assertNotIn(privado, texto)

    def test_hace_pocas_consultas_aunque_haya_muchas_asignaciones(self):
        for i in range(4):
            art = self.articulo(f'Extra {i}')
            for evaluador in self.evaluadores[:3]:
                self.evaluar(self.asignar(art, evaluador))
        with self.assertNumQueries(2):
            conteos_revision_por_conferencia()
