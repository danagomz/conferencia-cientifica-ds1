"""SDGC-382 (HU-019): determinar el resultado de los avales al vencer el plazo."""

from django.utils import timezone

from .models import Aval
from .plazo_aval import plazo_aval


MINIMO_AVALES_FAVORABLES = 2


def obtener_resultado_avales(version, ahora=None):
    """
    Determina si una versión corregida cumple el mínimo de avales
    favorables una vez vencido el plazo de avales.

    Retorna None si todavía no existe un resultado definitivo.
    Si el plazo venció, retorna un diccionario con el resultado.
    """

    if version.tipo_version != 'CORREGIDA':
        return None

    plazo = plazo_aval(version.id_articulo)

    if plazo is None:
        return None

    ahora = ahora or timezone.now()

    # En la fecha y hora exactas de finalización todavía se permite avalar.
    if ahora <= plazo.fecha_fin:
        return None

    cantidad_favorables = (
        Aval.objects.filter(
            id_version=version,
            tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=Aval.DECISION_FAVORABLE,
        )
        .values('id_usuario_emite')
        .distinct()
        .count()
    )

    return {
        'plazo_vencido': True,
        'cantidad_avales_favorables': cantidad_favorables,
        'cumple_minimo': cantidad_favorables >= MINIMO_AVALES_FAVORABLES,
    }
