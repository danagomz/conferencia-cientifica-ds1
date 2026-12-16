"""Estados en los que un artículo conserva su lugar en la agenda.

Un artículo se programa con el aval para presentación. Más adelante, cuando el comité da el aval
para publicación tras la entrega final (HU-021), sigue siendo el mismo artículo y su presentación
no debe desaparecer de la agenda publicada.
"""
from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION

ESTADOS_CON_PROGRAMACION = (ESTADO_CON_AVAL_PRESENTACION, ESTADO_CON_AVAL_PUBLICACION)
