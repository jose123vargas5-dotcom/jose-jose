"""Pruebas de la app `catalogo`."""

import re
import shutil
import tempfile
from pathlib import Path
from unittest import mock
from decimal import Decimal
from io import BytesIO

from django.apps import apps
from django.conf import settings
from django.contrib import admin as dj_admin
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import models as modulo_modelos

from .models import MENSAJE_PRECIO_CERO, Gorra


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

    def test_activa_con_precio_mayor_a_cero_es_valida(self) -> None:
        """Con precio mayor a 0 se puede activar."""
        Gorra(nombre="Gorra", slug="gorra", precio=Decimal("1"), activa=True).full_clean()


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
            "form-0-nombre": "A2",
            "form-0-precio": "2500",
            "_save": "Guardar",
        }
        self.client.post(reverse("admin:catalogo_gorra_changelist"), datos)
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)
        self.assertEqual(gorra.nombre, "A2")
        self.assertEqual(gorra.precio, Decimal("2500"))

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


class CatalogoUrlsTests(TestCase):
    """Pruebas de las URLs del catálogo."""

    def test_lista_resuelve(self) -> None:
        """`reverse("catalogo:lista")` resuelve a la raíz del sitio."""
        self.assertEqual(reverse("catalogo:lista"), "/")


class CatalogoListaTests(TestCase):
    """Pruebas de la vista con paginación."""

    def test_con_13_gorras_hay_dos_paginas(self) -> None:
        """13 gorras activas dan 2 páginas: 12 y 1."""
        crear_gorras(13)
        r1 = self.client.get(reverse("catalogo:lista"))
        r2 = self.client.get(reverse("catalogo:lista"), {"page": 2})
        self.assertEqual(r1.context["page_obj"].paginator.num_pages, 2)
        self.assertEqual(len(r1.context["gorras"]), 12)
        self.assertEqual(len(r2.context["gorras"]), 1)

    def test_solo_se_listan_gorras_activas(self) -> None:
        """Las gorras desactivadas no aparecen."""
        crear_gorras(2)
        crear_gorras(3, activa=False, prefijo="x")
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(len(r.context["gorras"]), 2)
        self.assertNotContains(r, "Gorra x0")

    def test_orden_explicito_mas_nuevas_primero(self) -> None:
        """El orden es por fecha descendente y, si empatan, por id descendente."""
        crear_gorras(3)
        r = self.client.get(reverse("catalogo:lista"))
        ids = [g.id for g in r.context["gorras"]]
        self.assertEqual(ids, sorted(ids, reverse=True))

    def test_numero_de_consultas_es_constante(self) -> None:
        """Las consultas no crecen con la cantidad de gorras."""
        crear_gorras(1)
        with self.assertNumQueries(2):
            self.client.get(reverse("catalogo:lista"))
        crear_gorras(12, prefijo="m")
        with self.assertNumQueries(2):
            self.client.get(reverse("catalogo:lista"))
        crear_gorras(30, prefijo="z")
        with self.assertNumQueries(2):
            self.client.get(reverse("catalogo:lista"), {"page": 2})

    def test_catalogo_vacio_responde_200(self) -> None:
        """Sin gorras se muestra un mensaje amable, no un error."""
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "no hay gorras disponibles")


