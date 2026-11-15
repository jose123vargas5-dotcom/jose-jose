"""Rutas de la app `catalogo`."""

from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.GorraListView.as_view(), name="lista"),
]
