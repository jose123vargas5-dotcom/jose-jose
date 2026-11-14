"""Pruebas de la app `catalogo`."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Gorra


class GorraModeloTests(TestCase):
    """Pruebas de validación del modelo `Gorra`."""

    def test_precio_negativo_es_rechazado(self) -> None:
        """Una gorra con precio negativo no pasa `full_clean`."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("-1"))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("precio", ctx.exception.message_dict)

    def test_nombre_vacio_es_rechazado(self) -> None:
        """Una gorra sin nombre no pasa `full_clean`."""
        gorra = Gorra(nombre="", slug="vacia", precio=Decimal("10"))
        with self.assertRaises(ValidationError) as ctx:
            gorra.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_precio_cero_y_sin_imagen_son_validos(self) -> None:
        """Precio 0 es válido y la imagen es opcional."""
        gorra = Gorra(nombre="Gorra", slug="gorra", precio=Decimal("0"))
        gorra.full_clean()
        gorra.save()
        self.assertEqual(str(gorra), "Gorra")
        self.assertTrue(gorra.activa)
