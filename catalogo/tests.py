"""Pruebas de la app `catalogo`."""

import shutil
import tempfile
from pathlib import Path
from unittest import mock
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import models as modulo_modelos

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


class GorraProcesamientoTests(TestCase):
    """Pruebas del procesamiento de imágenes al guardar."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal."""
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

    def test_imagen_guardada_no_tiene_exif(self) -> None:
        """No quedan metadatos EXIF ni GPS en la imagen ni en la miniatura."""
        contenido = crear_jpeg_con_exif((300, 200))
        with Image.open(BytesIO(contenido)) as origen:
            self.assertTrue(origen.getexif(), "la imagen de prueba debe traer EXIF")
            self.assertTrue(origen.getexif().get_ifd(0x8825), "debe traer GPS")
        gorra = self._guardar(contenido)
        for ruta in (gorra.imagen.path, gorra.imagen_miniatura.path):
            with Image.open(ruta) as img:
                self.assertEqual(len(img.getexif()), 0)
                self.assertNotIn("exif", img.info)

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
        self.assertEqual(list(Path(self.media).rglob("*.*")), [])


class GorraCicloDeVidaTests(TestCase):
    """Pruebas del borrado de archivos al reemplazar o eliminar."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal."""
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


class GorraAdminTests(TestCase):
    """Pruebas del admin: crear, editar, desactivar y mensajes de error."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal."""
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

    def setUp(self) -> None:
        """Inicia sesión como administrador."""
        usuario = get_user_model().objects.create_superuser("admin", "a@a.cl", "clave-segura-123")
        self.client.force_login(usuario)

    def _datos(self, **extra: object) -> dict[str, object]:
        """Datos mínimos del formulario de una gorra."""
        datos: dict[str, object] = {
            "nombre": "Gorra Roja",
            "slug": "gorra-roja",
            "precio": "9990",
            "activa": "on",
        }
        datos.update(extra)
        return datos

    def test_crear_editar_y_desactivar_desde_el_admin(self) -> None:
        """Se puede crear con imagen, editar el precio y desactivar la gorra."""
        imagen = SimpleUploadedFile("roja.png", crear_imagen("PNG", (500, 400)))
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(reverse("admin:catalogo_gorra_add"), self._datos(imagen=imagen))
        self.assertEqual(r.status_code, 302)
        gorra = Gorra.objects.get(slug="gorra-roja")
        self.assertTrue(gorra.imagen_miniatura)

        url = reverse("admin:catalogo_gorra_change", args=[gorra.pk])
        r = self.client.get(url)
        self.assertContains(r, "Miniatura de Gorra Roja")

        r = self.client.post(url, self._datos(precio="12990"))
        self.assertEqual(r.status_code, 302)
        gorra.refresh_from_db()
        self.assertEqual(gorra.precio, Decimal("12990"))

        r = self.client.post(url, self._datos(precio="12990", activa=""))
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)

    def test_activa_se_edita_desde_la_lista(self) -> None:
        """La lista permite marcar o desmarcar `activa` sin abrir la gorra."""
        gorra = Gorra.objects.create(nombre="A", slug="a", precio=Decimal("1"))
        r = self.client.get(reverse("admin:catalogo_gorra_changelist"))
        self.assertContains(r, 'name="form-0-activa"')
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "_save": "Guardar",
        }
        self.client.post(reverse("admin:catalogo_gorra_changelist"), datos)
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)

    def test_mensajes_de_error_de_imagen(self) -> None:
        """Cada imagen inválida muestra un error en español dentro del formulario."""
        lado = settings.IMAGEN_LADO_MAXIMO_PX + 1
        casos = {
            "texto": SimpleUploadedFile("falsa.jpg", b"texto"),
            "gif": SimpleUploadedFile("a.gif", crear_imagen("GIF")),
            "pesada": SimpleUploadedFile(
                "p.png", crear_imagen() + b"0" * (settings.IMAGEN_PESO_MAXIMO_BYTES + 1)
            ),
            "enorme": SimpleUploadedFile("e.png", crear_imagen("PNG", (lado, 10))),
        }
        for nombre, archivo in casos.items():
            with self.subTest(caso=nombre):
                r = self.client.post(
                    reverse("admin:catalogo_gorra_add"), self._datos(imagen=archivo)
                )
                self.assertEqual(r.status_code, 200)
                errores = r.context["adminform"].form.errors.get("imagen")
                self.assertTrue(errores)
                self.assertFalse(Gorra.objects.exists())
