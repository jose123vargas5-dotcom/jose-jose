"""Administración de la app `catalogo`."""

from django.contrib import admin
from django.utils.html import format_html

from .models import Gorra


@admin.register(Gorra)
class GorraAdmin(admin.ModelAdmin):
    """Administración de gorras: lista, búsqueda, filtros y vista previa."""

    list_display = ("nombre", "precio", "activa", "creada_en")
    list_editable = ("activa",)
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
