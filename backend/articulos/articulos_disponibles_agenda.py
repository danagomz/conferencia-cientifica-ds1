
from django.shortcuts import get_object_or_404
from rest_framework import generics

from conferencias.models import Conferencia
from usuarios.permissions import EsAdminOComite

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .queries import consultar_articulos
from .serializers_consulta import ArticuloListadoSerializer


class ArticulosDisponiblesAgendaView(generics.ListAPIView):
    """
    Consulta artículos habilitados con aval de presentación
    para generar la propuesta de agenda de una conferencia.

    SDGC-297.
    """

    serializer_class = ArticuloListadoSerializer
    permission_classes = [EsAdminOComite]

    def get_queryset(self):
        id_conferencia = self.kwargs['id_conferencia']

        get_object_or_404(
            Conferencia,
            id_conferencia=id_conferencia,
        )

        return (
            consultar_articulos()
            .filter(
                id_conferencia_id=id_conferencia,
                habilitado=True,
                estado_articulo=ESTADO_CON_AVAL_PRESENTACION,
            )
            .order_by('id_articulo')
        )
