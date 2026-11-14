"""Configuración de producción: hereda de `base` y solo define diferencias."""

from .base import *  # noqa: F401,F403

LOGGING['root']['level'] = 'WARNING'
