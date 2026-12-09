from django.db.models.signals import post_save
from django.dispatch import receiver

from .estado_aval import actualizar_estado_por_avales
from .estado_aval_publicacion import actualizar_estado_por_aval_publicacion
from .models import Aval


@receiver(post_save, sender=Aval)
def actualizar_estado_articulo_por_aval(sender, instance, created, **kwargs):
    if not created:
        return
    if instance.tipo_aval == Aval.TIPO_PUBLICACION:
        actualizar_estado_por_aval_publicacion(instance)
        return
    actualizar_estado_por_avales(instance.id_version)
