"""Pruebas de la app `catalogo`."""

import shutil
import tempfile
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from .models import Gorra


def crear_imagen(formato: str = "PNG", tamano: tuple[int, int] = (20, 20)) -> bytes:
    """Genera los bytes de una imagen real.

    Args:
        formato: Formato de Pillow (PNG, JPEG, WEBP, GIF).
        tamano: Ancho y alto en píxeles.

    Returns:
        Contenido del archivo de imagen.
    """
    buffer = BytesIO()
    Image.new("RGB", tamano, "red").save(buffer, format=formato)
    return buffer.getvalue()


class GorraModeloTests(TestCase):
    """Pruebas de validación del modelo `Gorra`."""

    def test_precio_negativo_es_rechazado(self) -> None:
        """Una gorra con precio negativo no pasa `full_clean`."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("-1"))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("precio", ctx.exception.message_dict)

    def test_nombre_vacio_es_rechazado(self) -> None:
        """Una gorra sin nombre no pasa `full_clean`."""
        gorra = Gorra(nombre="", slug="vacia", precio=Decimal("10"))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_precio_cero_y_sin_imagen_son_validos(self) -> None:
        """Precio 0 es válido y la imagen es opcional."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("0"))
        gorra.full_clean()
        gorra.save()
        self.assertEqual(str(gorra), "Gorra")
        self.assertTrue(gorra.activa)


class GorraImagenTests(TestCase):
    """Pruebas de validación y almacenamiento de imágenes."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal para no ensuciar `media/`."""
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.override = override_settings(MEDIA_ROOT=cls.media)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls) -> None:
        """Borra la carpeta media temporal."""
        cls.override.disable()
        shutil.rmtree(cls.media, ignore_errors=True)
        super().tearDownClass()

    def _gorra(self, nombre_archivo: str, contenido: bytes) -> Gorra:
        """Crea una gorra sin guardar, con la imagen indicada."""
        return Gorra(
            nombre="Gorra",
            slug="gorra",
            precio=Decimal("10"),
            imagen=SimpleUploadedFile(nombre_archivo, contenido),
        )

    def test_texto_renombrado_como_jpg_es_rechazado(self) -> None:
        """Un archivo de texto con extensión .jpg no pasa la validación."""
        gorra = self._gorra("falsa.jpg", b"esto no es una imagen")
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("no es una imagen válida", str(ctx.exception))

    def test_archivo_de_mas_de_5_mb_es_rechazado(self) -> None:
        """Un archivo de más de 5 MB se rechaza y el mensaje indica el límite."""
        gorra = self._gorra("grande.png", crear_imagen() + b"0" * (5 * 1024 * 1024 + 1))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("5 MB", str(ctx.exception))

    def test_svg_y_gif_son_rechazados(self) -> None:
        """SVG y GIF no están permitidos aunque el contenido sea válido."""
        casos = [
            ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"),
            ("animada.gif", crear_imagen("GIF")),
        ]
        for nombre, contenido in casos:
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValidationError):
                    self._gorra(nombre, contenido).full_clean()

    def test_lado_mayor_excedido_es_rechazado(self) -> None:
        """Una imagen con lado mayor de 6000 px se rechaza."""
        gorra = self._gorra("enorme.png", crear_imagen("PNG", (6001, 10)))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("6000", str(ctx.exception))

    def test_imagen_valida_se_guarda_sin_nombre_original(self) -> None:
        """El archivo guardado usa gorras/<año>/<mes>/<uuid>.<ext>."""
        gorra = self._gorra("Mi Foto Original.JPG", crear_imagen("JPEG"))
        gorra.full_clean()
        gorra.save()
        self.assertRegex(gorra.imagen.name, r"^gorras/\d{4}/\d{2}/[0-9a-f]{32}\.jpg$")
        self.assertNotIn("Original", gorra.imagen.name)
        gorra.imagen.close()

    def test_gorra_sin_imagen_es_valida(self) -> None:
        """La imagen es opcional."""
        Gorra(nombre="Sin foto", slug="sin-foto", precio=Decimal("5")).full_clean()
