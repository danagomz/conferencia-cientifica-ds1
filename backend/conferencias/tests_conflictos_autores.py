from datetime import time

from rest_framework.exceptions import ValidationError

from .models import SalaAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .conflictos_autores import (
    problemas_de_conflicto_autores,
    validar_sin_conflicto_autores,
)


class ConflictosAutoresTests(AgendaBase):

    def test_detecta_mismo_autor_en_salas_distintas_y_horarios_simultaneos(self):
        sala2 = SalaAgenda.objects.create(
            id_conferencia=self.conf,
            nombre='Sala 2',
            capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2)

        articulo_existente = self.articulo(titulo='Artículo existente')
        self.presentar(
            articulo=articulo_existente,
            sesion=sesion2,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        articulo_nuevo = self.articulo(titulo='Artículo nuevo')

        problemas = problemas_de_conflicto_autores(
            articulo_nuevo,
            self.sesion,
            time(9, 0),
            time(9, 30),
        )

        self.assertEqual(len(problemas), 1)
        self.assertIn('Artículo existente', problemas[0])
        self.assertIn('Sala 2', problemas[0])

    def test_permite_mismo_autor_en_salas_distintas_si_no_hay_cruce(self):
        sala2 = SalaAgenda.objects.create(
            id_conferencia=self.conf,
            nombre='Sala 2',
            capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2)

        articulo_existente = self.articulo(titulo='Artículo existente')
        self.presentar(
            articulo=articulo_existente,
            sesion=sesion2,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        articulo_nuevo = self.articulo(titulo='Artículo nuevo')

        problemas = problemas_de_conflicto_autores(
            articulo_nuevo,
            self.sesion,
            time(9, 30),
            time(10, 0),
        )

        self.assertEqual(problemas, [])

    def test_validar_lanza_error_cuando_hay_conflicto_de_autores(self):
        sala2 = SalaAgenda.objects.create(
            id_conferencia=self.conf,
            nombre='Sala 2',
            capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2)

        self.presentar(
            articulo=self.articulo(titulo='Artículo existente'),
            sesion=sesion2,
        )

        articulo_nuevo = self.articulo(titulo='Artículo nuevo')

        with self.assertRaises(ValidationError) as contexto:
            validar_sin_conflicto_autores(
                articulo_nuevo,
                self.sesion,
                time(9, 0),
                time(9, 30),
            )

        self.assertIn('autores', contexto.exception.detail)

    def test_excluye_la_presentacion_que_se_esta_editando(self):
        sala2 = SalaAgenda.objects.create(
            id_conferencia=self.conf,
            nombre='Sala 2',
            capacidad=30,
        )
        sesion2 = self.crear_sesion(sala=sala2)

        presentacion = self.presentar(
            articulo=self.articulo(titulo='Artículo en edición'),
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        problemas_sin_excluir = problemas_de_conflicto_autores(
            presentacion.id_articulo,
            sesion2,
            time(9, 0),
            time(9, 30),
        )
        self.assertEqual(len(problemas_sin_excluir), 1)

        problemas_excluyendo = problemas_de_conflicto_autores(
            presentacion.id_articulo,
            sesion2,
            time(9, 0),
            time(9, 30),
            excluir_presentacion=presentacion,
        )
        self.assertEqual(problemas_excluyendo, [])
