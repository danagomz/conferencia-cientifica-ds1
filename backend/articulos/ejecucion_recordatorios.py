"""SDGC-279 (HU-033): ejecución programada de los recordatorios a evaluadores.

POST /api/recordatorios/ejecutar/ envía los recordatorios que correspondan en ese momento
(SDGC-287) y devuelve el resumen. Lo llama un programador externo (cron) cada cierto tiempo; el
comando `python manage.py enviar_recordatorios` hace lo mismo desde la línea de comandos.

El endpoint no usa la sesión de ningún usuario: se autoriza con la clave RECORDATORIOS_TOKEN,
enviada en el encabezado `X-Recordatorios-Token`. Si la clave no está configurada, el endpoint
queda deshabilitado, así que nadie puede dispararlo por accidente. Ejecutarlo varias veces es
seguro: no se repiten recordatorios dentro del intervalo definido.
"""
import hmac

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .recordatorios import generar_y_enviar_recordatorios

ENCABEZADO_TOKEN = 'HTTP_X_RECORDATORIOS_TOKEN'
MENSAJE_DESHABILITADO = 'La ejecución programada de recordatorios no está habilitada.'
MENSAJE_NO_AUTORIZADO = 'Clave de ejecución inválida.'


class EjecutarRecordatoriosView(APIView):
    """/api/recordatorios/ejecutar/ - la ejecuta el programador externo con la clave del sistema."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        esperado = getattr(settings, 'RECORDATORIOS_TOKEN', '')
        if not esperado:
            return Response({'detail': MENSAJE_DESHABILITADO}, status=status.HTTP_404_NOT_FOUND)

        recibido = request.META.get(ENCABEZADO_TOKEN, '')
        if not hmac.compare_digest(recibido.encode(), esperado.encode()):
            return Response({'detail': MENSAJE_NO_AUTORIZADO}, status=status.HTTP_403_FORBIDDEN)

        return Response(generar_y_enviar_recordatorios())
