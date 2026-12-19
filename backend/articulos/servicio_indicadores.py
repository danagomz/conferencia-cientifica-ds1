"""SDGC-366 (HU-028): servicio de indicadores de artículos, solo para administrador y comité.

`GET /api/dashboard/articulos/[?conferencia=<id>]` entrega, con los cálculos de `indicadores.py`
(SDGC-361), la cantidad y el porcentaje de artículos habilitados por línea temática y por estado:

    {
      "id_conferencia": null | 3,
      "sin_datos": false,
      "total_articulos": 4,
      "por_linea": [{"id_conferencia_id", "id_conferencia__nombre", "id_linea_id",
                     "id_linea__nombre", "total", "porcentaje"}, ...],
      "por_estado": [{"id_conferencia_id", "id_conferencia__nombre", "estado_articulo",
                      "total", "porcentaje"}, ...]
    }

Acceso (CA-213): `PuedeConsultarDashboardAdministrativo` (SDGC-347), la misma regla del dashboard
de HU-026. Autores, evaluadores sin rol de comité, cuentas sin rol o desactivadas y visitantes sin
sesión no reciben datos. Sin artículos habilitados `sin_datos` es true y las listas vienen vacías
(CA-214). Los artículos deshabilitados no se cuentan (CA-214C).
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from usuarios.indicadores_usuarios import _conferencia_solicitada
from usuarios.permisos_dashboard import PuedeConsultarDashboardAdministrativo

from .indicadores import obtener_indicadores_articulos


def indicadores_articulos_de(conferencia=None):
    indicadores = obtener_indicadores_articulos()
    por_linea = indicadores['por_linea']
    por_estado = indicadores['por_estado']
    if conferencia is not None:
        por_linea = [f for f in por_linea if f['id_conferencia_id'] == conferencia.pk]
        por_estado = [f for f in por_estado if f['id_conferencia_id'] == conferencia.pk]
    total = sum(fila['total'] for fila in por_estado)
    return {
        'id_conferencia': conferencia.pk if conferencia is not None else None,
        'sin_datos': total == 0,
        'total_articulos': total,
        'por_linea': por_linea,
        'por_estado': por_estado,
    }


class IndicadoresArticulosDashboardView(APIView):
    permission_classes = [PuedeConsultarDashboardAdministrativo]

    def get(self, request):
        return Response(indicadores_articulos_de(_conferencia_solicitada(request)))
