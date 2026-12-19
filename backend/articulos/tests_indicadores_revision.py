"""SDGC-369 (HU-029): cálculos del avance y las cantidades del proceso de revisión."""
from django.test import SimpleTestCase

from conferencias.tests_lineas import crear_conferencia

from .indicadores_revision import (
    ESTADO_COMPLETADO,
    ESTADO_EN_CURSO,
    ESTADO_SIN_ASIGNACIONES,
    ESTADO_SIN_INICIAR,
    calcular_indicadores_revision,
    estado_de_avance,
    obtener_indicadores_revision,
    porcentaje,
)
from .tests_consultas_revision import ACEPTADA, ASIGNADA, RevisionBase


def conteos(**cambios):
    base = {
        'id_conferencia': 1, 'nombre': 'Congreso A', 'edicion': '2026',
        'asignaciones_total': 0, 'pendientes_por_aceptar': 0, 'aceptadas_sin_evaluar': 0,
        'completadas': 0, 'evaluaciones_registradas': 0, 'decisiones_aceptar': 0,
        'decisiones_rechazar': 0, 'articulos_con_asignaciones': 0,
    }
    base.update(cambios)
    return base


class CalculosPuros(SimpleTestCase):
    """Los cálculos no dependen de la base de datos (CA-217)."""

    def test_porcentaje_redondea_a_dos_decimales(self):
        self.assertEqual(porcentaje(1, 3), 33.33)
        self.assertEqual(porcentaje(2, 3), 66.67)
        self.assertEqual(porcentaje(3, 8), 37.5)
        self.assertEqual(porcentaje(8, 8), 100.0)

    def test_porcentaje_sin_total_es_cero(self):
        self.assertEqual(porcentaje(0, 0), 0)

    def test_estados_de_avance(self):
        self.assertEqual(estado_de_avance(0, 0), ESTADO_SIN_ASIGNACIONES)
        self.assertEqual(estado_de_avance(5, 0), ESTADO_SIN_INICIAR)
        self.assertEqual(estado_de_avance(5, 1), ESTADO_EN_CURSO)
        self.assertEqual(estado_de_avance(5, 4), ESTADO_EN_CURSO)
        self.assertEqual(estado_de_avance(5, 5), ESTADO_COMPLETADO)

    def test_ca221c_indicadores_de_una_conferencia_en_curso(self):
        r = calcular_indicadores_revision(conteos(
            asignaciones_total=8, completadas=3, pendientes_por_aceptar=2, aceptadas_sin_evaluar=3,
            evaluaciones_registradas=4, decisiones_aceptar=3, decisiones_rechazar=1,
            articulos_con_asignaciones=4,
        ))
        self.assertEqual(r['estado_avance'], ESTADO_EN_CURSO)
        self.assertEqual(r['avance_porcentaje'], 37.5)
        self.assertEqual(r['pendientes_porcentaje'], 62.5)
        self.assertEqual((r['asignaciones_total'], r['completadas'], r['pendientes']), (8, 3, 5))
        self.assertEqual((r['pendientes_por_aceptar'], r['aceptadas_sin_evaluar']), (2, 3))
        self.assertEqual(r['evaluaciones_registradas'], 4)
        self.assertEqual(r['decisiones'], {'aceptar': 3, 'rechazar': 1})
        self.assertEqual(r['articulos_con_asignaciones'], 4)
        self.assertFalse(r['sin_datos'])

    def test_pendientes_y_completadas_suman_el_total(self):
        r = calcular_indicadores_revision(conteos(
            asignaciones_total=7, completadas=2, pendientes_por_aceptar=1, aceptadas_sin_evaluar=4,
        ))
        self.assertEqual(r['completadas'] + r['pendientes'], r['asignaciones_total'])
        self.assertEqual(round(r['avance_porcentaje'] + r['pendientes_porcentaje'], 2), 100.0)

    def test_porcentajes_que_se_redondean_siguen_sumando_100(self):
        r = calcular_indicadores_revision(conteos(
            asignaciones_total=3, completadas=1, pendientes_por_aceptar=2,
        ))
        self.assertEqual((r['avance_porcentaje'], r['pendientes_porcentaje']), (33.33, 66.67))

    def test_ca221_sin_asignaciones_es_estado_vacio(self):
        r = calcular_indicadores_revision(conteos())
        self.assertTrue(r['sin_datos'])
        self.assertEqual(r['estado_avance'], ESTADO_SIN_ASIGNACIONES)
        self.assertEqual((r['avance_porcentaje'], r['pendientes_porcentaje']), (0, 0))
        self.assertEqual((r['completadas'], r['pendientes']), (0, 0))

    def test_todas_completadas(self):
        r = calcular_indicadores_revision(conteos(asignaciones_total=4, completadas=4))
        self.assertEqual(r['estado_avance'], ESTADO_COMPLETADO)
        self.assertEqual((r['avance_porcentaje'], r['pendientes_porcentaje']), (100.0, 0.0))

    def test_ninguna_completada(self):
        r = calcular_indicadores_revision(conteos(
            asignaciones_total=4, aceptadas_sin_evaluar=3, pendientes_por_aceptar=1,
        ))
        self.assertEqual(r['estado_avance'], ESTADO_SIN_INICIAR)
        self.assertEqual((r['avance_porcentaje'], r['pendientes_porcentaje']), (0, 100.0))

    def test_conserva_los_datos_de_la_conferencia(self):
        r = calcular_indicadores_revision(conteos(id_conferencia=7, nombre='X', edicion='2030'))
        self.assertEqual((r['id_conferencia'], r['nombre'], r['edicion']), (7, 'X', '2030'))


