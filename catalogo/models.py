"""Modelos de la app `catalogo`."""

import uuid
from datetime import date
from decimal import Decimal
from pathlib import PurePath

from django.core.validators import MinValueValidator
from django.db import models

from .validators import validar_contenido_imagen, validar_extension, validar_peso


def ruta_imagen(instancia: "Gorra", nombre_archivo: str) -> str:
    """Genera una ruta segura para guardar una imagen.

    Nunca se usa el nombre original: solo se conserva la extensión en minúsculas.

    Args:
        instancia: Gorra a la que pertenece el archivo.
        nombre_archivo: Nombre original del archivo subido.

    Returns:
        Ruta con el formato `gorras/<año>/<mes>/<uuid>.<ext>`.
    """
    extension = PurePath(nombre_archivo).suffix.lower().lstrip(".")
    hoy = date.today()
    return f"gorras/{hoy.year}/{hoy.month:02d}/{uuid.uuid4().hex}.{extension}"


class Gorra(models.Model):
    """Una gorra del catálogo.

    Attributes:
        nombre: Nombre visible de la gorra (obligatorio).
        slug: Identificador único para usar en URLs.
        precio: Precio en la moneda local; no puede ser negativo.
        imagen: Imagen principal (opcional); se valida extensión, peso y contenido.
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
    imagen = models.ImageField(
        "imagen",
        upload_to=ruta_imagen,
        blank=True,
        validators=[validar_extension, validar_peso, validar_contenido_imagen],
    )
    imagen_miniatura = models.ImageField(
        "miniatura", upload_to=ruta_imagen, blank=True, editable=False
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
