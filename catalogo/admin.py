"""Administración de la app `catalogo`."""

import logging
import re
import uuid
from pathlib import PurePath
from typing import Any

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Max, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.text import slugify

from .models import ClienteSatisfecho, Gorra, ImagenGorra
from .seguridad import sanear_para_log, url_archivo_segura
from .validators import _rebobinar

logger = logging.getLogger(__name__)

LARGO_MAX_NOMBRE = Gorra._meta.get_field("nombre").max_length
LARGO_MAX_SLUG = Gorra._meta.get_field("slug").max_length
MAX_REINTENTOS_SLUG = 5


def permisos_del_catalogo() -> QuerySet[Permission]:
    """Devuelve solo los permisos de la app `catalogo`.

    Returns:
        Permisos cuyo modelo pertenece a `catalogo`.
    """
    return Permission.objects.filter(
        content_type__app_label=Gorra._meta.app_label
    ).select_related("content_type")


def texto_ayuda_imagen() -> str:
    """Arma el texto de ayuda del campo imagen con los límites de settings.

    Returns:
        Formatos permitidos, peso máximo y tamaño máximo.
    """
    formatos = ", ".join(f.upper() for f in settings.IMAGEN_FORMATOS_PERMITIDOS)
    return (
        f"Formatos permitidos: {formatos}. "
        f"Peso máximo: {settings.IMAGEN_PESO_MAXIMO_MB} MB. "
        f"Tamaño máximo: {settings.IMAGEN_LADO_MAXIMO_PX} píxeles en el lado más largo."
    )


def nombre_desde_archivo(nombre_archivo: str) -> str:
    """Saca un nombre legible del nombre de un archivo.

    Args:
        nombre_archivo: Nombre original del archivo subido.

    Returns:
        El nombre sin extensión y con guiones y guiones bajos como espacios.
    """
    base = PurePath(nombre_archivo or "").stem
    limpio = re.sub(r"[\s_-]+", " ", sanear_para_log(base, LARGO_MAX_NOMBRE)).strip()
    return limpio[:LARGO_MAX_NOMBRE].strip() or "Gorra"


def _base_slug(nombre: str) -> str:
    """Normaliza la raíz de un slug respetando el margen para sufijos."""
    return slugify(nombre)[: LARGO_MAX_SLUG - 8].strip("-") or "gorra"


def slug_unico(nombre: str) -> str:
    """Genera un slug que no existe todavía, agregando -2, -3... si hace falta.

    Args:
        nombre: Nombre de la gorra.

    Returns:
        Slug libre.
    """
    base = _base_slug(nombre)
    slug, n = base, 1
    while Gorra.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug


def _slug_con_sufijo_aleatorio(nombre: str) -> str:
    """Genera un slug único con sufijo aleatorio para colisiones concurrentes."""
    base = _base_slug(nombre)
    for _ in range(MAX_REINTENTOS_SLUG):
        candidato = f"{base}-{uuid.uuid4().hex[:6]}"
        if not Gorra.objects.filter(slug=candidato).exists():
            return candidato
    return f"gorra-{uuid.uuid4().hex[:12]}"


def _html_miniatura(campo: Any, alt: str, tamano: int, texto_vacio: str) -> str:
    """Renderiza una miniatura HTML segura o un texto de respaldo si no existe.

    Args:
        campo: Campo `ImageFieldFile` a mostrar.
        alt: Texto alternativo para la imagen.
        tamano: Ancho y alto en píxeles.
        texto_vacio: Texto devuelto si no hay archivo disponible.

    Returns:
        HTML seguro con la miniatura o el texto de respaldo.
    """
    url = url_archivo_segura(campo)
    if url:
        return format_html(
            '<img src="{}" alt="{}" width="{}" height="{}" loading="lazy">',
            url,
            alt,
            tamano,
            tamano,
        )
    return texto_vacio


class AyudaImagenMixin:
    """Inyecta el texto de ayuda de límites desde settings en campos `imagen`."""

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        """Agrega formatos, peso máximo y dimensiones al campo `imagen`."""
        campo = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "imagen" and campo is not None:
            campo.help_text = texto_ayuda_imagen()
        return campo


