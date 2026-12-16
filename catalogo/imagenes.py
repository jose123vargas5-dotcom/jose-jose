"""Procesamiento de imágenes de la app `catalogo`.

Corrige la orientación, elimina completamente todos los metadatos (EXIF, GPS,
XMP, perfiles ICC), redimensiona y guarda en WebP optimizado.
"""

import logging
import struct
from io import BytesIO
from typing import Any

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .validators import _formato_pillow_permitido, _obtener_stream_buscable, _rebobinar

logger = logging.getLogger(__name__)

LADO_MAXIMO_IMAGEN_PX = 1200
LADO_MAXIMO_MINIATURA_PX = 400
CALIDAD_WEBP = 85

ERRORES_PILLOW = (
    UnidentifiedImageError,
    OSError,
    EOFError,
    struct.error,
    SyntaxError,
    ValueError,
    MemoryError,
    Image.DecompressionBombError,
)


def procesar_imagen(archivo: Any, lado_maximo: int) -> ContentFile:
    """Convierte una imagen a WebP limpio y con tamaño acotado.

    Args:
        archivo: Archivo de imagen legible (con o sin `seek`).
        lado_maximo: Máximo en píxeles del lado mayor; nunca se agranda.

    Returns:
        Un `ContentFile` con la imagen WebP (calidad 85) y sin metadatos.

    Raises:
        UnidentifiedImageError, OSError, EOFError, struct.error, SyntaxError,
        ValueError, MemoryError, Image.DecompressionBombError: Si Pillow no
        puede procesar el archivo o excede los límites configurados.
    """
    stream, es_copia = _obtener_stream_buscable(archivo)
    try:
        stream.seek(0)
        with Image.open(stream) as original:
            if not _formato_pillow_permitido(original.format):
                raise ValueError(f"Formato de imagen no permitido: {original.format!r}")
            ancho, alto = original.size
            max_pixeles = getattr(settings, "IMAGEN_MAX_PIXELES", 48_000_000)
            if ancho <= 0 or alto <= 0 or ancho * alto > max_pixeles:
                raise ValueError("Dimensiones o píxeles totales fuera de límite.")

            imagen = ImageOps.exif_transpose(original)
            if imagen.mode not in ("RGB", "RGBA"):
                tiene_alfa = "A" in imagen.getbands() or "transparency" in imagen.info
                imagen = imagen.convert("RGBA" if tiene_alfa else "RGB")
            imagen.thumbnail((lado_maximo, lado_maximo), Image.Resampling.LANCZOS)

            # Copia de píxeles puros para descartar EXIF, GPS, XMP e ICC por completo.
            limpia = Image.new(imagen.mode, imagen.size)
            limpia.paste(imagen)
            buffer = BytesIO()
            limpia.save(buffer, format="WEBP", quality=CALIDAD_WEBP, method=6)
    finally:
        if not es_copia:
            _rebobinar(archivo)
    return ContentFile(buffer.getvalue(), name="imagen.webp")