class ErroresDeNavegacionTests(TestCase):
    """Pruebas de páginas inexistentes y plantillas de error."""

    def setUp(self) -> None:
        """Crea gorras suficientes para tener 2 páginas."""
        crear_gorras(13)

    def test_page_invalida_responde_404_y_no_500(self) -> None:
        """`?page=abc` y `?page=999` responden 404 propio, nunca 500."""
        for valor in ("abc", "999", "0", "-1"):
            with self.subTest(page=valor):
                r = self.client.get(reverse("catalogo:lista"), {"page": valor})
                self.assertEqual(r.status_code, 404)
                self.assertContains(r, "No encontramos esa página", status_code=404)

    def test_page_ultima_es_valida(self) -> None:
        """`?page=last` y la última página numérica responden 200."""
        for valor in ("last", "2"):
            with self.subTest(page=valor):
                r = self.client.get(reverse("catalogo:lista"), {"page": valor})
                self.assertEqual(r.status_code, 200)

    def test_404_y_500_no_muestran_detalles_tecnicos(self) -> None:
        """Las plantillas de error no filtran trazas ni nombres internos."""
        r404 = self.client.get("/no-existe/")
        self.assertEqual(r404.status_code, 404)
        self.client.raise_request_exception = False
        with mock.patch(
            "catalogo.views.GorraListView.get_queryset",
            side_effect=RuntimeError("secreto-interno"),
        ):
            with self.assertLogs("django.request", level="ERROR"):
                r500 = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r500.status_code, 500)
        self.assertContains(r500, "Algo salió mal", status_code=500)
        for r in (r404, r500):
            texto = r.content.decode()
            for prohibido in ("Traceback", "secreto-interno", "RuntimeError", "Django"):
                self.assertNotIn(prohibido, texto)


class CargaMultipleTests(TestCase):
    """Pruebas de la vista de carga múltiple del admin."""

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
        for p in Path(self.media).iterdir():
            shutil.rmtree(p, ignore_errors=True)
        self.url = reverse("admin:catalogo_gorra_carga_multiple")
        usuario = get_user_model().objects.create_superuser("admin", "a@a.cl", "clave-segura-123")
        self.client.force_login(usuario)

    def _enviar(self, archivos: list[SimpleUploadedFile]):
        """Envía archivos a la vista y ejecuta los callbacks de commit."""
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"archivos": archivos}, follow=True)

    def _archivos_en_media(self) -> list[Path]:
        """Lista los archivos que hay en la carpeta media temporal."""
        return [p for p in Path(self.media).rglob("*") if p.is_file()]

    def _mensajes(self, respuesta) -> list[str]:
        """Textos de los mensajes mostrados."""
        return [str(m) for m in respuesta.context["messages"]]

    def test_tres_validos_crean_tres_gorras_inactivas(self) -> None:
        """Cada archivo válido crea una gorra inactiva con imagen y miniatura."""
        r = self._enviar([
            SimpleUploadedFile(f"gorra_{i}-azul.png", crear_imagen("PNG", (300, 200)))
            for i in range(3)
        ])
        self.assertEqual(Gorra.objects.count(), 3)
        for g in Gorra.objects.all():
            self.assertFalse(g.activa)
            self.assertEqual(g.precio, 0)
            self.assertTrue(g.imagen and g.imagen_miniatura)
        self.assertTrue(Gorra.objects.filter(nombre="gorra 0 azul").exists())
        self.assertIn("activa__exact=0", r.redirect_chain[-1][0])
        self.assertEqual(len(self._archivos_en_media()), 6)

    def test_un_truncado_se_rechaza_sin_afectar_a_los_demas(self) -> None:
        """Dos válidos y uno truncado: se cargan 2, se rechaza 1 y no hay error."""
        roto = crear_imagen("JPEG", (400, 400))[:200]
        r = self._enviar([
            SimpleUploadedFile("a.png", crear_imagen("PNG")),
            SimpleUploadedFile("roto.jpg", roto),
            SimpleUploadedFile("b.png", crear_imagen("PNG")),
        ])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Gorra.objects.count(), 2)
        self.assertTrue(any(m.startswith("roto.jpg: no se cargó") for m in self._mensajes(r)))
        self.assertEqual(len(self._archivos_en_media()), 4)

    def test_mismo_nombre_da_slugs_distintos(self) -> None:
        """Dos archivos con el mismo nombre generan slugs únicos."""
        self._enviar([
            SimpleUploadedFile("roja.png", crear_imagen("PNG")),
            SimpleUploadedFile("roja.png", crear_imagen("PNG")),
        ])
        self.assertEqual(
            sorted(Gorra.objects.values_list("slug", flat=True)), ["roja", "roja-2"]
        )

    def test_mas_de_diez_se_rechaza_completo(self) -> None:
        """Más de 10 archivos no carga ninguno."""
        self._enviar([SimpleUploadedFile(f"{i}.png", crear_imagen("PNG")) for i in range(settings.CARGA_MULTIPLE_MAX_ARCHIVOS + 1)])
        self.assertEqual(Gorra.objects.count(), 0)

    def test_usuario_sin_permiso_no_puede_usarla(self) -> None:
        """Un staff sin permiso de agregar gorras recibe 403 y no crea nada."""
        self.client.logout()
        staff = get_user_model().objects.create_user("staff", "s@s.cl", "clave-segura-123", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        r = self.client.post(self.url, {"archivos": [SimpleUploadedFile("a.png", crear_imagen("PNG"))]})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Gorra.objects.count(), 0)

    def test_mismo_nombre_en_el_envio_y_slug_ya_usado(self) -> None:
        """Con un slug ya usado en la base, los del envío siguen -2, -3."""
        Gorra.objects.create(nombre="Roja", slug="roja", precio=Decimal("1"))
        self._enviar([
            SimpleUploadedFile("Roja.png", crear_imagen("PNG")),
            SimpleUploadedFile("roja.png", crear_imagen("PNG")),
        ])
        slugs = sorted(Gorra.objects.values_list("slug", flat=True))
        self.assertEqual(slugs, ["roja", "roja-2", "roja-3"])
        self.assertEqual(len(set(slugs)), 3)

    def test_nombre_y_precio_editables_en_la_lista(self) -> None:
        """El formulario de la lista guarda nombre y precio nuevos en la base."""
        self.assertEqual(
            dj_admin.site._registry[Gorra].list_editable, ("nombre", "precio", "activa")
        )
        gorra = Gorra.objects.create(nombre="Vieja", slug="vieja", precio=Decimal("1"), activa=False)
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "form-0-nombre": "Nueva",
            "form-0-precio": "4990",
            "form-0-activa": "on",
            "_save": "Guardar",
        }
        self.client.post(reverse("admin:catalogo_gorra_changelist"), datos)
        gorra.refresh_from_db()
        self.assertEqual(gorra.nombre, "Nueva")
        self.assertEqual(gorra.precio, Decimal("4990"))
        self.assertTrue(gorra.activa)


