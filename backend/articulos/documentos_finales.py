"""SDGC-389 (HU-021): comprobar que el artículo tiene sus documentos finales completos.

La revisión final se hace sobre la última entrega final del artículo (SDGC-252), que debe traer
los dos documentos: el PDF de la versión final y el formato de transferencia de derechos firmado.
Sin ellos no hay nada que aprobar para publicación.
"""
from .models import EntregaFinalArticulo


def ultima_entrega_final(articulo):
    """Entrega final más reciente del artículo; None si todavía no ha entregado."""
    return (
        EntregaFinalArticulo.objects.filter(id_articulo=articulo)
        .order_by('-numero_entrega')
        .first()
    )


def entrega_completa(entrega):
    """True si la entrega tiene guardados el PDF final y el documento de derechos firmado."""
    return bool(
        entrega is not None
        and entrega.archivo_final_path
        and entrega.archivo_cesion_path
    )


def tiene_documentos_finales(articulo):
    return entrega_completa(ultima_entrega_final(articulo))
