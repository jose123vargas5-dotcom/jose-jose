"""Vistas públicas de la app `catalogo`."""

from django.db.models import QuerySet
from django.views.generic import ListView

from .models import Gorra

GORRAS_POR_PAGINA = 12


class GorraListView(ListView):
    """Lista paginada de las gorras activas.

    Una página inexistente (`?page=999` o `?page=abc`) responde 404.
    """

    model = Gorra
    template_name = "catalogo/lista.html"
    context_object_name = "gorras"
    paginate_by = GORRAS_POR_PAGINA

    def get_queryset(self) -> QuerySet[Gorra]:
        """Devuelve las gorras activas, más nuevas primero.

        El orden es explícito y `-id` desempata gorras creadas en el mismo
        instante, para que la paginación sea estable. Solo se cargan los
        campos que usa la plantilla.

        Returns:
            Queryset de gorras activas.
        """
        return (
            Gorra.objects.filter(activa=True)
            .only("id", "nombre", "slug", "precio", "imagen_miniatura")
            .order_by("-creada_en", "-id")
        )