class AjusteAdminTests(TestCase):
    """Pruebas del ajuste del admin: precio 0, textos de ayuda, nombre y permisos."""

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
        """Inicia sesión como superusuario."""
        self.superusuario = get_user_model().objects.create_superuser(
            "admin", "a@a.cl", "clave-segura-123"
        )
        self.client.force_login(self.superusuario)

    def _datos_lista(self, gorra: Gorra, **extra: str) -> dict[str, str]:
        """Datos del formulario de la lista del admin para una gorra."""
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "form-0-nombre": gorra.nombre,
            "form-0-precio": str(gorra.precio),
            "_save": "Guardar",
        }
        datos.update(extra)
        return datos

    def test_formulario_no_activa_con_precio_cero(self) -> None:
        """El formulario de la gorra muestra el mensaje y no guarda."""
        r = self.client.post(
            reverse("admin:catalogo_gorra_add"),
            {"nombre": "Cero", "slug": "cero", "precio": "0", "activa": "on"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        self.assertEqual(Gorra.objects.count(), 0)

    def test_formulario_permite_precio_cero_inactiva(self) -> None:
        """Precio 0 con la gorra inactiva sí se guarda."""
        r = self.client.post(
            reverse("admin:catalogo_gorra_add"),
            {"nombre": "Cero", "slug": "cero", "precio": "0"},
        )
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Gorra.objects.get(slug="cero").activa)

    def test_lista_no_activa_con_precio_cero(self) -> None:
        """Desde la lista no se puede activar una gorra con precio 0."""
        gorra = Gorra.objects.create(nombre="A", slug="a", precio=Decimal("0"), activa=False)
        r = self.client.post(
            reverse("admin:catalogo_gorra_changelist"),
            self._datos_lista(gorra, **{"form-0-activa": "on"}),
        )
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)

    def test_lista_no_deja_en_cero_una_gorra_activa(self) -> None:
        """Desde la lista tampoco se puede bajar a 0 el precio de una gorra activa."""
        gorra = Gorra.objects.create(nombre="A", slug="a", precio=Decimal("5"), activa=True)
        r = self.client.post(
            reverse("admin:catalogo_gorra_changelist"),
            self._datos_lista(gorra, **{"form-0-precio": "0", "form-0-activa": "on"}),
        )
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        gorra.refresh_from_db()
        self.assertEqual(gorra.precio, Decimal("5"))

    def test_nombre_visible_de_la_app(self) -> None:
        """La app se muestra como "Catálogo" en el admin."""
        self.assertEqual(apps.get_app_config("catalogo").verbose_name, "Catálogo")
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "Catálogo")

    def test_ayuda_de_imagen_lee_settings(self) -> None:
        """El campo imagen explica formatos, peso y tamaño máximos desde settings."""
        r = self.client.get(reverse("admin:catalogo_gorra_add"))
        campo = r.context["adminform"].form.fields["imagen"]
        for formato in settings.IMAGEN_FORMATOS_PERMITIDOS:
            self.assertIn(formato.upper(), campo.help_text)
        self.assertIn(f"{settings.IMAGEN_PESO_MAXIMO_MB} MB", campo.help_text)
        self.assertIn(str(settings.IMAGEN_LADO_MAXIMO_PX), campo.help_text)
        with override_settings(IMAGEN_PESO_MAXIMO_MB=3):
            r = self.client.get(reverse("admin:catalogo_gorra_add"))
            self.assertIn("3 MB", r.context["adminform"].form.fields["imagen"].help_text)

    def _apps_de_permisos(self, campo) -> set[str]:
        """Apps a las que pertenecen los permisos ofrecidos por un campo."""
        return {p.content_type.app_label for p in campo.queryset}

    def test_grupos_solo_ofrecen_permisos_del_catalogo(self) -> None:
        """El formulario de Grupos no ofrece permisos de otras apps."""
        r = self.client.get(reverse("admin:auth_group_add"))
        campo = r.context["adminform"].form.fields["permissions"]
        self.assertEqual(self._apps_de_permisos(campo), {"catalogo"})
        self.assertTrue(campo.queryset.exists())

    def test_usuarios_solo_ofrecen_permisos_del_catalogo(self) -> None:
        """El formulario de Usuarios no ofrece permisos de otras apps."""
        r = self.client.get(
            reverse("admin:auth_user_change", args=[self.superusuario.pk])
        )
        campo = r.context["adminform"].form.fields["user_permissions"]
        self.assertEqual(self._apps_de_permisos(campo), {"catalogo"})
        self.assertTrue(campo.queryset.exists())

    def test_superusuario_sigue_gestionando_usuarios_y_grupos(self) -> None:
        """El superusuario accede a las listas y formularios de Usuarios y Grupos."""
        for nombre, args in (
            ("admin:auth_user_changelist", []),
            ("admin:auth_group_changelist", []),
            ("admin:auth_user_add", []),
            ("admin:auth_group_add", []),
            ("admin:auth_user_change", [self.superusuario.pk]),
        ):
            with self.subTest(vista=nombre):
                self.assertEqual(self.client.get(reverse(nombre, args=args)).status_code, 200)

    def test_staff_con_permisos_del_catalogo_no_gestiona_usuarios_ni_grupos(self) -> None:
        """Un staff con permisos solo de catálogo no puede crear usuarios ni grupos."""
        staff = get_user_model().objects.create_user(
            "staff", "s@s.cl", "clave-segura-123", is_staff=True
        )
        staff.user_permissions.set(Permission.objects.filter(content_type__app_label="catalogo"))
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("admin:auth_group_add")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 403)