class ImagenGorraInline(AyudaImagenMixin, admin.TabularInline):
    """Galería en línea para cargar múltiples ángulos adicionales por gorra."""

    model = ImagenGorra
    extra = 1
    fields = ("imagen", "vista_previa", "orden")
    readonly_fields = ("vista_previa",)

    @admin.display(description="Vista previa")
    def vista_previa(self, obj: ImagenGorra) -> str:
        """Muestra la miniatura de la foto adicional en la tabla en línea."""
        return _html_miniatura(
            obj.imagen_miniatura, "Miniatura adicional", 100, "Sin imagen todavía"
        )


@admin.register(Gorra)
class GorraAdmin(AyudaImagenMixin, admin.ModelAdmin):
    """Administración de gorras: lista, búsqueda, filtros y vista previa."""

    list_display = ("miniatura_lista", "nombre", "precio", "activa", "creada_en")
    list_display_links = ("miniatura_lista",)
    list_editable = ("nombre", "precio", "activa")
    change_list_template = "admin/catalogo/gorra/change_list.html"
    change_form_template = "admin/catalogo/gorra/change_form.html"
    list_filter = ("activa", "creada_en")
    search_fields = ("nombre", "slug")
    prepopulated_fields = {"slug": ("nombre",)}
    inlines = (ImagenGorraInline,)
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
        """Muestra la miniatura de la gorra en el formulario."""
        return _html_miniatura(
            obj.imagen_miniatura,
            f"Miniatura de {obj.nombre}",
            200,
            "Sin imagen todavía",
        )

    @admin.display(description="Foto")
    def miniatura_lista(self, obj: Gorra) -> str:
        """Muestra una miniatura pequeña en la lista."""
        return _html_miniatura(obj.imagen_miniatura, "", 50, "Sin foto")

    def get_urls(self) -> list:
        """Agrega las vistas de carga múltiple y subida masiva de fotos extra."""
        propias = [
            path(
                "carga-multiple/",
                self.admin_site.admin_view(self.carga_multiple_view),
                name="catalogo_gorra_carga_multiple",
            ),
            path(
                "<path:object_id>/subir-fotos/",
                self.admin_site.admin_view(self.subir_fotos_view),
                name="catalogo_gorra_subir_fotos",
            ),
        ]
        return propias + super().get_urls()

    def carga_multiple_view(self, request: HttpRequest) -> HttpResponse:
        """Muestra el formulario de carga múltiple y procesa el envío.

        Raises:
            PermissionDenied: Si el usuario no puede agregar gorras.
        """
        if not self.has_add_permission(request):
            raise PermissionDenied
        if request.method == "POST":
            archivos = request.FILES.getlist("archivos")
            if not archivos:
                messages.error(request, "No elegiste ningún archivo.")
            elif len(archivos) > settings.CARGA_MULTIPLE_MAX_ARCHIVOS:
                messages.error(
                    request,
                    f"Elegiste {len(archivos)} archivos y el máximo es "
                    f"{settings.CARGA_MULTIPLE_MAX_ARCHIVOS} por envío. No se cargó ninguno.",
                )
            else:
                for archivo in archivos:
                    self._cargar_archivo(request, archivo)
                lista = reverse("admin:catalogo_gorra_changelist")
                return HttpResponseRedirect(f"{lista}?activa__exact=0")
        formatos = ", ".join(f.upper() for f in settings.IMAGEN_FORMATOS_PERMITIDOS)
        contexto = {
            **self.admin_site.each_context(request),
            "title": "Carga múltiple de gorras",
            "opts": self.model._meta,
            "maximo": settings.CARGA_MULTIPLE_MAX_ARCHIVOS,
            "formatos_texto": formatos,
            "peso_maximo_mb": settings.IMAGEN_PESO_MAXIMO_MB,
        }
        return TemplateResponse(
            request, "admin/catalogo/gorra/carga_multiple.html", contexto
        )

    def _cargar_archivo(self, request: HttpRequest, archivo: Any) -> None:
        """Crea una gorra inactiva con un archivo, tolerando colisiones de slug.

        La limpieza de archivos ante fallos de BD la garantiza `Gorra.save()`.
        """
        nombre_original = sanear_para_log(getattr(archivo, "name", ""), 120) or "archivo"
        nombre = nombre_desde_archivo(nombre_original)

        for intento in range(MAX_REINTENTOS_SLUG):
            slug = (
                slug_unico(nombre)
                if intento == 0
                else _slug_con_sufijo_aleatorio(nombre)
            )
            _rebobinar(archivo)
            gorra = Gorra(
                nombre=nombre,
                slug=slug,
                precio=0,
                activa=False,
                imagen=archivo,
            )
            try:
                with transaction.atomic():
                    gorra.full_clean()
                    gorra.save()
            except ValidationError as exc:
                self._rechazar(request, nombre_original, " ".join(exc.messages))
                return
            except IntegrityError:
                if intento < MAX_REINTENTOS_SLUG - 1:
                    logger.warning(
                        "Colisión de slug al cargar %r (intento %d); reintentando.",
                        nombre_original,
                        intento + 1,
                    )
                    continue
                logger.error(
                    "Falló la carga de %r tras reintentos por colisión de slug.",
                    nombre_original,
                    exc_info=True,
                )
                self._rechazar(
                    request, nombre_original, "Ocurrió un problema al guardarla."
                )
                return
            except DatabaseError:
                logger.error("Falló la carga de %r.", nombre_original, exc_info=True)
                self._rechazar(
                    request, nombre_original, "Ocurrió un problema al guardarla."
                )
                return
            else:
                messages.success(
                    request,
                    f"{nombre_original}: se cargó como «{gorra.nombre}» (inactiva).",
                )
                return

    def _rechazar(
        self, request: HttpRequest, nombre_archivo: str, motivo: str
    ) -> None:
        """Registra un mensaje de rechazo legible para quien administra."""
        messages.error(request, f"{nombre_archivo}: no se cargó. {motivo}")

    def subir_fotos_view(
        self, request: HttpRequest, object_id: str
    ) -> HttpResponse:
        """Permite subir múltiples fotos adicionales a una misma gorra existente.

        Raises:
            PermissionDenied: Si el usuario no tiene permiso para editar la gorra.
        """
        gorra = get_object_or_404(Gorra, pk=object_id)
        if not self.has_change_permission(request, gorra):
            raise PermissionDenied

        if request.method == "POST":
            archivos = request.FILES.getlist("archivos")
            if not archivos:
                messages.error(request, "No elegiste ningún archivo.")
            elif len(archivos) > settings.CARGA_MULTIPLE_MAX_ARCHIVOS:
                messages.error(
                    request,
                    f"Elegiste {len(archivos)} archivos y el máximo es "
                    f"{settings.CARGA_MULTIPLE_MAX_ARCHIVOS} por envío. No se cargó ninguno.",
                )
            else:
                ultimo_orden = (
                    gorra.imagenes_extra.aggregate(maximo=Max("orden"))["maximo"] or 0
                )
                siguiente_orden = ultimo_orden + 1
                cargadas = 0
                for archivo in archivos:
                    if self._cargar_foto_extra(
                        request, gorra, archivo, siguiente_orden
                    ):
                        siguiente_orden += 1
                        cargadas += 1
                if cargadas:
                    messages.success(
                        request,
                        f"Se agregaron {cargadas} foto(s) a «{gorra.nombre}».",
                    )
                return HttpResponseRedirect(
                    reverse("admin:catalogo_gorra_change", args=[gorra.pk])
                )

        formatos = ", ".join(f.upper() for f in settings.IMAGEN_FORMATOS_PERMITIDOS)
        contexto = {
            **self.admin_site.each_context(request),
            "title": f"Subir varias fotos — {gorra.nombre}",
            "opts": self.model._meta,
            "gorra": gorra,
            "maximo": settings.CARGA_MULTIPLE_MAX_ARCHIVOS,
            "formatos_texto": formatos,
            "peso_maximo_mb": settings.IMAGEN_PESO_MAXIMO_MB,
        }
        return TemplateResponse(
            request, "admin/catalogo/gorra/subir_fotos.html", contexto
        )

    def _cargar_foto_extra(
        self, request: HttpRequest, gorra: Gorra, archivo: Any, orden: int
    ) -> bool:
        """Valida y guarda una foto adicional en la galería de `gorra`.

        Returns:
            `True` si la foto se guardó correctamente; `False` si fue rechazada.
        """
        nombre_original = sanear_para_log(getattr(archivo, "name", ""), 120) or "archivo"
        _rebobinar(archivo)
        extra = ImagenGorra(gorra=gorra, imagen=archivo, orden=orden)
        try:
            with transaction.atomic():
                extra.full_clean()
                extra.save()
        except ValidationError as exc:
            self._rechazar(request, nombre_original, " ".join(exc.messages))
            return False
        except DatabaseError:
            logger.error(
                "Falló la subida de foto extra %r para gorra %s.",
                nombre_original,
                gorra.pk,
                exc_info=True,
            )
            self._rechazar(
                request, nombre_original, "Ocurrió un problema al guardarla."
            )
            return False
        return True


