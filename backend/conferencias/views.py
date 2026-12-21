from rest_framework import generics

from .models import Conferencia
from .permisos_registro import PuedeRegistrarConferencia
from .permissions import EsAdminOComiteOLecturaAutenticada
from .serializers import ConferenciaSerializer


class ConferenciaListCreateView(generics.ListCreateAPIView):
    """
    Cualquier usuario con sesión consulta las conferencias; solo registra quien trabaja con el rol
    activo ADMIN o COMITE (cabecera X-Rol-Activo obligatoria y propia de la cuenta).
    """

    queryset = Conferencia.objects.all()
    serializer_class = ConferenciaSerializer
    permission_classes = [PuedeRegistrarConferencia]


class ConferenciaDetailView(generics.RetrieveUpdateAPIView):
    """
    Cualquier usuario con sesión consulta una conferencia; solo ADMIN o COMITE la actualizan.
    """

    queryset = Conferencia.objects.all()
    serializer_class = ConferenciaSerializer
    permission_classes = [EsAdminOComiteOLecturaAutenticada]
    lookup_field = 'id_conferencia'