class CatalogoEstaticosTests(TestCase):
    """Pruebas de archivos estáticos y carga de Bootstrap y estilos propios."""

    def test_archivos_estaticos_se_encuentran(self) -> None:
        """`findstatic` encuentra la hoja de estilos y el marcador de posición."""
        for ruta in ("catalogo/css/estilos.css", "catalogo/img/sin-imagen.webp"):
            with self.subTest(ruta=ruta):
                encontrado = finders.find(ruta)
                self.assertIsNotNone(encontrado)
                self.assertTrue(Path(encontrado).is_file())

    def test_base_carga_bootstrap_con_sri_y_estilos_despues(self) -> None:
        """`base.html` carga Bootstrap 5.3.9 por CDN con SRI antes de `estilos.css`."""
        html = render_to_string("base.html")
        bootstrap_url = (
            "https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/css/bootstrap.min.css"
        )
        sri = (
            "sha384-yEPZ7jP9S0QKiUQ0m3jjsO4ProIW7wvR9gXkI7JOGa2XVsw53Yke2bsdkBbjmmiX"
        )
        self.assertIn(bootstrap_url, html)
        self.assertIn(f'integrity="{sri}"', html)
        self.assertIn('crossorigin="anonymous"', html)
        self.assertIn("catalogo/css/estilos.css", html)
        self.assertLess(
            html.index(bootstrap_url),
            html.index("catalogo/css/estilos.css"),
        )


