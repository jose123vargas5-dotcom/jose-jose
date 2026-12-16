"""Helpers y mixins reutilizables para aislar caché y archivos media en pruebas."""

import shutil
import tempfile
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.core.cache import cache
from django.test import override_settings
from PIL import Image

from catalogo.models import Gorra


def crear_imagen(formato: str = "PNG", tamano: tuple[int, int] = (20, 20)) -> bytes:
    """Genera los bytes de una imagen real.

    Args:
        formato: Formato de Pillow (PNG, JPEG, WEBP, GIF, BMP).
        tamano: Ancho y alto en píxeles.

    Returns:
        Contenido del archivo de imagen.
    """
    buffer = BytesIO()
    Image.new("RGB", tamano, "red").save(buffer, format=formato)
    return buffer.getvalue()


def crear_jpeg_con_exif(tamano: tuple[int, int], orientacion: int = 1) -> bytes:
    """Genera un JPEG con EXIF: fabricante, orientación y ubicación GPS.

    Args:
        tamano: Ancho y alto en píxeles.
        orientacion: Valor EXIF de orientación (1 = normal, 6 = rotada 90°).

    Returns:
        Contenido del archivo JPEG.
    """
    exif = Image.Exif()
    exif[0x010F] = "CamaraDePrueba"
    exif[0x0112] = orientacion
    gps = exif.get_ifd(0x8825)
    gps[1] = "S"
    gps[2] = (33.0, 26.0, 0.0)
    gps[3] = "W"
    gps[4] = (70.0, 39.0, 0.0)
    buffer = BytesIO()
    Image.new("RGB", tamano, "blue").save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def crear_gorras(cantidad: int, activa: bool = True, prefijo: str = "g") -> None:
    """Crea gorras sin imagen de una sola vez.

    Args:
        cantidad: Cuántas gorras crear.
        activa: Si quedan activas.
        prefijo: Prefijo del nombre y del slug.
    """
    Gorra.objects.bulk_create(
        Gorra(
            nombre=f"Gorra {prefijo}{i}",
            slug=f"{prefijo}-{i}",
            precio=Decimal("1000"),
            activa=activa,
        )
        for i in range(cantidad)
    )


def luminancia_relativa(hex_color: str) -> float:
    """Calcula la luminancia relativa WCAG 2.1 de un color `#rrggbb`."""
    valor = hex_color.lstrip("#")
    canales = []
    for inicio in (0, 2, 4):
        srgb = int(valor[inicio : inicio + 2], 16) / 255.0
        if srgb <= 0.03928:
            canales.append(srgb / 12.92)
        else:
            canales.append(((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]


def razon_contraste(color_a: str, color_b: str) -> float:
    """Calcula la razón de contraste WCAG entre dos colores hexadecimales."""
    lum_a = luminancia_relativa(color_a)
    lum_b = luminancia_relativa(color_b)
    claro, oscuro = max(lum_a, lum_b), min(lum_a, lum_b)
    return (claro + 0.05) / (oscuro + 0.05)


class CacheLimpioMixin:
    """Aísla el estado de `django.core.cache` antes y después de cada prueba."""

    def setUp(self) -> None:
        """Limpia la caché antes de ejecutar cada prueba."""
        super().setUp()
        cache.clear()

    def tearDown(self) -> None:
        """Limpia la caché al finalizar cada prueba."""
        cache.clear()
        super().tearDown()


class MediaTemporalMixin(CacheLimpioMixin):
    """Aísla `MEDIA_ROOT` en una carpeta temporal y la limpia entre pruebas."""

    @classmethod
    def setUpClass(cls) -> None:
        """Crea un `MEDIA_ROOT` temporal para la clase de pruebas."""
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.override = override_settings(MEDIA_ROOT=cls.media)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls) -> None:
        """Restaura `MEDIA_ROOT` y elimina la carpeta temporal."""
        cls.override.disable()
        shutil.rmtree(cls.media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self) -> None:
        """Vacía archivos temporales previos y caché antes de cada prueba."""
        super().setUp()
        for ruta in Path(self.media).iterdir():
            if ruta.is_dir():
                shutil.rmtree(ruta, ignore_errors=True)
            else:
                ruta.unlink(missing_ok=True)

    def archivos_en_media(self) -> list[Path]:
        """Lista todos los archivos presentes en la carpeta media temporal."""
        return [p for p in Path(self.media).rglob("*") if p.is_file()]
