"""Validadores de imágenes subidas para la app `catalogo`.

No se confía en la extensión ni en el tipo MIME declarado por el navegador:
el contenido real y el formato interno se comprueban abriendo el archivo con Pillow.
"""

import struct
from io import BytesIO
from pathlib import PurePath
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ERRORES_VALIDACION_PILLOW = (
    UnidentifiedImageError,
    OSError,
    EOFError,
    struct.error,
    SyntaxError,
    ValueError,
    MemoryError,
    Image.DecompressionBombError,
)


def _rebobinar(archivo: Any) -> bool:
    """Intenta rebobinar un archivo al byte 0 sin fallar si no soporta `seek`.

    Args:
        archivo: Stream o archivo subido.

    Returns:
        `True` si el stream quedó en la posición 0, `False` si no soporta `seek`.
    """
    metodo_seek = getattr(archivo, "seek", None)
    if not callable(metodo_seek):
        return False
    try:
        metodo_seek(0)
    except (OSError, ValueError, AttributeError):
        return False
    return True


def _obtener_stream_buscable(archivo: Any) -> tuple[Any, bool]:
    """Devuelve un stream con `seek(0)` listo para lectura por Pillow.

    Si el archivo original no soporta `seek`, lee sus bytes en memoria acotado
    al peso máximo configurado para evitar agotamiento de RAM.

    Args:
        archivo: Archivo o stream recibido.

    Returns:
        Tupla `(stream, es_copia)` indicando si se creó un `BytesIO` auxiliar.
    """
    if _rebobinar(archivo):
        return archivo, False
    limite = getattr(settings, "IMAGEN_PESO_MAXIMO_BYTES", 10 * 1024 * 1024) + 1
    datos = archivo.read(limite)
    if isinstance(datos, str):
        datos = datos.encode("utf-8", errors="ignore")
    return BytesIO(datos), True


def _formato_pillow_permitido(formato: str | None) -> bool:
    """Verifica que el formato interno detectado por Pillow esté permitido.

    Normaliza `JPEG` y `JPG` como equivalentes.

    Args:
        formato: Cadena `Image.format` devuelta por Pillow.

    Returns:
        `True` si el formato está habilitado en `settings.IMAGEN_FORMATOS_PERMITIDOS`.
    """
    if not formato:
        return False
    canonico = formato.strip().lower()
    if canonico == "jpeg":
        canonico = "jpg"
    permitidos = {
        "jpg" if item.strip().lower() == "jpeg" else item.strip().lower()
        for item in settings.IMAGEN_FORMATOS_PERMITIDOS
    }
    return canonico in permitidos


def validar_extension(archivo: Any) -> None:
    """Valida que la extensión del archivo esté permitida.

    Args:
        archivo: Archivo subido (con atributo `name`).

    Raises:
        ValidationError: Si la extensión no está entre los formatos permitidos.
    """
    nombre = getattr(archivo, "name", "") or ""
    extension = PurePath(nombre).suffix.lower().lstrip(".")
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
        ValidationError: Si el archivo pesa más del máximo permitido o no se puede leer.
    """
    try:
        tamano = archivo.size
    except (OSError, ValueError, AttributeError) as exc:
        raise ValidationError(
            "No pudimos leer el tamaño del archivo. Prueba con otra foto.",
            code="imagen_invalida",
        ) from exc

    if tamano > settings.IMAGEN_PESO_MAXIMO_BYTES:
        raise ValidationError(
            f"La imagen pesa más de {settings.IMAGEN_PESO_MAXIMO_MB} MB. "
            "Elige una imagen más liviana.",
            code="peso_excedido",
        )


def validar_contenido_imagen(archivo: Any) -> None:
    """Valida que el contenido sea realmente una imagen permitida y acotada.

    Abre el archivo con Pillow, ejecuta `verify()`, comprueba que el formato
    interno coincida con `IMAGEN_FORMATOS_PERMITIDOS` y verifica tanto el lado
    mayor como el total de píxeles (`ancho * alto`).

    Args:
        archivo: Archivo subido o stream legible (con o sin `seek`).

    Raises:
        ValidationError: Si el archivo es inválido, corrupto, de formato no
            permitido o excede los límites de dimensiones/píxeles.
    """
    mensaje_invalida = (
        "El archivo no es una imagen válida. Sube una foto en formato JPG, PNG o WEBP."
    )
    stream = archivo
    es_copia = False
    try:
        stream, es_copia = _obtener_stream_buscable(archivo)
        stream.seek(0)
        with Image.open(stream) as imagen:
            imagen.verify()
        stream.seek(0)
        # verify() deja la imagen inutilizable; se reabre para leer formato y tamaño.
        with Image.open(stream) as imagen:
            formato_real = imagen.format
            ancho, alto = imagen.size
    except ERRORES_VALIDACION_PILLOW as exc:
        raise ValidationError(mensaje_invalida, code="imagen_invalida") from exc
    finally:
        if not es_copia:
            _rebobinar(archivo)

    if not _formato_pillow_permitido(formato_real):
        permitidos = ", ".join(settings.IMAGEN_FORMATOS_PERMITIDOS).upper()
        raise ValidationError(
            f"El contenido del archivo no corresponde a un formato permitido ({permitidos}).",
            code="formato_no_permitido",
        )

    if ancho <= 0 or alto <= 0:
        raise ValidationError(mensaje_invalida, code="imagen_invalida")

    maximo = settings.IMAGEN_LADO_MAXIMO_PX
    if max(ancho, alto) > maximo:
        raise ValidationError(
            f"La imagen es demasiado grande. El lado mayor no puede pasar de {maximo} píxeles.",
            code="dimensiones_excedidas",
        )

    max_pixeles = settings.IMAGEN_MAX_PIXELES
    if ancho * alto > max_pixeles:
        raise ValidationError(
            f"La imagen supera el máximo de {max_pixeles:,} píxeles totales. "
            "Elige una foto de menor resolución.",
            code="pixeles_excedidos",
        )
