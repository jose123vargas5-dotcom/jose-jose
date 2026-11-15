"""Administración de la app `catalogo`."""

import logging
import re
from pathlib import PurePath

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.text import slugify

from .models import Gorra
from .signals import borrar_archivo

logger = logging.getLogger(__name__)

MAX_ARCHIVOS_POR_ENVIO = 10
LARGO_MAX_NOMBRE = Gorra._meta.get_field("nombre").max_length
LARGO_MAX_SLUG = Gorra._meta.get_field("slug").max_length


def nombre_desde_archivo(nombre_archivo: str) -> str:
    """Saca un nombre legible del nombre de un archivo.

    Args:
        nombre_archivo: Nombre original del archivo subido.

    Returns:
        El nombre sin extensión y con guiones y guiones bajos como espacios.
    """
    base = PurePath(nombre_archivo).stem
    limpio = re.sub(r"[\s_-]+", " ", base).strip()
    return limpio[:LARGO_MAX_NOMBRE].strip() or "Gorra"


def slug_unico(nombre: str) -> str:
    """Genera un slug que no existe todavía, agregando -2, -3... si hace falta.

    Args:
        nombre: Nombre de la gorra.

    Returns:
        Slug libre.
    """
    base = slugify(nombre)[: LARGO_MAX_SLUG - 8].strip("-") or "gorra"
    slug, n = base, 1
    while Gorra.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


@admin.register(Gorra)
class GorraAdmin(admin.ModelAdmin):
    """Administración de gorras: lista, búsqueda, filtros y vista previa."""

    list_display = ("miniatura_lista", "nombre", "precio", "activa", "creada_en")
    list_display_links = ("miniatura_lista",)
    list_editable = ("nombre", "precio", "activa")
    change_list_template = "admin/catalogo/gorra/change_list.html"
    list_filter = ("activa", "creada_en")
    search_fields = ("nombre", "slug")
    prepopulated_fields = {"slug": ("nombre",)}
    fields = (
        "nombre",
        "slug",
        "precio",
        "imagen",
        "vista_previa",
        "activa",
        "creada_en",
    )
    readonly_fields = ("vista_previa", "creada_en")

    @admin.display(description="Vista previa")
    def vista_previa(self, obj: Gorra) -> str:
        """Muestra la miniatura de la gorra en el formulario.

        Args:
            obj: Gorra que se está editando.

        Returns:
            HTML con la miniatura, o un texto si todavía no tiene imagen.
        """
        if obj.imagen_miniatura:
            return format_html(
                '<img src="{}" alt="Miniatura de {}" width="200">',
                obj.imagen_miniatura.url,
                obj.nombre,
            )
        return "Sin imagen todavía"

    @admin.display(description="Foto")
    def miniatura_lista(self, obj: Gorra) -> str:
        """Muestra una miniatura pequeña en la lista.

        Args:
            obj: Gorra de la fila.

        Returns:
            HTML con la miniatura, o un texto si no tiene imagen.
        """
        if obj.imagen_miniatura:
            return format_html(
                '<img src="{}" alt="" width="50">', obj.imagen_miniatura.url
            )
        return "Sin foto"

    def get_urls(self) -> list:
        """Agrega la vista de carga múltiple a las URLs del admin.

        Returns:
            Las URLs propias seguidas de las habituales.
        """
        propias = [
            path(
                "carga-multiple/",
                self.admin_site.admin_view(self.carga_multiple_view),
                name="catalogo_gorra_carga_multiple",
            )
        ]
        return propias + super().get_urls()

    def carga_multiple_view(self, request: HttpRequest) -> HttpResponse:
        """Muestra el formulario de carga múltiple y procesa el envío.

        Args:
            request: Petición del administrador.

        Returns:
            El formulario, o una redirección a la lista de gorras inactivas.

        Raises:
            PermissionDenied: Si el usuario no puede agregar gorras.
        """
        if not self.has_add_permission(request):
            raise PermissionDenied
        if request.method == "POST":
            archivos = request.FILES.getlist("archivos")
            if not archivos:
                messages.error(request, "No elegiste ningún archivo.")
            elif len(archivos) > MAX_ARCHIVOS_POR_ENVIO:
                messages.error(
                    request,
                    f"Elegiste {len(archivos)} archivos y el máximo es "
                    f"{MAX_ARCHIVOS_POR_ENVIO} por envío. No se cargó ninguno.",
                )
            else:
                for archivo in archivos:
                    self._cargar_archivo(request, archivo)
                lista = reverse("admin:catalogo_gorra_changelist")
                return HttpResponseRedirect(f"{lista}?activa__exact=0")
        contexto = {
            **self.admin_site.each_context(request),
            "title": "Carga múltiple de gorras",
            "opts": self.model._meta,
            "maximo": MAX_ARCHIVOS_POR_ENVIO,
        }
        return TemplateResponse(
            request, "admin/catalogo/gorra/carga_multiple.html", contexto
        )

    def _cargar_archivo(self, request: HttpRequest, archivo) -> None:
        """Crea una gorra inactiva con un archivo y avisa el resultado.

        Si algo falla, no queda nada guardado de ese archivo.

        Args:
            request: Petición, para mostrar los mensajes.
            archivo: Archivo de imagen subido.
        """
        nombre_original = archivo.name
        nombre = nombre_desde_archivo(nombre_original)
        gorra = Gorra(
            nombre=nombre,
            slug=slug_unico(nombre),
            precio=0,
            activa=False,
            imagen=archivo,
        )
        try:
            with transaction.atomic():
                gorra.full_clean()
                gorra.save()
        except ValidationError as exc:
            motivo = " ".join(exc.messages)
            self._rechazar(request, nombre_original, motivo, gorra)
        except DatabaseError:
            logger.error("Falló la carga de %r.", nombre_original, exc_info=True)
            self._rechazar(
                request, nombre_original, "Ocurrió un problema al guardarla.", gorra
            )
        else:
            messages.success(
                request, f"{nombre_original}: se cargó como «{gorra.nombre}» (inactiva)."
            )

    def _rechazar(
        self, request: HttpRequest, nombre_archivo: str, motivo: str, gorra: Gorra
    ) -> None:
        """Avisa que un archivo se rechazó y borra lo que haya quedado en disco.

        Args:
            request: Petición, para mostrar el mensaje.
            nombre_archivo: Nombre original del archivo.
            motivo: Explicación en español para quien administra.
            gorra: Gorra que no se pudo guardar.
        """
        for campo in (gorra.imagen, gorra.imagen_miniatura):
            if campo and campo._committed:
                borrar_archivo(campo.storage, campo.name)
        messages.error(request, f"{nombre_archivo}: no se cargó. {motivo}")



