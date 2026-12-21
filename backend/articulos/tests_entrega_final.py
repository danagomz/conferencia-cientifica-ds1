from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import (
    crear_conferencia,
    usuario_con_rol,
)

from .models import EntregaFinalArticulo
from .tests_consulta import crear_articulo


class HistorialEntregaFinalTests(TestCase):

    def setUp(self):
        self.conferencia = crear_conferencia()

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conferencia,
            nombre='Inteligencia artificial',
        )

        self.autor = usuario_con_rol(
            'responsable.entrega@x.co',
            'AUTOR',
        )

        self.articulo = crear_articulo(
            self.conferencia,
            self.linea,
            self.autor,
        )

    def crear_entrega(self, numero):
        return EntregaFinalArticulo.objects.create(
            id_articulo=self.articulo,
            numero_entrega=numero,
            archivo_final_path=(
                f'articulos/{self.articulo.id_articulo}/'
                f'entregas_finales/{numero}/version_final/final.pdf'
            ),
            nombre_archivo_final=f'final_{numero}.pdf',
            tamano_archivo_final=1500 + numero,
            archivo_cesion_path=(
                f'articulos/{self.articulo.id_articulo}/'
                f'entregas_finales/{numero}/cesion_derechos/cesion.pdf'
            ),
            nombre_archivo_cesion=f'cesion_{numero}.pdf',
            tamano_archivo_cesion=800 + numero,
            id_usuario_carga=self.autor,
        )

    def test_articulo_conserva_varias_entregas_finales(self):
        primera = self.crear_entrega(1)
        segunda = self.crear_entrega(2)

        entregas = list(
            self.articulo.entregas_finales.all()
        )

        self.assertEqual(len(entregas), 2)

        self.assertEqual(entregas[0].id_entrega, primera.id_entrega)
        self.assertEqual(entregas[1].id_entrega, segunda.id_entrega)

        self.assertEqual(entregas[0].numero_entrega, 1)
        self.assertEqual(entregas[1].numero_entrega, 2)

    def test_cada_entrega_conserva_sus_dos_documentos(self):
        primera = self.crear_entrega(1)
        segunda = self.crear_entrega(2)

        primera.refresh_from_db()
        segunda.refresh_from_db()

        self.assertEqual(
            primera.nombre_archivo_final,
            'final_1.pdf',
        )
        self.assertEqual(
            primera.nombre_archivo_cesion,
            'cesion_1.pdf',
        )

        self.assertEqual(
            segunda.nombre_archivo_final,
            'final_2.pdf',
        )
        self.assertEqual(
            segunda.nombre_archivo_cesion,
            'cesion_2.pdf',
        )

        self.assertNotEqual(
            primera.archivo_final_path,
            segunda.archivo_final_path,
        )
        self.assertNotEqual(
            primera.archivo_cesion_path,
            segunda.archivo_cesion_path,
        )

    def test_entregas_quedan_asociadas_al_articulo_y_al_autor(self):
        entrega = self.crear_entrega(1)

        self.assertEqual(entrega.id_articulo, self.articulo)
        self.assertEqual(entrega.id_usuario_carga, self.autor)
