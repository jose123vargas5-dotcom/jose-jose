"""Configuración de la app `catalogo`."""

from django.apps import AppConfig


class CatalogoConfig(AppConfig):
    """Configuración de la app `catalogo`."""

    name = 'catalogo'

    def ready(self) -> None:
        """Registra las señales de la app."""
        from . import signals  # noqa: F401
