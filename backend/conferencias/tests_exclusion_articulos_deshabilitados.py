from datetime import time

from conferencias.models import PresentacionAgenda
from .tests_agenda_validaciones_base import AgendaBase
from .consultar_agenda import armar_agenda


class ExclusionArticulosDeshabilitadosTests(AgendaBase):
    """SDGC-171 (HU-013): excluir artículos deshabilitados de la agenda."""

    def test_excluye_articulos_deshabilitados_y_conserva_su_presentacion(self):
        deshabilitado = self.articulo('Artículo deshabilitado')
        presentacion_deshabilitada = self.presentar(
            deshabilitado,
            inicio=time(9, 0),
            fin=time(9, 30),
        )

        habilitado = self.articulo('Artículo habilitado')
        self.presentar(
            habilitado,
            inicio=time(9, 30),
            fin=time(10, 0),
        )

        deshabilitado.habilitado = False
        deshabilitado.estado_articulo = 'DESHABILITADO'
        deshabilitado.save(update_fields=['habilitado', 'estado_articulo'])

        data = armar_agenda(self.conf)

        presentaciones = data['dias'][0]['sesiones'][0]['presentaciones']

        self.assertEqual(len(presentaciones), 1)
        self.assertEqual(
            presentaciones[0]['articulo']['titulo'],
            'Artículo habilitado',
        )
        self.assertEqual(data['total_presentaciones'], 1)

        # La presentación original no se elimina.
        self.assertTrue(
            PresentacionAgenda.objects.filter(
                pk=presentacion_deshabilitada.pk
            ).exists()
        )

        # La agenda no puede publicarse porque conserva una presentación inválida.
        self.assertTrue(data['problemas'])
        self.assertFalse(data['lista_para_publicar'])
        self.assertTrue(
            any('deshabilitado' in problema.lower()
                for problema in data['problemas'])
        )
