"""Procesamiento de imágenes de la app `catalogo`.

Corrige la orientación, elimina los metadatos (EXIF, incluida la ubicación GPS),
redimensiona y guarda en WebP optimizado.
"""

import logging
from io import BytesIO
from typing import Any

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

logger = logging.getLogger(__name__)

LADO_MAXIMO_IMAGEN_PX = 1200
LADO_MAXIMO_MINIATURA_PX = 400
CALIDAD_WEBP = 85

ERRORES_PILLOW = (
    UnidentifiedImageError,
    OSError,
    SyntaxError,
    ValueError,
    Image.DecompressionBombError,
)


def procesar_imagen(archivo: Any, lado_maximo: int) -> ContentFile:
    """Convierte una imagen a WebP limpio y con tamaño acotado.

    Args:
        archivo: Archivo de imagen legible (con `seek`).
        lado_maximo: Máximo en píxeles del lado mayor; nunca se agranda.

    Returns:
        Un `ContentFile` con la imagen WebP (calidad 85) y sin metadatos.

    Raises:
        UnidentifiedImageError, OSError, SyntaxError, ValueError,
        Image.DecompressionBombError: Si Pillow no puede procesar el archivo.
    """
    archivo.seek(0)
    with Image.open(archivo) as original:
        imagen = ImageOps.exif_transpose(original)
        if imagen.mode not in ("RGB", "RGBA"):
            tiene_alfa = "A" in imagen.getbands() or "transparency" in imagen.info
            imagen = imagen.convert("RGBA" if tiene_alfa else "RGB")
        imagen.thumbnail((lado_maximo, lado_maximo), Image.Resampling.LANCZOS)
        # Se descartan todos los metadatos antes de guardar.
        imagen.info = {}
        buffer = BytesIO()
        imagen.save(buffer, format="WEBP", quality=CALIDAD_WEBP, method=6)
    return ContentFile(buffer.getvalue(), name="imagen.webp")
