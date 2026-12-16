"""Pruebas de modelos, validadores, procesamiento Pillow y ciclo de vida de archivos."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.test import TestCase, override_settings
from PIL import Image

from catalogo import models as modulo_modelos
from catalogo.imagenes import procesar_imagen
from catalogo.models import MENSAJE_PRECIO_CERO, Gorra, ImagenGorra
from catalogo.validators import validar_contenido_imagen

from .helpers import MediaTemporalMixin, crear_imagen, crear_jpeg_con_exif


class _StreamSinSeek:
    """Stream de lectura secuencial sin método `seek` para probar tolerancia."""

    def __init__(self, datos: bytes) -> None:
        self._buf = BytesIO(datos)

    def read(self, tamano: int = -1) -> bytes:
        return self._buf.read(tamano)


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

    def test_precio_cero_inactiva_y_sin_imagen_son_validos(self) -> None:
        """Precio 0 es válido si la gorra está inactiva; la imagen es opcional."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("0"), activa=False)
        gorra.full_clean()
        gorra.save()
        self.assertEqual(str(gorra), "Gorra")
        self.assertFalse(gorra.activa)

    def test_no_se_puede_activar_con_precio_cero(self) -> None:
        """Una gorra activa con precio 0 no pasa `full_clean` y el error está en `activa`."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("0"), activa=True)
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertEqual(ctx.exception.message_dict["activa"], [MENSAJE_PRECIO_CERO])

    def test_save_directo_impide_activar_con_precio_cero(self) -> None:
        """Incluso llamando a `save()` sin `full_clean()`, no se activa con precio 0."""
        gorra = Gorra(nombre="Gorra", slug="gorra-cero-save", precio=Decimal("0"), activa=True)
        with self.assertRaises(ValidationError) as ctx:
            gorra.save()
        self.assertEqual(ctx.exception.message_dict["activa"], [MENSAJE_PRECIO_CERO])
        self.assertFalse(Gorra.objects.filter(slug="gorra-cero-save").exists())

    def test_activa_con_precio_mayor_a_cero_es_valida(self) -> None:
        """Con precio mayor a 0 se puede activar."""
        Gorra(nombre="Gorra", slug="gorra", precio=Decimal("1"), activa=True).full_clean()


class GorraImagenTests(MediaTemporalMixin, TestCase):
    """Pruebas de validación y almacenamiento de imágenes."""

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

    def test_gif_o_bmp_renombrado_como_jpg_es_rechazado_por_formato_interno(self) -> None:
        """Un GIF o BMP renombrado como `.jpg` es rechazado al verificar `imagen.format`."""
        for formato in ("GIF", "BMP"):
            with self.subTest(formato=formato):
                gorra = self._gorra("trampa.jpg", crear_imagen(formato, (30, 30)))
                with self.assertRaises(ValidationError) as ctx:
                    gorra.full_clean()
                self.assertIn("formato permitido", str(ctx.exception))

    def test_archivo_sobre_el_peso_maximo_es_rechazado(self) -> None:
        """Un archivo sobre el peso máximo se rechaza y el mensaje indica el límite."""
        exceso = settings.IMAGEN_PESO_MAXIMO_BYTES + 1
        gorra = self._gorra("grande.png", crear_imagen() + b"0" * exceso)
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn(f"{settings.IMAGEN_PESO_MAXIMO_MB} MB", str(ctx.exception))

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
        """Una imagen con el lado mayor sobre el máximo de entrada se rechaza."""
        lado = settings.IMAGEN_LADO_MAXIMO_PX + 1
        gorra = self._gorra("enorme.png", crear_imagen("PNG", (lado, 10)))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn(str(settings.IMAGEN_LADO_MAXIMO_PX), str(ctx.exception))

    @override_settings(IMAGEN_MAX_PIXELES=10_000)
    def test_pixeles_totales_excedidos_es_rechazado(self) -> None:
        """Una imagen que supera `IMAGEN_MAX_PIXELES` (ancho * alto) es rechazada."""
        gorra = self._gorra("densa.png", crear_imagen("PNG", (150, 150)))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("píxeles totales", str(ctx.exception))

    def test_stream_sin_seek_se_valida_y_procesa_sin_fallar(self) -> None:
        """Streams secuenciales sin `seek()` se validan y convierten a WebP limpiamente."""
        datos = crear_imagen("PNG", (120, 80))
        validar_contenido_imagen(_StreamSinSeek(datos))
        salida = procesar_imagen(_StreamSinSeek(datos), 100)
        with Image.open(BytesIO(salida.read())) as img:
            self.assertEqual(img.format, "WEBP")
            self.assertLessEqual(max(img.size), 100)

    def test_imagen_valida_se_guarda_sin_nombre_original(self) -> None:
        """El archivo guardado usa gorras/<año>/<mes>/<uuid>.<ext>."""
        gorra = self._gorra("Mi Foto Original.JPG", crear_imagen("JPEG"))
        gorra.full_clean()
        gorra.save()
        self.assertRegex(gorra.imagen.name, r"^gorras/\d{4}/\d{2}/[0-9a-f]{32}\.webp$")
        self.assertNotIn("Original", gorra.imagen.name)
        gorra.imagen.close()

    def test_gorra_sin_imagen_es_valida(self) -> None:
        """La imagen es opcional."""
        Gorra(nombre="Sin foto", slug="sin-foto", precio=Decimal("5")).full_clean()


class GorraProcesamientoTests(MediaTemporalMixin, TestCase):
    """Pruebas del procesamiento de imágenes al guardar."""

    def _guardar(self, contenido: bytes, nombre: str = "foto.jpg") -> Gorra:
        """Crea y guarda una gorra con la imagen indicada."""
        gorra = Gorra(
            nombre="Gorra",
            slug=f"gorra-{Gorra.objects.count()}",
            precio=Decimal("10"),
            imagen=SimpleUploadedFile(nombre, contenido),
        )
        gorra.full_clean()
        gorra.save()
        return gorra

    def test_imagen_de_4000_px_queda_en_1200_o_menos(self) -> None:
        """La imagen principal se reduce y la miniatura queda en 400 px o menos."""
        gorra = self._guardar(crear_imagen("JPEG", (4000, 2000)))
        with Image.open(gorra.imagen.path) as img:
            self.assertEqual(img.format, "WEBP")
            self.assertLessEqual(max(img.size), 1200)
        with Image.open(gorra.imagen_miniatura.path) as mini:
            self.assertLessEqual(max(mini.size), 400)

    def test_imagen_guardada_no_tiene_exif_ni_icc(self) -> None:
        """No quedan metadatos EXIF, GPS ni ICC en la imagen ni en la miniatura."""
        contenido = crear_jpeg_con_exif((300, 200))
        with Image.open(BytesIO(contenido)) as origen:
            self.assertTrue(origen.getexif(), "la imagen de prueba debe traer EXIF")
            self.assertTrue(origen.getexif().get_ifd(0x8825), "debe traer GPS")
        gorra = self._guardar(contenido)
        for ruta in (gorra.imagen.path, gorra.imagen_miniatura.path):
            with Image.open(ruta) as img:
                self.assertEqual(len(img.getexif()), 0)
                self.assertNotIn("exif", img.info)
                self.assertNotIn("icc_profile", img.info)

    def test_orientacion_exif_se_corrige(self) -> None:
        """Una foto 300x200 con orientación 6 queda como 200x300."""
        gorra = self._guardar(crear_jpeg_con_exif((300, 200), orientacion=6))
        with Image.open(gorra.imagen.path) as img:
            self.assertEqual(img.size, (200, 300))

    def test_guardar_sin_cambiar_imagen_no_reprocesa(self) -> None:
        """Un segundo `save()` no vuelve a procesar ni cambia los archivos."""
        gorra = self._guardar(crear_imagen("PNG", (500, 500)))
        nombres = (gorra.imagen.name, gorra.imagen_miniatura.name)
        gorra = Gorra.objects.get(pk=gorra.pk)
        with mock.patch.object(modulo_modelos, "procesar_imagen") as procesar:
            gorra.nombre = "Nombre nuevo"
            gorra.save()
        procesar.assert_not_called()
        gorra.refresh_from_db()
        self.assertEqual((gorra.imagen.name, gorra.imagen_miniatura.name), nombres)

    def test_falla_de_pillow_no_guarda_nada(self) -> None:
        """Si Pillow falla se lanza ValidationError, se registra y no se guarda nada."""
        gorra = Gorra(
            nombre="Rota",
            slug="rota",
            precio=Decimal("1"),
            imagen=SimpleUploadedFile("rota.jpg", b"no es imagen"),
        )
        with self.assertLogs("catalogo.models", level="ERROR"):
            with self.assertRaises(ValidationError) as ctx:
                gorra.save()
        self.assertIn("imagen", ctx.exception.message_dict)
        self.assertFalse(Gorra.objects.filter(slug="rota").exists())
        self.assertEqual(self.archivos_en_media(), [])

    def test_falla_en_base_de_datos_limpia_archivos_huerfanos(self) -> None:
        """Si `super().save()` falla tras escribir archivos, no quedan huérfanos en disco."""
        Gorra.objects.create(nombre="Existente", slug="duplicado", precio=Decimal("5000"))
        gorra = Gorra(
            nombre="Nueva",
            slug="duplicado",
            precio=Decimal("5000"),
            imagen=SimpleUploadedFile("nueva.png", crear_imagen("PNG", (200, 200))),
        )
        with self.assertRaises(DatabaseError):
            gorra.save()
        self.assertEqual(self.archivos_en_media(), [])

    def test_imagen_gorra_str_y_save_no_disparan_consulta_extra_de_gorra(self) -> None:
        """`ImagenGorra.__str__` y `save()` no hacen SELECT extra si `gorra` no está cacheada."""
        gorra = Gorra.objects.create(nombre="Gorra Base", slug="gorra-base", precio=Decimal("9990"))
        extra = ImagenGorra(
            gorra_id=gorra.pk,
            orden=1,
            imagen=SimpleUploadedFile("extra.png", crear_imagen("PNG", (200, 200))),
        )
        with self.assertNumQueries(1):
            extra.save()
        recuperada = ImagenGorra.objects.only("id", "gorra_id", "orden").get(pk=extra.pk)
        with self.assertNumQueries(0):
            texto = str(recuperada)
        self.assertIn(f"Gorra #{gorra.pk}", texto)


class GorraCicloDeVidaTests(MediaTemporalMixin, TestCase):
    """Pruebas del borrado de archivos al reemplazar o eliminar."""

    def _guardar(self, slug: str = "gorra") -> Gorra:
        """Crea y guarda una gorra con imagen y miniatura."""
        gorra = Gorra(
            nombre="Gorra",
            slug=slug,
            precio=Decimal("10"),
            imagen=SimpleUploadedFile("foto.png", crear_imagen("PNG", (300, 300))),
        )
        with self.captureOnCommitCallbacks(execute=True):
            gorra.save()
        return gorra

    def test_eliminar_gorra_borra_sus_dos_archivos(self) -> None:
        """Al eliminar la gorra desaparecen la imagen y la miniatura del disco."""
        gorra = self._guardar()
        rutas = [Path(gorra.imagen.path), Path(gorra.imagen_miniatura.path)]
        self.assertTrue(all(r.exists() for r in rutas))
        with self.captureOnCommitCallbacks(execute=True):
            gorra.delete()
        self.assertFalse(any(r.exists() for r in rutas))

    def test_reemplazar_imagen_borra_los_archivos_anteriores(self) -> None:
        """Al reemplazar la imagen se borran la anterior y su miniatura."""
        gorra = self._guardar()
        anteriores = [Path(gorra.imagen.path), Path(gorra.imagen_miniatura.path)]
        gorra.imagen = SimpleUploadedFile("otra.png", crear_imagen("PNG", (200, 200)))
        with self.captureOnCommitCallbacks(execute=True):
            gorra.save()
        self.assertFalse(any(r.exists() for r in anteriores))
        self.assertTrue(Path(gorra.imagen.path).exists())
        self.assertTrue(Path(gorra.imagen_miniatura.path).exists())

    def test_guardar_sin_cambiar_imagen_conserva_los_archivos(self) -> None:
        """Un guardado que no cambia la imagen no borra nada."""
        gorra = self._guardar()
        rutas = [Path(gorra.imagen.path), Path(gorra.imagen_miniatura.path)]
        gorra = Gorra.objects.get(pk=gorra.pk)
        gorra.nombre = "Otro nombre"
        with self.captureOnCommitCallbacks(execute=True):
            gorra.save()
        self.assertTrue(all(r.exists() for r in rutas))

    def test_borrar_gorra_con_archivo_faltante_no_falla(self) -> None:
        """Si un archivo ya no existe, el borrado no falla y queda en el log."""
        gorra = self._guardar()
        Path(gorra.imagen.path).unlink()
        with self.assertLogs("catalogo.signals", level="WARNING"):
            with self.captureOnCommitCallbacks(execute=True):
                gorra.delete()
        self.assertFalse(Gorra.objects.filter(pk=gorra.pk).exists())