class PlantillaBaseTests(TestCase):
    """Pruebas de la plantilla base, mensajes Bootstrap y 404/500."""

    def test_base_incluye_viewport_y_bloques(self) -> None:
        """`base.html` define viewport y los bloques `title`, `extra_head` y `content`."""
        fuente = (settings.BASE_DIR / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn('name="viewport"', fuente)
        for etiqueta in ("{% load static %}", "{% block title %}", "{% block extra_head %}", "{% block content %}"):
            self.assertIn(etiqueta, fuente)

    def test_mensajes_exito_y_error_se_ven_como_alertas_bootstrap(self) -> None:
        """Mensajes de éxito y error se muestran como `alert-success` y `alert-danger` con `role="alert"`."""
        request = RequestFactory().get(reverse("catalogo:lista"))
        request.session = {}
        request._messages = FallbackStorage(request)
        messages.success(request, "Operación exitosa.")
        messages.error(request, "Ocurrió un error.")

        html = render_to_string("base.html", request=request)
        self.assertIn('<div class="alert alert-success" role="alert">Operación exitosa.</div>', html)
        self.assertIn('<div class="alert alert-danger" role="alert">Ocurrió un error.</div>', html)

    def test_links_aparecen_solo_en_base_y_500(self) -> None:
        """Los `<link>` de Bootstrap y `estilos.css` están únicamente en `base.html` y `500.html`."""
        carpetas = (
            settings.BASE_DIR / "templates",
            settings.BASE_DIR / "catalogo" / "templates",
        )
        con_links: set[str] = set()
        for carpeta in carpetas:
            for archivo in carpeta.rglob("*.html"):
                texto = archivo.read_text(encoding="utf-8")
                if "<link" in texto or "bootstrap" in texto or "estilos.css" in texto:
                    con_links.add(archivo.relative_to(settings.BASE_DIR).as_posix())
        self.assertEqual(con_links, {"templates/base.html", "templates/500.html"})

    def test_500_se_renderiza_sin_extender_y_contiene_links(self) -> None:
        """`500.html` es autocontenida, no depende del contexto y carga Bootstrap antes de `estilos.css`."""
        fuente = (settings.BASE_DIR / "templates" / "500.html").read_text(encoding="utf-8")
        for prohibido in ("{% extends", "{% url", "messages"):
            self.assertNotIn(prohibido, fuente)

        html = render_to_string("500.html")
        bootstrap_url = (
            "https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/css/bootstrap.min.css"
        )
        self.assertIn(bootstrap_url, html)
        self.assertIn('crossorigin="anonymous"', html)
        self.assertIn("catalogo/css/estilos.css", html)
        self.assertLess(html.index(bootstrap_url), html.index("catalogo/css/estilos.css"))
        self.assertIn("Algo salió mal", html)

    def test_lista_y_404_extienden_base(self) -> None:
        """La lista y el 404 extienden `base.html`; el 500 no."""
        r_lista = self.client.get(reverse("catalogo:lista"))
        self.assertTemplateUsed(r_lista, "base.html")
        self.assertTemplateUsed(r_lista, "catalogo/lista.html")

        r_404 = self.client.get("/no-existe/")
        self.assertEqual(r_404.status_code, 404)
        self.assertTemplateUsed(r_404, "base.html")
        self.assertTemplateUsed(r_404, "404.html")

        self.client.raise_request_exception = False
        with mock.patch(
            "catalogo.views.GorraListView.get_queryset",
            side_effect=RuntimeError("falla-simulada"),
        ):
            with self.assertLogs("django.request", level="ERROR"):
                r_500 = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r_500.status_code, 500)
        self.assertTemplateUsed(r_500, "500.html")
        self.assertTemplateNotUsed(r_500, "base.html")


