"""Pruebas de vistas públicas, plantillas, CSS, SEO, WCAG, galería y carrito."""

import re
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib import admin as dj_admin
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalogo.admin import ImagenGorraInline
from catalogo.models import ClienteSatisfecho, Gorra, ImagenGorra

from .helpers import (
    CacheLimpioMixin,
    MediaTemporalMixin,
    crear_gorras,
    crear_imagen,
    crear_jpeg_con_exif,
    razon_contraste,
)


class CatalogoUrlsTests(TestCase):
    """Pruebas de las URLs del catálogo."""

    def test_lista_resuelve(self) -> None:
        """`reverse("catalogo:lista")` resuelve a la raíz del sitio."""
        self.assertEqual(reverse("catalogo:lista"), "/")


class CatalogoListaTests(CacheLimpioMixin, TestCase):
    """Pruebas de la vista con paginación."""

    def test_con_30_gorras_hay_dos_paginas(self) -> None:
        """30 gorras activas dan exactamente 2 páginas: 16 y 14."""
        crear_gorras(30)
        r1 = self.client.get(reverse("catalogo:lista"))
        r2 = self.client.get(reverse("catalogo:lista"), {"page": 2})
        self.assertEqual(r1.context["page_obj"].paginator.num_pages, 2)
        self.assertEqual(len(r1.context["gorras"]), 16)
        self.assertEqual(len(r2.context["gorras"]), 14)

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
        """Las consultas se mantienen constantes (3) sin crecer con gorras o clientes."""
        ClienteSatisfecho.objects.create(
            nombre="Matías R.",
            ciudad="Santiago",
            comentario="Excelente gorra y envío rápido.",
            orden=1,
            activo=True,
        )
        crear_gorras(1)
        with self.assertNumQueries(3):
            self.client.get(reverse("catalogo:lista"))
        crear_gorras(12, prefijo="m")
        with self.assertNumQueries(3):
            self.client.get(reverse("catalogo:lista"))
        crear_gorras(30, prefijo="z")
        with self.assertNumQueries(3):
            self.client.get(reverse("catalogo:lista"), {"page": 2})

    def test_catalogo_vacio_responde_200_y_mantiene_carrito_disponible(self) -> None:
        """Sin gorras se muestra mensaje amable y el modal/script del carrito sigue disponible."""
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("no hay gorras disponibles", html)
        self.assertIn('id="gorra-carrito-modal"', html)
        self.assertIn("catalogo/js/carrito.js", html)


class ErroresDeNavegacionTests(CacheLimpioMixin, TestCase):
    """Pruebas de páginas inexistentes y plantillas de error."""

    def setUp(self) -> None:
        """Crea gorras suficientes para tener 2 páginas."""
        super().setUp()
        crear_gorras(17)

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


class CatalogoEstaticosTests(TestCase):
    """Pruebas de archivos estáticos y carga de Bootstrap y estilos propios."""

    def test_archivos_estaticos_se_encuentran(self) -> None:
        """`findstatic` encuentra la hoja de estilos, scripts y el marcador de posición."""
        for ruta in (
            "catalogo/css/estilos.css",
            "catalogo/css/fuentes.css",
            "catalogo/fonts/jost-latin.woff2",
            "catalogo/fonts/cormorant-garamond-italic.woff2",
            "catalogo/img/sin-imagen.webp",
            "catalogo/img/favicon.svg",
            "catalogo/js/galeria.js",
            "catalogo/js/carrito.js",
            "catalogo/js/carga_multiple.js",
            "catalogo/js/cookies.js",
            "catalogo/js/subir.js",
        ):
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


