"""SDGC-374 (HU-029): servicio de indicadores del proceso de revisión, solo para administrador y comité.

`GET /api/dashboard/revision/[?conferencia=<id>]` entrega los indicadores de `indicadores_revision.py`
(SDGC-369):

    {
      "id_conferencia": null | 3,
      "sin_datos": false,
      "conferencias": [ {"id_conferencia": 3, "estado_avance": "EN_CURSO", "avance_porcentaje": 37.5,
                         "asignaciones_total": 8, "completadas": 3, "pendientes": 5, ...}, ... ]
    }

Con `?conferencia=` la lista trae solo esa conferencia; sin el parámetro trae todas. `sin_datos` es true
cuando ninguna conferencia consultada tiene asignaciones (CA-221).

Acceso (CA-220): `PuedeConsultarDashboardAdministrativo` (SDGC-347), la misma regla del dashboard de
HU-026 y de los indicadores de artículos. Solo el administrador o un miembro del comité que actúa con ese
rol reciben datos; los autores, las cuentas sin rol o desactivadas y los visitantes sin sesión no.
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from usuarios.indicadores_usuarios import _conferencia_solicitada
from usuarios.permisos_dashboard import PuedeConsultarDashboardAdministrativo

from .indicadores_revision import obtener_indicadores_revision


def indicadores_revision_de(conferencia=None):
    filas = obtener_indicadores_revision(conferencia.pk if conferencia is not None else None)
    return {
        'id_conferencia': conferencia.pk if conferencia is not None else None,
        'sin_datos': all(fila['sin_datos'] for fila in filas),
        'conferencias': filas,
    }


class IndicadoresRevisionDashboardView(APIView):
    permission_classes = [PuedeConsultarDashboardAdministrativo]

    def get(self, request):
        return Response(indicadores_revision_de(_conferencia_solicitada(request)))
