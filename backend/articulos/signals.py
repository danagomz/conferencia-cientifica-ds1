"""Señales relacionadas con los avales de los artículos."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from .estado_aval import actualizar_estado_por_avales
from .models import Aval


@receiver(post_save, sender=Aval)
def actualizar_estado_articulo_por_aval(sender, instance, created, **kwargs):
    """
    Comprueba los avales cuando se registra uno nuevo.
    """

    if not created:
        return

    actualizar_estado_por_avales(instance.id_version)
