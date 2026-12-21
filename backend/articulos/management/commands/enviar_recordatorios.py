"""SDGC-279 (HU-033): ejecuta el envío de recordatorios a evaluadores desde la línea de comandos.

    python manage.py enviar_recordatorios

Pensado para un programador que lo llame cada cierto tiempo (cron de Render, por ejemplo). Es
seguro ejecutarlo con frecuencia: no repite recordatorios dentro del intervalo definido.
"""
from django.core.management.base import BaseCommand

from articulos.recordatorios import generar_y_enviar_recordatorios


class Command(BaseCommand):
    help = 'Envía los recordatorios de evaluación pendiente a los evaluadores que corresponda.'

    def handle(self, *args, **opciones):
        resumen = generar_y_enviar_recordatorios()
        self.stdout.write(
            'Recordatorios: '
            f"{resumen['enviados']} enviados, {resumen['fallidos']} fallidos, "
            f"{resumen['lejanos']} con plazo aún lejano, {resumen['repetidos']} ya recordados "
            f"({resumen['revisadas']} evaluaciones pendientes revisadas)."
        )
