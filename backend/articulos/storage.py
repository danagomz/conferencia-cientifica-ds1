import uuid

from django.conf import settings
from supabase import create_client


def obtener_bucket():
    """Obtiene el bucket privado de Supabase para los artículos."""

    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        raise RuntimeError(
            'La configuración de Supabase Storage está incompleta.'
        )

    cliente = create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SECRET_KEY
    )

    return cliente.storage.from_(settings.SUPABASE_BUCKET)


def subir_pdf_articulo(articulo_id, numero_version, contenido):
    """Sube un PDF y devuelve su ruta dentro del bucket."""

    nombre_unico = f'{uuid.uuid4().hex}.pdf'

    ruta = (
        f'articulos/{articulo_id}/'
        f'versiones/{numero_version}/{nombre_unico}'
    )

    respuesta = obtener_bucket().upload(
        path=ruta,
        file=contenido,
        file_options={
            'content-type': 'application/pdf',
        }
    )

    return respuesta.path

URL_FIRMADA_EXPIRACION_SEGUNDOS = 300

def subir_pdf_formato_transferencia(conferencia_id, contenido):
    """Sube el formato oficial de transferencia de derechos de una conferencia."""

    nombre_unico = f'{uuid.uuid4().hex}.pdf'

    ruta = (
        f'conferencias/{conferencia_id}/'
        f'formatos/{nombre_unico}'
    )

    respuesta = obtener_bucket().upload(
        path=ruta,
        file=contenido,
        file_options={
            'content-type': 'application/pdf',
        }
    )

    return respuesta.path


def crear_url_firmada_pdf(ruta, segundos=URL_FIRMADA_EXPIRACION_SEGUNDOS):
    """Genera una URL temporal para ver un PDF del bucket privado."""
    respuesta = obtener_bucket().create_signed_url(ruta, segundos)
    return respuesta['signedURL']

def url_firmada_pdf(ruta, segundos=300):
    """URL temporal para abrir un PDF del bucket privado (expira a los `segundos`)."""

    respuesta = obtener_bucket().create_signed_url(ruta, segundos)
    return respuesta.get('signedURL') or respuesta.get('signedUrl')

def subir_pdf_version_final(articulo_id, numero_entrega, contenido):
    """Sube el PDF final de una entrega y devuelve su ruta."""

    nombre_unico = f'{uuid.uuid4().hex}.pdf'

    ruta = (
        f'articulos/{articulo_id}/'
        f'entregas_finales/{numero_entrega}/'
        f'version_final/{nombre_unico}'
    )

    respuesta = obtener_bucket().upload(
        path=ruta,
        file=contenido,
        file_options={
            'content-type': 'application/pdf',
        }
    )

    return respuesta.path


def subir_pdf_cesion_firmada(articulo_id, numero_entrega, contenido):
    """Sube el formato de transferencia firmado y devuelve su ruta."""

    nombre_unico = f'{uuid.uuid4().hex}.pdf'

    ruta = (
        f'articulos/{articulo_id}/'
        f'entregas_finales/{numero_entrega}/'
        f'cesion_derechos/{nombre_unico}'
    )

    respuesta = obtener_bucket().upload(
        path=ruta,
        file=contenido,
        file_options={
            'content-type': 'application/pdf',
        }
    )

    return respuesta.path