class PlantillaBaseTests(CacheLimpioMixin, TestCase):
    """Pruebas de la plantilla base, mensajes Bootstrap y 404/500."""

    def test_base_incluye_viewport_y_bloques(self) -> None:
        """`base.html` define viewport, metadatos SEO y bloques principales."""
        fuente = (settings.BASE_DIR / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn('name="viewport"', fuente)
        self.assertIn('name="description"', fuente)
        self.assertIn('property="og:title"', fuente)
        self.assertIn('rel="canonical"', fuente)
        for etiqueta in (
            "{% load static %}",
            "{% block title %}",
            "{% block extra_head %}",
            "{% block content %}",
        ):
            self.assertIn(etiqueta, fuente)

    def test_mensajes_exito_y_error_se_ven_como_alertas_bootstrap(self) -> None:
        """Mensajes de éxito y error se muestran como `alert-success` y `alert-danger` con `role="alert"`."""
        request = RequestFactory().get(reverse("catalogo:lista"))
        request.session = {}
        request._messages = FallbackStorage(request)
        messages.success(request, "Operación exitosa.")
        messages.error(request, "Ocurrió un error.")

        html = render_to_string("base.html", request=request)
        self.assertIn(
            '<div class="alert alert-success" role="alert">Operación exitosa.</div>', html
        )
        self.assertIn(
            '<div class="alert alert-danger" role="alert">Ocurrió un error.</div>', html
        )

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
    """Pruebas del CSS propio, variables en `:root`, prefijos, WCAG y rendimiento."""

    def test_plantillas_sin_atributo_style_ni_etiqueta_style(self) -> None:
        """Ninguna plantilla del proyecto ni de la app usa `style=` ni `<style>`."""
        carpetas = (
            settings.BASE_DIR / "templates",
            settings.BASE_DIR / "catalogo" / "templates",
        )
        for carpeta in carpetas:
            for archivo in carpeta.rglob("*.html"):
                with self.subTest(
                    archivo=archivo.relative_to(settings.BASE_DIR).as_posix()
                ):
                    contenido = archivo.read_text(encoding="utf-8")
                    self.assertNotIn('style="', contenido)
                    self.assertNotIn("<style", contenido.lower())

    def test_estilos_css_sin_important_ni_import_y_con_variables_root_y_bootstrap(
        self,
    ) -> None:
        """`estilos.css` no usa `!important` ni `@import`, define `:root`, `dvh` y `prefers-reduced-motion`."""
        css = (
            settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css"
        ).read_text(encoding="utf-8")
        self.assertNotIn("!important", css.lower())
        self.assertNotIn("@import", css.lower())
        self.assertIn(":root", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("dvh", css)
        self.assertIn("overflow-x: clip;", css)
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
        css = (
            settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css"
        ).read_text(encoding="utf-8")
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


class GrillaTarjetasTests(MediaTemporalMixin, TestCase):
    """Pruebas de la grilla responsiva de tarjetas, miniatura, marcador y formato CLP."""

    def test_grilla_usa_clases_bootstrap_y_estructura_sin_scroll_horizontal_375px(
        self,
    ) -> None:
        """La grilla usa utilidades de Bootstrap y CSS que evita desborde horizontal a 375 px."""
        crear_gorras(2)
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('class="container py-4 gorra-contenedor"', html)
        self.assertIn(
            'class="row row-cols-1 row-cols-sm-2 row-cols-lg-3 row-cols-xl-4 g-3 gorra-grilla"',
            html,
        )
        self.assertIn("ratio ratio-1x1", html)
        self.assertIn("img-fluid", html)
        self.assertIn('loading="lazy"', html)

        css = (
            settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css"
        ).read_text(encoding="utf-8")
        self.assertIn("max-width: 100%;", css)
        self.assertIn("overflow-x: hidden;", css)
        self.assertIn("overflow-x: clip;", css)

    def test_tarjeta_con_imagen_usa_imagen_miniatura_y_alt(self) -> None:
        """Las tarjetas muestran `imagen_miniatura`, `width`/`height` y `alt`; el Hero usa foto nítida."""
        gorra = Gorra.objects.create(
            nombre="Gorra Azul Urbana",
            slug="gorra-azul-urbana",
            precio=Decimal("12990"),
            activa=True,
            imagen=SimpleUploadedFile("azul.png", crear_imagen("PNG", (600, 600))),
        )
        r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        grilla_html = html.split("gorra-grilla", 1)[1].split("gorra-whatsapp-flotante", 1)[0]
        self.assertIn(gorra.imagen.url, html.split("gorra-grilla", 1)[0])
        self.assertIn(gorra.imagen_miniatura.url, grilla_html)
        self.assertNotIn(gorra.imagen.url, grilla_html)
        self.assertIn('alt="Gorra Azul Urbana"', grilla_html)
        self.assertIn('width="400"', grilla_html)
        self.assertIn('height="400"', grilla_html)
        self.assertIn('fetchpriority="high"', html)
        self.assertIn('loading="lazy"', grilla_html)

    def test_gorra_con_archivo_faltante_en_disco_cae_a_marcador_sin_fallar(self) -> None:
        """Si la miniatura fue borrada del disco, la vista usa `sin-imagen.webp` sin error."""
        gorra = Gorra.objects.create(
            nombre="Gorra Perdida",
            slug="gorra-perdida",
            precio=Decimal("12990"),
            activa=True,
            imagen=SimpleUploadedFile("perdida.png", crear_imagen("PNG", (400, 400))),
        )
        Path(gorra.imagen_miniatura.path).unlink()
        with self.assertLogs("catalogo.seguridad", level="WARNING"):
            r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("catalogo/img/sin-imagen.webp", r.content.decode())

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


class PaginacionYAccesibilidadTests(CacheLimpioMixin, TestCase):
    """Pruebas de paginación, semántica HTML5, SEO y accesibilidad WCAG."""

    def test_estado_vacio_se_muestra_con_cero_gorras(self) -> None:
        """Con 0 gorras activas se muestra el mensaje amable y no la grilla ni paginación."""
        crear_gorras(2, activa=False, prefijo="inact")
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('class="gorra-vacio"', html)
        self.assertIn("Por ahora no hay gorras disponibles", html)
        self.assertNotIn("gorra-card", html)
        self.assertNotIn("gorra-paginacion", html)
        self.assertNotIn('aria-label="Paginación del catálogo"', html)

    def test_semantica_html5_jerarquia_encabezados_y_seo(self) -> None:
        """Verifica `<nav>` principal, `<section id="catalogo-grilla">`, `<h1>` único y `<h3>` en tarjetas."""
        crear_gorras(2)
        r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        self.assertIn('<nav class="gorra-topbar-menu" aria-label="Menú principal">', html)
        self.assertIn('<section id="catalogo-grilla"', html)
        self.assertNotIn('<header class="gorra-encabezado">', html)
        self.assertEqual(html.count("<h1 "), 1)
        self.assertIn('<h3 class="card-title h5 gorra-card-titulo">', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn('rel="canonical"', html)
        self.assertIn('property="og:image"', html)
        self.assertNotIn("gorra-footer-enlaces", html)
        self.assertNotIn("gorra-filtros", html)

    def test_controles_paginacion_con_aria_label(self) -> None:
        """Anterior, siguiente y página actual tienen `aria-label` y `aria-current`."""
        crear_gorras(33)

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
        crear_gorras(33)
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

        css = (
            settings.BASE_DIR / "static" / "catalogo" / "css" / "estilos.css"
        ).read_text(encoding="utf-8")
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
            ("--color-dorado", "--color-fondo"),
            ("--color-dorado", "--color-superficie"),
            ("--color-dorado", "--color-crema-header"),
            ("--color-texto-invertido", "--color-whatsapp"),
        ):
            self.assertGreaterEqual(
                razon_contraste(variables[fg], variables[bg]),
                4.5,
                f"Contraste insuficiente entre {fg} y {bg}.",
            )


class DisenoGorrasClTests(MediaTemporalMixin, TestCase):
    """Pruebas de la maquetación CAPS ROUGH y centralización de WhatsApp."""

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
        """Verifica marca única CAPS ROUGH, precios con CLP, Cómo comprar y WhatsApp prellenado."""
        self._crear_gorra_con_imagen(1)
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertNotIn("Nuevos ingresos", html)
        self.assertNotIn('GORRAS <span class="gorra-texto-acento">CL</span>', html)
        self.assertEqual(
            html.count('CAPS <span class="gorra-texto-acento">ROUGH</span>'), 2
        )
        for fragmento in (
            "gorra-topbar",
            "CAPS",
            "ROUGH",
            "ESTILO",
            "Ver Catálogo",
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
        self.assertLess(
            html.index('id="como-comprar"'),
            html.index('id="catalogo-grilla"'),
        )
        r_nosotros = self.client.get(reverse("catalogo:nosotros"))
        self.assertEqual(r_nosotros.status_code, 200)
        html_nosotros = r_nosotros.content.decode()
        for garantia in (
            "Compra Segura",
            "Atención en menos de 24 horas",
            "Calidad Garantizada",
        ):
            self.assertIn(garantia, html_nosotros)

    @override_settings(WHATSAPP_TELEFONO="+56 9 1234-5678")
    def test_telefono_whatsapp_centralizado_se_inyecta_en_enlaces_y_modal(self) -> None:
        """`WHATSAPP_TELEFONO` en settings normaliza dígitos y alimenta todos los enlaces `wa.me`."""
        self._crear_gorra_con_imagen(1)
        r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        self.assertIn('data-whatsapp-base="https://wa.me/56912345678"', html)
        self.assertIn("https://wa.me/56912345678?text=", html)


class GaleriaFotosGorraTests(MediaTemporalMixin, TestCase):
    """Pruebas de múltiples fotos por gorra, endpoint JSON, modal y inline en admin."""

    def _crear_gorra(self, slug: str = "gorra-galeria", activa: bool = True) -> Gorra:
        """Crea una gorra con foto principal JPEG con EXIF."""
        gorra = Gorra(
            nombre=f"Gorra {slug}",
            slug=slug,
            precio=Decimal("14990"),
            activa=activa,
            imagen=SimpleUploadedFile(
                "principal.jpg", crear_jpeg_con_exif((1600, 1200))
            ),
        )
        with self.captureOnCommitCallbacks(execute=True):
            gorra.save()
        return gorra

    def _crear_extra(
        self, gorra: Gorra, orden: int, tamano: tuple[int, int] = (2000, 1000)
    ) -> ImagenGorra:
        """Crea una foto adicional con metadatos EXIF/GPS para probar limpieza."""
        extra = ImagenGorra(
            gorra=gorra,
            orden=orden,
            imagen=SimpleUploadedFile(
                f"extra_{orden}.jpg", crear_jpeg_con_exif(tamano)
            ),
        )
        extra.full_clean()
        with self.captureOnCommitCallbacks(execute=True):
            extra.save()
        return extra

    def test_imagenes_extra_se_procesan_a_webp_sin_exif_y_se_borran_del_disco(
        self,
    ) -> None:
        """Cada foto extra se convierte a WebP (1200/400 px), sin EXIF y se limpia al borrar."""
        gorra = self._crear_gorra()
        extra1 = self._crear_extra(gorra, orden=1)
        extra2 = self._crear_extra(gorra, orden=2)

        for extra in (extra1, extra2):
            with Image.open(extra.imagen.path) as img:
                self.assertEqual(img.format, "WEBP")
                self.assertLessEqual(max(img.size), 1200)
                self.assertEqual(len(img.getexif()), 0)
                self.assertNotIn("exif", img.info)
            with Image.open(extra.imagen_miniatura.path) as mini:
                self.assertEqual(mini.format, "WEBP")
                self.assertLessEqual(max(mini.size), 400)
                self.assertEqual(len(mini.getexif()), 0)

        rutas_extra1 = [Path(extra1.imagen.path), Path(extra1.imagen_miniatura.path)]
        rutas_restantes = [
            Path(gorra.imagen.path),
            Path(gorra.imagen_miniatura.path),
            Path(extra2.imagen.path),
            Path(extra2.imagen_miniatura.path),
        ]
        with self.captureOnCommitCallbacks(execute=True):
            extra1.delete()
        self.assertFalse(any(r.exists() for r in rutas_extra1))
        self.assertTrue(all(r.exists() for r in rutas_restantes))

        with self.captureOnCommitCallbacks(execute=True):
            gorra.delete()
        self.assertFalse(any(r.exists() for r in rutas_restantes))

    def test_endpoint_fotos_devuelve_principal_y_extras_en_orden_y_404_si_inactiva(
        self,
    ) -> None:
        """El endpoint JSON entrega principal + extras en 2 consultas, o 404 si no es visible."""
        gorra = self._crear_gorra("gorra-multi")
        extra_segundo = self._crear_extra(gorra, orden=2)
        extra_primero = self._crear_extra(gorra, orden=1)

        with self.assertNumQueries(2):
            r = self.client.get(reverse("catalogo:gorra_fotos", args=[gorra.slug]))
        self.assertEqual(r.status_code, 200)
        datos = r.json()
        self.assertEqual(datos["slug"], gorra.slug)
        self.assertEqual(
            [f["url"] for f in datos["fotos"]],
            [
                gorra.imagen.url,
                extra_primero.imagen.url,
                extra_segundo.imagen.url,
            ],
        )

        sin_foto = Gorra.objects.create(
            nombre="Sin Foto",
            slug="sin-foto-galeria",
            precio=Decimal("9990"),
            activa=True,
        )
        r_sin_foto = self.client.get(
            reverse("catalogo:gorra_fotos", args=[sin_foto.slug])
        )
        self.assertEqual(r_sin_foto.status_code, 200)
        self.assertIn("sin-imagen.webp", r_sin_foto.json()["fotos"][0]["url"])

        inactiva = self._crear_gorra("gorra-oculta", activa=False)
        self.assertEqual(
            self.client.get(
                reverse("catalogo:gorra_fotos", args=[inactiva.slug])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("catalogo:gorra_fotos", args=["no-existe"])
            ).status_code,
            404,
        )

    def test_endpoint_fotos_rechaza_metodos_no_permitidos_con_405(self) -> None:
        """POST, PUT y DELETE en `gorra_fotos` responden HTTP 405."""
        gorra = self._crear_gorra("gorra-metodos")
        url = reverse("catalogo:gorra_fotos", args=[gorra.slug])
        for metodo in ("post", "put", "delete"):
            with self.subTest(metodo=metodo):
                respuesta = getattr(self.client, metodo)(url)
                self.assertEqual(respuesta.status_code, 405)

    def test_endpoint_fotos_tolera_archivo_faltante_en_disco(self) -> None:
        """Si la imagen fue borrada del disco, `gorra_fotos` devuelve el marcador sin 500."""
        gorra = self._crear_gorra("gorra-borrada-disco")
        Path(gorra.imagen.path).unlink()
        with self.assertLogs("catalogo.seguridad", level="WARNING"):
            r = self.client.get(reverse("catalogo:gorra_fotos", args=[gorra.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("sin-imagen.webp", r.json()["fotos"][0]["url"])

    def test_portada_mantiene_tres_consultas_y_renderiza_modal_y_script(self) -> None:
        """La portada conserva 3 consultas SQL constantes e incluye modal, URL JSON y `galeria.js`."""
        gorra = self._crear_gorra("gorra-lazy")
        extra = self._crear_extra(gorra, orden=1)

        with self.assertNumQueries(3):
            r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        for fragmento in (
            'id="gorra-modal"',
            'id="gorra-modal-cargando"',
            "data-gorra-hero-slug",
            "data-gorra-fotos-url",
            reverse("catalogo:gorra_fotos", args=[gorra.slug]),
            "catalogo/js/galeria.js",
            "gorra-card-abrir",
            "Ver 2 fotos",
        ):
            self.assertIn(fragmento, html)
        grilla_html = html.split("gorra-grilla", 1)[1].split("gorra-whatsapp-flotante", 1)[0]
        self.assertNotIn(gorra.imagen.url, grilla_html)
        self.assertNotIn(extra.imagen.url, html)

    def test_gorra_admin_registra_inline_de_imagenes_extra(self) -> None:
        """El admin de Gorra incluye el inline y permite subir fotos adicionales."""
        self.assertIn(ImagenGorraInline, dj_admin.site._registry[Gorra].inlines)
        gorra = self._crear_gorra("gorra-admin-inline")
        usuario = get_user_model().objects.create_superuser(
            "admin_gal", "g@g.cl", "clave-segura-123"
        )
        self.client.force_login(usuario)
        url = reverse("admin:catalogo_gorra_change", args=[gorra.pk])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "imagenes_extra-TOTAL_FORMS")

        foto_extra = SimpleUploadedFile(
            "costado.png", crear_imagen("PNG", (600, 600))
        )
        with self.captureOnCommitCallbacks(execute=True):
            r_post = self.client.post(
                url,
                {
                    "nombre": gorra.nombre,
                    "slug": gorra.slug,
                    "precio": "14990",
                    "activa": "on",
                    "imagenes_extra-TOTAL_FORMS": "1",
                    "imagenes_extra-INITIAL_FORMS": "0",
                    "imagenes_extra-MIN_NUM_FORMS": "0",
                    "imagenes_extra-MAX_NUM_FORMS": "1000",
                    "imagenes_extra-0-imagen": foto_extra,
                    "imagenes_extra-0-orden": "1",
                },
            )
        self.assertEqual(r_post.status_code, 302)
        self.assertEqual(gorra.imagenes_extra.count(), 1)
        self.assertTrue(gorra.imagenes_extra.first().imagen_miniatura)


class CarritoConsultasMultiplesTests(CacheLimpioMixin, TestCase):
    """Pruebas del carrito de consultas múltiples en portada y script JS."""

    def test_catalogo_renderiza_controles_y_modal_de_carrito_multiple_con_tres_consultas(
        self,
    ) -> None:
        """La portada mantiene 3 consultas constantes e incluye botones y modal de consulta múltiple."""
        crear_gorras(2)
        with self.assertNumQueries(3):
            r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        for fragmento in (
            "data-gorra-slug",
            "data-gorra-precio-num",
            "gorra-card-carrito",
            "+ Agregar a consulta",
            'id="gorra-carrito-modal"',
            'id="gorra-carrito-whatsapp"',
            'id="gorra-carrito-lista"',
            'id="gorra-carrito-boton-aviso"',
            'id="gorra-carrito-toast"',
            "catalogo/js/carrito.js",
        ):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, html)

    def test_scripts_js_evitan_xss_estilos_inline_y_console_log(self) -> None:
        """Los scripts JS usan APIs seguras, validan URLs y no dejan `console.log`."""
        for nombre in (
            "catalogo/js/carrito.js",
            "catalogo/js/galeria.js",
            "catalogo/js/carga_multiple.js",
            "catalogo/js/cookies.js",
            "catalogo/js/subir.js",
        ):
            with self.subTest(script=nombre):
                ruta = finders.find(nombre)
                self.assertIsNotNone(ruta)
                codigo = Path(ruta).read_text(encoding="utf-8")
                self.assertNotIn(".innerHTML", codigo)
                self.assertNotIn(".style.", codigo)
                self.assertNotIn("console.log", codigo)

        codigo_carrito = Path(finders.find("catalogo/js/carrito.js")).read_text(
            encoding="utf-8"
        )
        for requerido in ("localStorage", "wa.me/", "?text=", "encodeURIComponent"):
            self.assertIn(requerido, codigo_carrito)

        codigo_galeria = Path(finders.find("catalogo/js/galeria.js")).read_text(
            encoding="utf-8"
        )
        self.assertIn("AbortController", codigo_galeria)


class RedesYClientesSatisfechosTests(MediaTemporalMixin, TestCase):
    """Pruebas de enlaces sociales configurables y sección de clientes satisfechos."""

    def test_redes_sociales_validas_se_muestran_y_urls_inseguras_se_ignoran(self) -> None:
        """Solo URLs `https://` de Instagram/TikTok se renderizan con `rel="noopener noreferrer"`."""
        with override_settings(
            INSTAGRAM_URL="https://www.instagram.com/capsrough/",
            TIKTOK_URL="https://www.tiktok.com/@capsrough",
        ):
            r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        self.assertEqual(html.count('aria-label="Síguenos en Instagram"'), 1)
        self.assertEqual(html.count('aria-label="Síguenos en TikTok"'), 1)
        self.assertIn('href="https://www.instagram.com/capsrough/"', html)
        self.assertIn('href="https://www.tiktok.com/@capsrough"', html)
        self.assertIn('aria-label="Síguenos en Instagram"', html)
        self.assertIn('aria-label="Síguenos en TikTok"', html)

        for ig_mal, tt_mal in (
            ("javascript:alert(1)", "http://www.tiktok.com/@x"),
            ("https://evil.example.com/ig", "https://evil.example.com/tt"),
        ):
            with self.subTest(ig=ig_mal, tt=tt_mal):
                with override_settings(INSTAGRAM_URL=ig_mal, TIKTOK_URL=tt_mal):
                    r_mal = self.client.get(reverse("catalogo:lista"))
                html_mal = r_mal.content.decode()
                self.assertNotIn(ig_mal, html_mal)
                self.assertNotIn(tt_mal, html_mal)
                self.assertNotIn("Síguenos en Instagram", html_mal)
                self.assertNotIn("Síguenos en TikTok", html_mal)

    def test_clientes_satisfechos_se_listan_solo_activos_sin_exif_y_se_limpian_al_borrar(
        self,
    ) -> None:
        """`ClienteSatisfecho` procesa foto WebP sin EXIF, oculta inactivos y borra archivos."""
        r_vacio = self.client.get(reverse("catalogo:lista"))
        self.assertNotIn('id="clientes-satisfechos"', r_vacio.content.decode())
        self.assertNotIn("#clientes-satisfechos", r_vacio.content.decode())

        activo = ClienteSatisfecho(
            nombre="Sofía M.",
            ciudad="Valparaíso",
            comentario="Llegó al día siguiente en perfecto estado.",
            orden=1,
            activo=True,
            imagen=SimpleUploadedFile(
                "cliente.jpg", crear_jpeg_con_exif((800, 800))
            ),
        )
        activo.full_clean()
        with self.captureOnCommitCallbacks(execute=True):
            activo.save()

        ClienteSatisfecho.objects.create(
            nombre="Oculto",
            comentario="No debe verse.",
            orden=2,
            activo=False,
        )

        with Image.open(activo.imagen_miniatura.path) as mini:
            self.assertEqual(mini.format, "WEBP")
            self.assertEqual(len(mini.getexif()), 0)

        r = self.client.get(reverse("catalogo:lista"))
        html = r.content.decode()
        self.assertIn('id="clientes-satisfechos"', html)
        self.assertIn("#clientes-satisfechos", html)
        self.assertIn("Sofía M.", html)
        self.assertIn("Valparaíso", html)
        self.assertIn(activo.imagen_miniatura.url, html)
        self.assertNotIn("No debe verse.", html)

        ruta_img = Path(activo.imagen.path)
        ruta_mini = Path(activo.imagen_miniatura.path)
        with self.captureOnCommitCallbacks(execute=True):
            activo.delete()
        self.assertFalse(ruta_img.exists())
        self.assertFalse(ruta_mini.exists())

    def test_admin_registra_cliente_satisfecho(self) -> None:
        """`ClienteSatisfecho` está registrado en el admin y es accesible para superusuario."""
        self.assertIn(ClienteSatisfecho, dj_admin.site._registry)
        usuario = get_user_model().objects.create_superuser(
            "admin_cli", "c@c.cl", "clave-segura-123"
        )
        self.client.force_login(usuario)
        r = self.client.get(reverse("admin:catalogo_clientesatisfecho_changelist"))
        self.assertEqual(r.status_code, 200)

    @override_settings(DEBUG=True, INSTAGRAM_URL="", TIKTOK_URL="")
    def test_vista_previa_en_debug_muestra_redes_y_clientes_ejemplo(self) -> None:
        """En `DEBUG=True` sin datos en `.env`/BD se previsualizan redes y clientes ejemplo."""
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('href="https://www.instagram.com/"', html)
        self.assertIn('href="https://www.tiktok.com/"', html)
        self.assertIn('id="clientes-satisfechos"', html)


class PoliticasCookiesYSeccionesInfoTests(CacheLimpioMixin, TestCase):
    """Pruebas de Quiénes somos, FAQ, Políticas, aviso de cookies, favicon y footer 3 cols."""

    def test_portada_incluye_quienes_somos_faq_cookies_favicon_y_como_comprar_multiple(
        self,
    ) -> None:
        """Portada limpia enlaza a `/nosotros/` y `/preguntas-frecuentes/`, cookies y footer."""
        crear_gorras(1)
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        for fragmento in (
            'id="contacto-whatsapp"',
            'id="gorra-cookies-banner"',
            'id="gorra-cookies-aceptar"',
            "catalogo/img/favicon.svg",
            "catalogo/js/cookies.js",
            "gorra-footer-grid",
            "múltiples gorras",
            reverse("catalogo:nosotros"),
            reverse("catalogo:preguntas_frecuentes"),
            reverse("catalogo:politica_envios"),
            reverse("catalogo:politica_privacidad"),
            reverse("catalogo:politica_cookies"),
        ):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, html)
        self.assertNotIn('id="quienes-somos"', html)
        self.assertNotIn('id="preguntas-frecuentes"', html)
        self.assertNotIn("gorra-cliente-monograma", html)
        self.assertNotIn("gorra-dudas", html)

    def test_paginas_nosotros_y_faq_responden_200_con_una_consulta_y_fotos(self) -> None:
        """`/nosotros/` y `/preguntas-frecuentes/` cargan con 1 consulta SQL y enlaces `.gorra-boton`."""
        crear_gorras(3)
        for ruta_nombre, texto in (
            ("catalogo:nosotros", "Sobre"),
            ("catalogo:preguntas_frecuentes", "Preguntas"),
        ):
            with self.subTest(ruta=ruta_nombre):
                with self.assertNumQueries(1):
                    r = self.client.get(reverse(ruta_nombre))
                self.assertEqual(r.status_code, 200)
                html = r.content.decode()
                self.assertIn(texto, html)
                self.assertIn("gorra-info-img", html)
                self.assertIn('rel="canonical"', html)
                for enlace in re.findall(r"<a\b[^>]*>", html):
                    self.assertIn("gorra-boton", enlace)

    def test_paginas_de_politicas_responden_200_y_cumplen_enlaces_accesibles(self) -> None:
        """Envíos y cambios, Privacidad y Cookies responden 200 con enlaces `.gorra-boton`."""
        casos = (
            ("catalogo:politica_envios", "Envíos y"),
            ("catalogo:politica_privacidad", "Política de"),
            ("catalogo:politica_cookies", "gorra_carrito_v1"),
        )
        for ruta_nombre, texto in casos:
            with self.subTest(ruta=ruta_nombre):
                with self.assertNumQueries(0):
                    r = self.client.get(reverse(ruta_nombre))
                self.assertEqual(r.status_code, 200)
                html = r.content.decode()
                self.assertIn(texto, html)
                self.assertIn('rel="canonical"', html)
                for enlace in re.findall(r"<a\b[^>]*>", html):
                    self.assertIn("gorra-boton", enlace)
