"""Validadores de imágenes subidas para la app `catalogo`.

No se confía en la extensión ni en el tipo MIME declarado por el navegador:
el contenido real se comprueba abriendo el archivo con Pillow.
"""

from pathlib import PurePath
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


def validar_extension(archivo: Any) -> None:
    """Valida que la extensión del archivo esté permitida.

    Args:
        archivo: Archivo subido (con atributo `name`).

    Raises:
        ValidationError: Si la extensión no está entre los formatos permitidos.
    """
    extension = PurePath(archivo.name).suffix.lower().lstrip(".")
    if extension not in settings.IMAGEN_FORMATOS_PERMITIDOS:
        permitidos = ", ".join(settings.IMAGEN_FORMATOS_PERMITIDOS).upper()
        raise ValidationError(
            f"Este tipo de archivo no está permitido. Formatos aceptados: {permitidos}.",
            code="extension_invalida",
        )


def validar_peso(archivo: Any) -> None:
    """Valida que el archivo no supere el peso máximo.

    Args:
        archivo: Archivo subido (con atributo `size`).

    Raises:
        ValidationError: Si el archivo pesa más del máximo permitido.
    """
    if archivo.size > settings.IMAGEN_PESO_MAXIMO_BYTES:
        raise ValidationError(
            f"La imagen pesa más de {settings.IMAGEN_PESO_MAXIMO_MB} MB. "
            "Elige una imagen más liviana.",
            code="peso_excedido",
        )


def validar_contenido_imagen(archivo: Any) -> None:
    """Valida que el contenido sea realmente una imagen y no sea gigante.

    Abre el archivo con Pillow y llama a `verify()`. Luego comprueba que el
    lado mayor no supere el máximo permitido.

    Args:
        archivo: Archivo subido, legible y con `seek`.

    Raises:
        ValidationError: Si el archivo no es una imagen válida o es demasiado grande.
    """
    mensaje_invalida = (
        "El archivo no es una imagen válida. Sube una foto en formato JPG, PNG o WEBP."
    )
    try:
        archivo.seek(0)
        with Image.open(archivo) as imagen:
            imagen.verify()
        archivo.seek(0)
        # verify() deja la imagen inutilizable; se reabre solo para leer el tamaño.
        with Image.open(archivo) as imagen:
            ancho, alto = imagen.size
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError,
            Image.DecompressionBombError) as exc:
        raise ValidationError(mensaje_invalida, code="imagen_invalida") from exc
    finally:
        archivo.seek(0)

    maximo = settings.IMAGEN_LADO_MAXIMO_PX
    if max(ancho, alto) > maximo:
        raise ValidationError(
            f"La imagen es demasiado grande. El lado mayor no puede pasar de {maximo} píxeles.",
            code="dimensiones_excedidas",
        )
