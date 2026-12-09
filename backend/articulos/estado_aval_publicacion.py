"""SDGC-267 (HU-021): actualizar el estado a CON AVAL PARA PUBLICACIÓN.

Un único aval final FAVORABLE, emitido por un revisor final autorizado (SDGC-265) sobre un
artículo que está en CON AVAL PARA PRESENTACIÓN, deja el artículo en CON AVAL PARA PUBLICACIÓN.
Un aval no favorable, de otro tipo, de alguien no autorizado o sobre un artículo en otro estado
no cambia nada.

SDGC-389: tampoco cambia el estado si faltan documentos finales (la última entrega debe tener
el PDF final y el documento de derechos firmado). Se ejecuta desde la señal post_save de Aval
(signals.py).
"""
from .documentos_finales import tiene_documentos_finales
from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .models import Aval
from .revisor_final import es_revisor_final_autorizado

ESTADO_CON_AVAL_PUBLICACION = 'CON AVAL PARA PUBLICACIÓN'


def actualizar_estado_por_aval_publicacion(aval):
    """Retorna True si actualizó el estado del artículo; False en caso contrario."""
    if aval.tipo_aval != Aval.TIPO_PUBLICACION:
        return False
    if aval.decision_aval != Aval.DECISION_FAVORABLE:
        return False

    articulo = aval.id_version.id_articulo
    if articulo.estado_articulo != ESTADO_CON_AVAL_PRESENTACION:
        return False
    if not es_revisor_final_autorizado(articulo, aval.id_usuario_emite):
        return False
    # SDGC-389: sin los dos documentos finales no se aprueba la publicación.
    if not tiene_documentos_finales(articulo):
        return False

    articulo.estado_articulo = ESTADO_CON_AVAL_PUBLICACION
    articulo.save(update_fields=['estado_articulo'])
    return True
