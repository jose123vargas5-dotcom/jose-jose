"""Rutas de la app `catalogo`."""

from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.GorraListView.as_view(), name="lista"),
    path(
        "gorras/<slug:slug>/fotos/",
        views.GorraFotosView.as_view(),
        name="gorra_fotos",
    ),
    path(
        "nosotros/",
        views.PaginaConMuestraView.as_view(
            template_name="catalogo/nosotros.html",
            limite_muestra=3,
        ),
        name="nosotros",
    ),
    path(
        "preguntas-frecuentes/",
        views.PaginaConMuestraView.as_view(
            template_name="catalogo/preguntas_frecuentes.html",
            limite_muestra=1,
        ),
        name="preguntas_frecuentes",
    ),
    path(
        "envios-y-cambios/",
        views.PaginaInformativaView.as_view(
            template_name="catalogo/politicas_envios.html"
        ),
        name="politica_envios",
    ),
    path(
        "privacidad/",
        views.PaginaInformativaView.as_view(
            template_name="catalogo/politicas_privacidad.html"
        ),
        name="politica_privacidad",
    ),
    path(
        "cookies/",
        views.PaginaInformativaView.as_view(
            template_name="catalogo/politicas_cookies.html"
        ),
        name="politica_cookies",
    ),
]
