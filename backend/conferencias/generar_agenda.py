
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from usuarios.permissions import EsAdminOComite

from .models import Conferencia
from .servicio_generacion_agenda import (
    AgendaPublicadaError,
    generar_propuesta_agenda,
)


class GenerarAgendaView(APIView):
    """Genera una propuesta de agenda para una conferencia."""

    permission_classes = [IsAuthenticated, EsAdminOComite]

    def post(self, request, id_conferencia):
        get_object_or_404(
            Conferencia,
            id_conferencia=id_conferencia,
        )

        try:
            resultado = generar_propuesta_agenda(id_conferencia)
        except AgendaPublicadaError as error:
            return Response(
                {'error': str(error)},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(resultado, status=status.HTTP_200_OK)
