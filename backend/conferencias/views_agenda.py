
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.models import AutorArticulo

from .models import Conferencia
from .permissions import EsMiembroComiteActivo
from .serializers_agenda import AgendaEdicionSerializer


class ConsultarAgendaEdicionView(APIView):
    """Consulta la agenda vigente o en preparación para el comité científico."""

    permission_classes = [EsMiembroComiteActivo]

    def get(self, request, id_conferencia):
        conferencia = get_object_or_404(
            Conferencia.objects
            .select_related('configuracion_agenda')
            .prefetch_related(
                'dias_agenda__sesiones__id_sala',
                'dias_agenda__sesiones__id_linea',
                'dias_agenda__sesiones__id_tipo_presentacion',
                Prefetch(
                    'dias_agenda__sesiones__presentaciones__id_articulo__autores',
                    queryset=AutorArticulo.objects.order_by('orden_autoria'),
                ),
                'dias_agenda__descansos',
            ),
            id_conferencia=id_conferencia,
        )


        serializer = AgendaEdicionSerializer(conferencia)
        return Response(serializer.data)