class CssPropioTests(TestCase):
    """Pruebas del CSS propio, variables en `:root`, prefijos y ausencia de estilos inline."""

    def test_plantillas_sin_atributo_style_ni_etiqueta_style(self) -> None:
        """Ninguna plantilla del proyecto ni de la app usa `style=` ni `<style>`."""
        carpetas = (
            settings.BASE_DIR / "templates",
            settings.BASE_DIR / "catalogo" / "templates",
        )
        for carpeta in carpetas:
            for archivo in carpeta.rglob("*.html"):
                with self.subTest(archivo=archivo.relative_to(settings.BASE_DIR).as_posix()):
                    contenido = archivo.read_text(encoding="utf-8")
                    self.assertNotIn('style="', contenido)
                    self.assertNotIn("<style", contenido.lower())

    def test_estilos_css_sin_important_y_con_variables_root_y_bootstrap(self) -> None:
        """`estilos.css` no usa `!important` y define variables propias y `--bs-*` en `:root`."""
        css = (settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("!important", css.lower())
        self.assertIn(":root", css)
        for variable in (
            "--color-primario:",
            "--color-fondo:",
            "--color-texto:",
            "--fuente-base:",
            "--espaciado-md:",
            "--bs-primary:",
            "--bs-body-bg:",
        ):
            self.assertIn(variable, css)

    def test_estilos_css_mobile_first_y_clases_con_prefijo_gorra(self) -> None:
        """Usa `@media (min-width: ...)` con quiebres de Bootstrap y clases `gorra-*`."""
        css = (settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("max-width:", re.sub(r"html,\s*body\s*\{[^}]*\}", "", css))
        for quiebre in ("576px", "768px", "992px"):
            self.assertIn(f"@media (min-width: {quiebre})", css)

        clases = re.findall(r"\.([a-zA-Z_-][a-zA-Z0-9_-]*)", css)
        self.assertTrue(clases)
        for clase in clases:
            self.assertTrue(
                clase.startswith("gorra-"),
                f"La clase '.{clase}' debe usar el prefijo 'gorra-'.",
            )


class GrillaTarjetasTests(TestCase):
    """Pruebas de la grilla responsiva de tarjetas, miniatura, marcador y formato CLP."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal para probar tarjetas con imagen real."""
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.override = override_settings(MEDIA_ROOT=cls.media)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls) -> None:
        """Elimina la carpeta media temporal al finalizar."""
        cls.override.disable()
        shutil.rmtree(cls.media, ignore_errors=True)
        super().tearDownClass()

    def test_grilla_usa_clases_bootstrap_y_estructura_sin_scroll_horizontal_375px(self) -> None:
        """La grilla usa utilidades de Bootstrap y CSS que evita desborde horizontal a 375 px."""
        crear_gorras(2)
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('class="container py-4 gorra-contenedor"', html)
        self.assertIn('class="row row-cols-1 row-cols-sm-2 row-cols-lg-3 row-cols-xl-4 g-3"', html)
        self.assertIn("ratio ratio-1x1", html)
        self.assertIn("img-fluid", html)
        self.assertIn('loading="lazy"', html)

        css = (settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("max-width: 100%;", css)
        self.assertIn("overflow-x: hidden;", css)

    def test_tarjeta_con_imagen_usa_imagen_miniatura_y_alt(self) -> None:
        """Una gorra con imagen muestra `imagen_miniatura` y `alt` igual a su nombre."""
        gorra = Gorra.objects.create(
            nombre="Gorra Azul Urbana",
            slug="gorra-azul-urbana",
            precio=Decimal("12990"),
            activa=True,
            imagen=SimpleUploadedFile("azul.png", crear_imagen("PNG", (600, 600))),
        )
        r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        self.assertIn(gorra.imagen_miniatura.url, html)
        self.assertNotIn(gorra.imagen.url, html)
        self.assertIn('alt="Gorra Azul Urbana"', html)
        self.assertIn("img-fluid", html)
        self.assertIn('loading="lazy"', html)

    def test_gorra_sin_imagen_usa_marcador_y_no_rompe_tarjeta(self) -> None:
        """Una gorra sin imagen usa `sin-imagen.webp` y mantiene la tarjeta válida."""
        Gorra.objects.create(
            nombre="Gorra Sin Foto",
            slug="gorra-sin-foto",
            precio=Decimal("9990"),
            activa=True,
        )
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("catalogo/img/sin-imagen.webp", html)
        self.assertIn('alt="Gorra Sin Foto"', html)
        self.assertIn("Gorra Sin Foto", html)

    def test_precio_12990_se_ve_como_pesos_chilenos(self) -> None:
        """El precio `12990` se renderiza como `$12.990` usando el formato `es-cl`."""
        Gorra.objects.create(
            nombre="Gorra Clasica",
            slug="gorra-clasica",
            precio=Decimal("12990"),
            activa=True,
        )
        r = self.client.get(reverse("catalogo:lista"))
        self.assertContains(r, "$12.990")


def _luminancia_relativa(hex_color: str) -> float:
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


def _razon_contraste(color_a: str, color_b: str) -> float:
    """Calcula la razón de contraste WCAG entre dos colores hexadecimales."""
    lum_a = _luminancia_relativa(color_a)
    lum_b = _luminancia_relativa(color_b)
    claro, oscuro = max(lum_a, lum_b), min(lum_a, lum_b)
    return (claro + 0.05) / (oscuro + 0.05)


class PaginacionYAccesibilidadTests(TestCase):
    """Pruebas de paginación con `aria-label`, estado vacío y accesibilidad mínima."""

    def test_estado_vacio_se_muestra_con_cero_gorras(self) -> None:
        """Con 0 gorras activas se muestra el mensaje amable reestilizado y no la grilla."""
        crear_gorras(2, activa=False, prefijo="inact")
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('class="gorra-vacio"', html)
        self.assertIn("Por ahora no hay gorras disponibles", html)
        self.assertNotIn("gorra-card", html)
        self.assertNotIn("<nav", html)

    def test_controles_paginacion_con_aria_label(self) -> None:
        """Anterior, siguiente y página actual tienen `aria-label` y `aria-current`."""
        crear_gorras(25)

        r1 = self.client.get(reverse("catalogo:lista"))
        html1 = r1.content.decode()
        self.assertIn('aria-label="Paginación del catálogo"', html1)
        self.assertNotIn('aria-label="Página anterior"', html1)
        self.assertIn('aria-current="page"', html1)
        self.assertIn('aria-label="Página actual, página 1 de 3"', html1)
        self.assertIn('aria-label="Página siguiente"', html1)

        r2 = self.client.get(reverse("catalogo:lista"), {"page": 2})
        html2 = r2.content.decode()
        self.assertIn('aria-label="Página anterior"', html2)
        self.assertIn('aria-label="Página actual, página 2 de 3"', html2)
        self.assertIn('aria-label="Página siguiente"', html2)

        r3 = self.client.get(reverse("catalogo:lista"), {"page": 3})
        html3 = r3.content.decode()
        self.assertIn('aria-label="Página anterior"', html3)
        self.assertIn('aria-label="Página actual, página 3 de 3"', html3)
        self.assertNotIn('aria-label="Página siguiente"', html3)

    def test_accesibilidad_teclado_foco_visible_tamano_tactil_y_contraste(self) -> None:
        """Enlaces operables por teclado, foco visible, tamaño táctil >= 44 px y contraste AA."""
        crear_gorras(25)
        paginas = (
            self.client.get(reverse("catalogo:lista"), {"page": 2}).content.decode(),
            self.client.get("/no-existe/").content.decode(),
            render_to_string("500.html"),
        )
        for html in paginas:
            enlaces = re.findall(r"<a\b[^>]*>", html)
            self.assertTrue(enlaces)
            for enlace in enlaces:
                self.assertIn('href="', enlace)
                self.assertNotIn('tabindex="-1"', enlace)
                self.assertTrue(
                    "gorra-paginacion-enlace" in enlace or "gorra-boton" in enlace,
                    f"El enlace {enlace} debe usar una clase táctil accesible.",
                )

        css = (settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(":focus-visible", css)
        self.assertIn("outline:", css)
        self.assertIn("--tamano-tactil-min: 2.75rem;", css)
        self.assertIn("min-height: var(--tamano-tactil-min);", css)
        self.assertIn("min-width: var(--tamano-tactil-min);", css)

        variables = dict(re.findall(r"(--color-[a-z-]+):\s*(#[0-9a-fA-F]{6})", css))
        for fg, bg in (
            ("--color-texto", "--color-fondo"),
            ("--color-texto", "--color-superficie"),
            ("--color-primario", "--color-superficie"),
            ("--color-primario", "--color-fondo"),
        ):
            self.assertGreaterEqual(
                _razon_contraste(variables[fg], variables[bg]),
                4.5,
                f"Contraste insuficiente entre {fg} y {bg}.",
            )


class DisenoGorrasClTests(TestCase):
    """Pruebas de la maquetación GORRAS CL sin tira 'Nuevos ingresos'."""

    @classmethod
    def setUpClass(cls) -> None:
        """Usa una carpeta media temporal para gorras con imagen."""
        super().setUpClass()
        cls.media = tempfile.mkdtemp()
        cls.override = override_settings(MEDIA_ROOT=cls.media)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls) -> None:
        """Limpia la carpeta media temporal al finalizar."""
        cls.override.disable()
        shutil.rmtree(cls.media, ignore_errors=True)
        super().tearDownClass()

    def _crear_gorra_con_imagen(self, indice: int, precio: str = "12990") -> Gorra:
        """Crea una gorra activa con imagen válida."""
        return Gorra.objects.create(
            nombre=f"Gorra Compacta {indice}",
            slug=f"gorra-compacta-{indice}",
            precio=Decimal(precio),
            activa=True,
            imagen=SimpleUploadedFile(
                f"compacta_{indice}.png", crear_imagen("PNG", (400, 400))
            ),
        )

    def test_estructura_visual_mockup_gorras_cl_sin_nuevos_ingresos(self) -> None:
        """Verifica marca única CAPS ROUGH, precios con CLP, Cómo comprar (3 pasos) y WhatsApp prellenado."""
        self._crear_gorra_con_imagen(1)
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertNotIn("Nuevos ingresos", html)
        self.assertNotIn('GORRAS <span class="gorra-texto-acento">CL</span>', html)
        self.assertEqual(html.count('CAPS <span class="gorra-texto-acento">ROUGH</span>'), 2)
        for fragmento in (
            "gorra-topbar",
            "CAPS",
            "ROUGH",
            "ESTILO",
            "Ver Catálogo",
            "Compra Segura",
            "Atención en menos de 24 horas",
            "Calidad Garantizada",
            "NUESTRO CATÁLOGO",
            "DESTACADAS",
            "gorra-aviso",
            "$12.990",
            "CLP",
            "wa.me/?text=Hola%2C%20me%20interesa%20la%20gorra%20c%C3%B3digo%20Gorra%20Compacta%201",
            "gorra-card-agregar",
            "Consultar",
            "como-comprar",
            "Elige tu modelo",
            "Toca Consultar",
            "Coordina tu entrega",
            "¿Tienes dudas?",
            "Escríbenos por WhatsApp",
            "gorra-whatsapp-flotante",
            "gorra-footer",
        ):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, html)





