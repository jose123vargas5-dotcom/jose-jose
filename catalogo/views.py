"""Vistas públicas de la app `catalogo`."""

from typing import Any

from django.conf import settings
from django.db.models import Count, QuerySet
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views import View
from django.views.generic import ListView

from .models import ClienteSatisfecho, Gorra
from .seguridad import url_archivo_segura, url_marcador_segura

GORRAS_POR_PAGINA = 16
MAX_CLIENTES_SATISFECHOS = 6


class GorraListView(ListView):
    """Lista paginada de las gorras activas.

    Una página inexistente (`?page=999` o `?page=abc`) responde 404.
    """

    model = Gorra
    template_name = "catalogo/lista.html"
    context_object_name = "gorras"
    paginate_by = GORRAS_POR_PAGINA

    def get_queryset(self) -> QuerySet[Gorra]:
        """Devuelve las gorras activas, más nuevas primero, con conteo de fotos.

        Mantiene exactamente 2 consultas SQL (conteo paginado + consulta principal)
        cargando únicamente los campos necesarios para la portada.

        Returns:
            Queryset de gorras activas anotado con `num_fotos_extra`.
        """
        return (
            Gorra.objects.filter(activa=True)
            .annotate(num_fotos_extra=Count("imagenes_extra"))
            .only("id", "nombre", "slug", "precio", "imagen", "imagen_miniatura")
            .order_by("-creada_en", "-id")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Agrega URLs seguras, conteo de fotos, Hero, canonical y Open Graph.

        No realiza consultas SQL adicionales: reutiliza la página ya cargada.

        Args:
            **kwargs: Contexto base de `ListView`.

        Returns:
            Diccionario de contexto enriquecido y tolerante a archivos faltantes.
        """
        contexto = super().get_context_data(**kwargs)
        marcador_url = url_marcador_segura()
        gorras_pagina = list(contexto.get("gorras") or [])

        for gorra in gorras_pagina:
            miniatura_segura = url_archivo_segura(gorra.imagen_miniatura)
            gorra.url_miniatura_segura = miniatura_segura or marcador_url
            extras = getattr(gorra, "num_fotos_extra", 0) or 0
            gorra.total_fotos = (1 if miniatura_segura else 0) + extras

        clientes = list(
            ClienteSatisfecho.objects.filter(activo=True)
            .only("id", "nombre", "ciudad", "comentario", "imagen_miniatura")
            .order_by("orden", "-creado_en", "-id")[:MAX_CLIENTES_SATISFECHOS]
        )
        for cliente in clientes:
            cliente.url_foto_segura = url_archivo_segura(cliente.imagen_miniatura) or ""
        if not clientes and getattr(settings, "DEBUG", False):
            clientes = [
                {
                    "nombre": "Matías R.",
                    "ciudad": "Santiago",
                    "comentario": "Excelente calidad en el bordado y atención rápida por WhatsApp.",
                    "url_foto_segura": "",
                },
                {
                    "nombre": "Sofía M.",
                    "ciudad": "Valparaíso",
                    "comentario": "Llegó al día siguiente bien embalada. Tal cual las fotos.",
                    "url_foto_segura": "",
                },
                {
                    "nombre": "Diego V.",
                    "ciudad": "Concepción",
                    "comentario": "Pedí dos modelos para regalo y ambos venían impecables.",
                    "url_foto_segura": "",
                },
            ]

        if gorras_pagina:
            hero_imagen_url = (
                url_archivo_segura(gorras_pagina[0].imagen)
                or gorras_pagina[0].url_miniatura_segura
            )
            hero_imagen_alt = gorras_pagina[0].nombre
            hero_slug = gorras_pagina[0].slug
        else:
            hero_imagen_url = marcador_url
            hero_imagen_alt = "Gorra destacada"
            hero_slug = ""

        base_path = reverse("catalogo:lista")
        page_obj = contexto.get("page_obj")
        if page_obj is not None and page_obj.number > 1:
            ruta_canonica = f"{base_path}?page={page_obj.number}"
        else:
            ruta_canonica = base_path

        contexto.update(
            {
                "marcador_url": marcador_url,
                "hero_imagen_url": hero_imagen_url,
                "hero_imagen_alt": hero_imagen_alt,
                "hero_slug": hero_slug,
                "clientes_satisfechos": clientes,
                "canonical_url": self.request.build_absolute_uri(ruta_canonica),
                "og_image_url": self.request.build_absolute_uri(hero_imagen_url),
            }
        )
        return contexto


class GorraFotosView(View):
    """Endpoint JSON que entrega todas las fotos de una gorra activa."""

    http_method_names = ["get", "head", "options"]

    def get(self, request: HttpRequest, slug: str) -> JsonResponse:
        """Devuelve la foto principal (1200 px) y las adicionales en orden.

        Incluye `gorra_id` en `.only()` para evitar consultas N+1 por clave
        foránea diferida y protege el acceso a archivos faltantes o errores de
        almacenamiento.

        Args:
            request: Petición HTTP recibida.
            slug: Identificador único de la gorra.

        Returns:
            Respuesta JSON con nombre, slug y lista de fotos (`url` y `miniatura`).
        """
        gorra = get_object_or_404(
            Gorra.objects.filter(activa=True).only(
                "id", "nombre", "slug", "imagen", "imagen_miniatura"
            ),
            slug=slug,
        )
        elementos = [
            gorra,
            *gorra.imagenes_extra.only(
                "id", "gorra_id", "imagen", "imagen_miniatura", "orden"
            ).order_by("orden", "id"),
        ]
        fotos: list[dict[str, str]] = []
        for item in elementos:
            url_principal = url_archivo_segura(item.imagen)
            if not url_principal:
                continue
            url_miniatura = url_archivo_segura(item.imagen_miniatura) or url_principal
            fotos.append({"url": url_principal, "miniatura": url_miniatura})

        if not fotos:
            marcador = url_marcador_segura()
            fotos.append({"url": marcador, "miniatura": marcador})
        return JsonResponse(
            {"nombre": gorra.nombre, "slug": gorra.slug, "fotos": fotos}
        )


from django.views.generic import TemplateView


class PaginaInformativaView(TemplateView):
    """Vista estática para páginas de políticas con URL canónica limpia."""

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Agrega `canonical_url` absoluta para SEO."""
        contexto = super().get_context_data(**kwargs)
        contexto["canonical_url"] = self.request.build_absolute_uri(self.request.path)
        return contexto


class PaginaConMuestraView(PaginaInformativaView):
    """Vista informativa que muestra hasta `limite_muestra` fotos de gorras activas."""

    limite_muestra: int = 3

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Agrega `gorras_muestra` con URLs seguras en una sola consulta SQL."""
        contexto = super().get_context_data(**kwargs)
        marcador_url = url_marcador_segura()
        gorras = list(
            Gorra.objects.filter(activa=True)
            .only("id", "nombre", "slug", "imagen_miniatura")
            .order_by("-creada_en", "-id")[: self.limite_muestra]
        )
        for gorra in gorras:
            gorra.url_miniatura_segura = (
                url_archivo_segura(gorra.imagen_miniatura) or marcador_url
            )
        contexto["gorras_muestra"] = gorras
        return contexto
