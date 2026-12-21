from rest_framework.exceptions import ValidationError

from .lineas_sesion_agenda import (
    articulo_cabe_en_sesion, problemas_linea_tematica_sesion, validar_linea_tematica_sesion,
)
from .tests_agenda_validaciones_base import AgendaBase


class LineaTematicaSesionTests(AgendaBase):
    """SDGC-305: cada sesión agrupa artículos de una sola línea temática."""

    def test_sesion_con_articulos_de_su_linea_es_valida(self):
        self.presentar()
        self.assertEqual(problemas_linea_tematica_sesion(self.sesion), [])
        validar_linea_tematica_sesion(self.sesion)

    def test_sesion_vacia_es_valida(self):
        validar_linea_tematica_sesion(self.sesion)

    def test_articulo_de_otra_linea_se_rechaza(self):
        self.presentar(articulo=self.articulo('Mezclado', linea=self.otra_linea))
        with self.assertRaises(ValidationError) as error:
            validar_linea_tematica_sesion(self.sesion)
        mensaje = error.exception.detail['sesion'][0]
        self.assertIn('Mezclado', mensaje)
        self.assertIn('Redes', mensaje)
        self.assertIn('IA', mensaje)

    def test_se_informan_todos_los_articulos_que_no_encajan(self):
        self.presentar(articulo=self.articulo('Uno', linea=self.otra_linea))
        self.presentar(articulo=self.articulo('Dos'), inicio=self.sesion.hora_inicio)
        self.presentar(articulo=self.articulo('Tres', linea=self.otra_linea))
        self.assertEqual(len(problemas_linea_tematica_sesion(self.sesion)), 2)

    def test_cada_sesion_se_valida_con_su_propia_linea(self):
        otra = self.crear_sesion(linea=self.otra_linea, sala=self.sala,
                                 inicio=self.sesion.hora_fin, fin=self.sesion.hora_fin.replace(hour=11))
        self.presentar(articulo=self.articulo('De redes', linea=self.otra_linea), sesion=otra)
        validar_linea_tematica_sesion(otra)

    def test_articulo_cabe_en_sesion(self):
        self.assertTrue(articulo_cabe_en_sesion(self.articulo('A'), self.sesion))
        self.assertFalse(
            articulo_cabe_en_sesion(self.articulo('B', linea=self.otra_linea), self.sesion)
        )

    def test_solo_lee_no_modifica_presentaciones(self):
        presentacion = self.presentar(articulo=self.articulo('Mezclado', linea=self.otra_linea))
        problemas_linea_tematica_sesion(self.sesion)
        presentacion.refresh_from_db()
        self.assertEqual(presentacion.id_sesion, self.sesion)