@admin.register(ClienteSatisfecho)
class ClienteSatisfechoAdmin(AyudaImagenMixin, admin.ModelAdmin):
    """Administración de testimonios y fotos de entrega de clientes."""

    list_display = ("miniatura_lista", "nombre", "ciudad", "activo", "orden", "creado_en")
    list_display_links = ("miniatura_lista", "nombre")
    list_editable = ("activo", "orden")
    list_filter = ("activo", "creado_en")
    search_fields = ("nombre", "ciudad", "comentario")
    fields = (
        "nombre",
        "ciudad",
        "comentario",
        "imagen",
        "vista_previa",
        "orden",
        "activo",
        "creado_en",
    )
    readonly_fields = ("vista_previa", "creado_en")

    @admin.display(description="Foto")
    def miniatura_lista(self, obj: ClienteSatisfecho) -> str:
        """Muestra una miniatura pequeña en la lista de clientes."""
        return _html_miniatura(obj.imagen_miniatura, "", 50, "Sin foto")

    @admin.display(description="Vista previa")
    def vista_previa(self, obj: ClienteSatisfecho) -> str:
        """Muestra la miniatura de la foto del cliente en el formulario."""
        return _html_miniatura(
            obj.imagen_miniatura,
            f"Entrega de {obj.nombre}",
            200,
            "Sin imagen todavía",
        )


