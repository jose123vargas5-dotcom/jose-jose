"""Modelos de la app `catalogo`."""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Gorra(models.Model):
    """Una gorra del catálogo.

    Attributes:
        nombre: Nombre visible de la gorra (obligatorio).
        slug: Identificador único para usar en URLs.
        precio: Precio en la moneda local; no puede ser negativo.
        imagen: Imagen principal (opcional). Se valida en la 2.2.
        imagen_miniatura: Miniatura generada automáticamente (se llena en la 2.3).
        activa: Indica si la gorra se muestra en el catálogo.
        creada_en: Fecha y hora de creación.
    """

    nombre = models.CharField("nombre", max_length=120)
    slug = models.SlugField("slug", max_length=140, unique=True)
    precio = models.DecimalField(
        "precio",
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0"), message="El precio no puede ser negativo."
            )
        ],
    )
    # FileField y no ImageField: ImageField exige Pillow, que se instala en la 2.2.
    imagen = models.FileField("imagen", upload_to="gorras/", blank=True)
    imagen_miniatura = models.FileField(
        "miniatura", upload_to="gorras/", blank=True, editable=False
    )
    activa = models.BooleanField("activa", default=True)
    creada_en = models.DateTimeField("creada en", auto_now_add=True)

    class Meta:
        """Opciones del modelo."""

        ordering = ["-creada_en"]
        verbose_name = "gorra"
        verbose_name_plural = "gorras"
        indexes = [
            models.Index(fields=["activa"], name="gorra_activa_idx"),
            models.Index(fields=["creada_en"], name="gorra_creada_en_idx"),
        ]

    def __str__(self) -> str:
        """Devuelve el nombre de la gorra.

        Returns:
            El nombre de la gorra.
        """
        return self.nombre