class IndicadoresConDatosReales(RevisionBase):
    """CA-216 y CA-219: los indicadores salen de los registros y coinciden con ellos."""

    def setUp(self):
        super().setUp()
        art1, art2, art3 = self.articulo('Uno'), self.articulo('Dos'), self.articulo('Tres')
        self.hecha1 = self.asignar(art1, self.evaluadores[0], ACEPTADA)
        self.hecha2 = self.asignar(art2, self.evaluadores[1], ACEPTADA)
        self.sin_evaluar = self.asignar(art2, self.evaluadores[2], ACEPTADA)
        self.por_aceptar = self.asignar(art3, self.evaluadores[3], ASIGNADA)
        self.evaluar(self.hecha1, 'ACEPTAR')
        self.evaluar(self.hecha2, 'RECHAZAR')

    def indicadores(self, conf=None):
        filas = obtener_indicadores_revision((conf or self.conf).pk)
        self.assertEqual(len(filas), 1)
        return filas[0]

    def test_ca217_calcula_cantidades_y_avance_correctos(self):
        r = self.indicadores()
        self.assertEqual((r['asignaciones_total'], r['completadas'], r['pendientes']), (4, 2, 2))
        self.assertEqual((r['pendientes_por_aceptar'], r['aceptadas_sin_evaluar']), (1, 1))
        self.assertEqual(r['avance_porcentaje'], 50.0)
        self.assertEqual(r['estado_avance'], ESTADO_EN_CURSO)
        self.assertEqual(r['decisiones'], {'aceptar': 1, 'rechazar': 1})
        self.assertEqual(r['articulos_con_asignaciones'], 3)

    def test_ca219_coincide_con_los_datos_almacenados(self):
        from .models import AsignacionEvaluador, Evaluacion

        r = self.indicadores()
        self.assertEqual(r['asignaciones_total'], AsignacionEvaluador.objects.count())
        self.assertEqual(r['evaluaciones_registradas'], Evaluacion.objects.count())

    def test_ca219_se_actualiza_al_registrar_nuevas_evaluaciones(self):
        self.assertEqual(self.indicadores()['avance_porcentaje'], 50.0)
        self.evaluar(self.sin_evaluar)
        r = self.indicadores()
        self.assertEqual((r['completadas'], r['pendientes']), (3, 1))
        self.assertEqual(r['avance_porcentaje'], 75.0)
        self.por_aceptar.estado_asignacion = ACEPTADA
        self.por_aceptar.save()
        self.evaluar(self.por_aceptar)
        r = self.indicadores()
        self.assertEqual(r['estado_avance'], ESTADO_COMPLETADO)
        self.assertEqual(r['avance_porcentaje'], 100.0)

    def test_se_actualiza_al_asignar_un_evaluador_nuevo(self):
        self.asignar(self.articulo('Cuatro'), self.evaluadores[4], ASIGNADA)
        r = self.indicadores()
        self.assertEqual((r['asignaciones_total'], r['avance_porcentaje']), (5, 40.0))

    def test_deshabilitar_un_articulo_lo_saca_del_avance(self):
        art = self.hecha1.id_articulo
        art.habilitado = False
        art.save()
        r = self.indicadores()
        self.assertEqual((r['asignaciones_total'], r['completadas']), (3, 1))
        self.assertEqual(r['avance_porcentaje'], 33.33)

    def test_cada_conferencia_tiene_su_propio_avance(self):
        art = self.articulo('De otra', conf=self.otra)
        self.evaluar(self.asignar(art, self.evaluadores[0], ACEPTADA))
        propia, ajena = self.indicadores(self.conf), self.indicadores(self.otra)
        self.assertEqual(propia['avance_porcentaje'], 50.0)
        self.assertEqual((ajena['avance_porcentaje'], ajena['estado_avance']), (100.0, ESTADO_COMPLETADO))

    def test_sin_filtro_devuelve_todas_las_conferencias(self):
        vacia = crear_conferencia('Vacía', '2030')
        filas = {f['id_conferencia']: f for f in obtener_indicadores_revision()}
        self.assertEqual(set(filas), {self.conf.pk, self.otra.pk, vacia.pk})
        self.assertTrue(filas[vacia.pk]['sin_datos'])
        self.assertEqual(filas[vacia.pk]['estado_avance'], ESTADO_SIN_ASIGNACIONES)

    def test_ca221_conferencia_sin_evaluaciones_registradas(self):
        r = self.indicadores(self.otra)
        self.assertTrue(r['sin_datos'])
        art = self.articulo('Sin evaluar', conf=self.otra)
        self.asignar(art, self.evaluadores[0], ACEPTADA)
        r = self.indicadores(self.otra)
        self.assertFalse(r['sin_datos'])
        self.assertEqual(r['estado_avance'], ESTADO_SIN_INICIAR)
        self.assertEqual((r['evaluaciones_registradas'], r['avance_porcentaje']), (0, 0))

    def test_no_expone_datos_de_evaluadores(self):
        texto = str(obtener_indicadores_revision())
        for privado in ('ev1@x.co', 'comentarios', 'id_evaluador', 'calificaciones'):
            self.assertNotIn(privado, texto)