class SoloPermisosDelCatalogoMixin:
    """Limita el campo `campo_permisos` a `catalogo` preservando otras apps."""

    campo_permisos: str = ""

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        """Ofrece solo permisos de `catalogo` en el campo declarado."""
        if self.campo_permisos and db_field.name == self.campo_permisos:
            kwargs["queryset"] = permisos_del_catalogo()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def save_related(self, request, form, formsets, change) -> None:
        """Preserva permisos previos de otras apps al guardar un registro existente."""
        permisos_otras_apps: list[int] = []
        if (
            change
            and self.campo_permisos
            and self.campo_permisos in form.cleaned_data
            and form.instance.pk is not None
        ):
            permisos_otras_apps = list(
                getattr(form.instance, self.campo_permisos)
                .exclude(content_type__app_label=Gorra._meta.app_label)
                .values_list("pk", flat=True)
            )

        super().save_related(request, form, formsets, change)

        if permisos_otras_apps:
            getattr(form.instance, self.campo_permisos).add(*permisos_otras_apps)


class GrupoAdmin(SoloPermisosDelCatalogoMixin, GroupAdmin):
    """Administración de grupos con permisos solo del catálogo."""

    campo_permisos = "permissions"


class UsuarioAdmin(SoloPermisosDelCatalogoMixin, UserAdmin):
    """Administración de usuarios con permisos solo del catálogo."""

    campo_permisos = "user_permissions"


for _modelo, _clase in ((Group, GrupoAdmin), (get_user_model(), UsuarioAdmin)):
    if admin.site.is_registered(_modelo):
        admin.site.unregister(_modelo)
    admin.site.register(_modelo, _clase)
