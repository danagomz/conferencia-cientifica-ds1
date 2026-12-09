from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .estado_aval_publicacion import (
    ESTADO_CON_AVAL_PUBLICACION,
    actualizar_estado_por_aval_publicacion,
)
from .models import Aval, EntregaFinalArticulo
from .tests_avales import crear_version
from .tests_consulta import crear_articulo


class EstadoAvalPublicacionTests(TestCase):
    """SDGC-267: un aval final favorable autorizado deja el artículo CON AVAL PARA PUBLICACIÓN."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor, estado=ESTADO_CON_AVAL_PRESENTACION
        )
        self.version = crear_version(self.articulo, self.autor)
        self.entrega = self.crear_entrega()

    def crear_entrega(self, final='f.pdf', cesion='c.pdf'):
        return EntregaFinalArticulo.objects.create(
            id_articulo=self.articulo, numero_entrega=1,
            archivo_final_path=final, nombre_archivo_final='final.pdf', tamano_archivo_final=10,
            archivo_cesion_path=cesion, nombre_archivo_cesion='cesion.pdf',
            tamano_archivo_cesion=10, id_usuario_carga=self.autor,
        )

    def emitir(self, usuario=None, tipo=Aval.TIPO_PUBLICACION, decision=Aval.DECISION_FAVORABLE):
        return Aval.objects.create(
            id_version=self.version, id_usuario_emite=usuario or self.comite,
            tipo_aval=tipo, decision_aval=decision,
        )

    def estado(self):
        self.articulo.refresh_from_db()
        return self.articulo.estado_articulo

    def test_un_aval_final_favorable_autorizado_actualiza_el_estado(self):
        self.emitir()
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)

    def test_no_se_exigen_tres_avales(self):
        # Un solo aval basta (a diferencia del aval de presentación, que pide dos).
        self.assertEqual(Aval.objects.count(), 0)
        self.emitir()
        self.assertEqual(Aval.objects.count(), 1)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)

    def test_aval_no_favorable_no_cambia_el_estado(self):
        self.emitir(decision=Aval.DECISION_NO_FAVORABLE)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)

    def test_usuario_no_autorizado_no_cambia_el_estado(self):
        self.emitir(usuario=self.autor)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)

    def test_comite_autor_del_articulo_no_cambia_el_estado(self):
        from .models import AutorArticulo
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=self.comite, nombres='Luis', apellidos='Gil',
            email='luis@x.co', institucion='Univalle', orden_autoria=2, es_responsable=False,
        )
        self.emitir()
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)

    def test_articulo_en_otro_estado_no_cambia(self):
        for estado in ('ACEPTADO', 'REGISTRADO'):
            self.articulo.estado_articulo = estado
            self.articulo.save()
            self.emitir()
            self.assertEqual(self.estado(), estado)

    def test_aval_de_presentacion_no_lleva_a_publicacion(self):
        self.emitir(tipo=Aval.TIPO_PRESENTACION)
        self.assertNotEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)

    def test_funcion_retorna_true_solo_si_actualiza(self):
        aval = self.emitir()
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)
        # Ya está en publicación: un segundo llamado no hace nada.
        self.assertFalse(actualizar_estado_por_aval_publicacion(aval))

    def test_estado_cabe_en_el_campo(self):
        self.assertLessEqual(len(ESTADO_CON_AVAL_PUBLICACION), 30)

    # SDGC-389: sin documentos finales completos no cambia el estado.
    def test_sin_entrega_final_no_cambia_el_estado(self):
        self.entrega.delete()
        self.emitir()
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)

    def test_sin_pdf_final_o_sin_documento_firmado_no_cambia_el_estado(self):
        for campo in ('archivo_final_path', 'archivo_cesion_path'):
            EntregaFinalArticulo.objects.filter(pk=self.entrega.pk).update(**{campo: ''})
            self.emitir()
            self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)
            EntregaFinalArticulo.objects.filter(pk=self.entrega.pk).update(**{campo: 'x.pdf'})

    def test_aval_no_favorable_aunque_haya_documentos_no_cambia_el_estado(self):
        self.emitir(decision=Aval.DECISION_NO_FAVORABLE)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)
