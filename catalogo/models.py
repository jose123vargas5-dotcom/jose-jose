"""Modelos de la app `catalogo`."""

import logging
import uuid
from collections.abc import Callable
from decimal import Decimal
from io import BytesIO
from pathlib import PurePath
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import DatabaseError, models
from django.utils import timezone

from .imagenes import (
    ERRORES_PILLOW,
    LADO_MAXIMO_IMAGEN_PX,
    LADO_MAXIMO_MINIATURA_PX,
    procesar_imagen,
)
from .seguridad import sanear_para_log
from .validators import validar_contenido_imagen, validar_extension, validar_peso

logger = logging.getLogger(__name__)

MENSAJE_PRECIO_CERO = (
    "No se puede activar una gorra con precio 0. "
    "Ponle un precio mayor a 0 o déjala inactiva."
)


def ruta_imagen(instancia: models.Model, nombre_archivo: str) -> str:
    """Genera una ruta segura para guardar una imagen.

    Nunca se usa el nombre original: solo se conserva la extensión en minúsculas
    y se utiliza la fecha local configurada en Django (`timezone.localdate()`).

    Args:
        instancia: Modelo al que pertenece el archivo.
        nombre_archivo: Nombre original del archivo subido.

    Returns:
        Ruta con el formato `gorras/<año>/<mes>/<uuid>.<ext>`.
    """
    extension = PurePath(nombre_archivo or "").suffix.lower().lstrip(".") or "webp"
    hoy = timezone.localdate()
    return f"gorras/{hoy.year}/{hoy.month:02d}/{uuid.uuid4().hex}.{extension}"


def _preparar_stream_imagen(archivo: Any) -> Any:
    """Asegura un stream reutilizable para generar imagen principal y miniatura.

    Args:
        archivo: Archivo de entrada del `FieldFile`.

    Returns:
        El mismo archivo si soporta `seek(0)`, o un `BytesIO` con su contenido.
    """
    metodo_seek = getattr(archivo, "seek", None)
    if callable(metodo_seek):
        try:
            metodo_seek(0)
            return archivo
        except (OSError, ValueError, AttributeError):
            pass
    limite = getattr(settings, "IMAGEN_PESO_MAXIMO_BYTES", 10 * 1024 * 1024) + 1
    datos = archivo.read(limite)
    if isinstance(datos, str):
        datos = datos.encode("utf-8", errors="ignore")
    return BytesIO(datos)


def _actualizar_campos_imagen(instancia: Any, etiqueta: str) -> None:
    """Genera imagen principal y miniatura en memoria si la imagen es nueva.

    Solo después de que ambas se procesaron bien se asignan al modelo,
    así no queda nada a medias si algo falla.

    Args:
        instancia: Modelo con campos `imagen` e `imagen_miniatura`.
        etiqueta: Nombre legible para el registro de errores.

    Raises:
        ValidationError: Si Pillow no puede procesar la imagen.
    """
    if instancia.imagen and not instancia.imagen._committed:
        try:
            fuente = _preparar_stream_imagen(instancia.imagen.file)
            principal = procesar_imagen(fuente, LADO_MAXIMO_IMAGEN_PX)
            miniatura = procesar_imagen(fuente, LADO_MAXIMO_MINIATURA_PX)
        except ERRORES_PILLOW as exc:
            logger.error(
                "No se pudo procesar la imagen de %r: %s",
                sanear_para_log(etiqueta, 120),
                sanear_para_log(exc, 200),
                exc_info=True,
            )
            raise ValidationError(
                {"imagen": "No pudimos procesar la imagen. Prueba con otra foto."}
            ) from exc
        instancia.imagen = principal
        instancia.imagen_miniatura = miniatura
    elif not instancia.imagen and instancia.imagen_miniatura:
        instancia.imagen_miniatura = ""


def _guardar_con_limpieza_huerfanos(
    instancia: Any,
    guardar_super: Callable[..., None],
    *args: Any,
    **kwargs: Any,
) -> None:
    """Ejecuta `super().save()` y limpia archivos recién escritos si falla la BD.

    Evita que queden archivos huérfanos en `MEDIA_ROOT` cuando Django escribe
    los archivos en `FileField.pre_save()` pero la sentencia SQL posterior falla.

    Args:
        instancia: Instancia de `Gorra` o `ImagenGorra`.
        guardar_super: Callable `super().save`.
        *args: Argumentos posicionales para `save`.
        **kwargs: Argumentos con nombre para `save`.
    """
    campos_nuevos = [
        nombre
        for nombre in ("imagen", "imagen_miniatura")
        if getattr(instancia, nombre) and not getattr(instancia, nombre)._committed
    ]
    try:
        guardar_super(*args, **kwargs)
    except (DatabaseError, OSError):
        for nombre in campos_nuevos:
            campo = getattr(instancia, nombre, None)
            if campo and campo._committed and campo.name:
                try:
                    if campo.storage.exists(campo.name):
                        campo.storage.delete(campo.name)
                except OSError:
                    logger.error(
                        "No se pudo limpiar el archivo huérfano %s.",
                        sanear_para_log(campo.name, 200),
                        exc_info=True,
                    )
                campo._committed = False
        raise


class Gorra(models.Model):
    """Una gorra del catálogo.

    Attributes:
        nombre: Nombre visible de la gorra (obligatorio).
        slug: Identificador único para usar en URLs.
        precio: Precio en la moneda local; no puede ser negativo.
        imagen: Imagen principal (opcional); se valida extensión, peso y contenido.
        imagen_miniatura: Miniatura generada automáticamente.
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
            models.Index(
                fields=["activa", "-creada_en", "-id"],
                name="gorra_act_creada_id_idx",
            ),
        ]

    def __str__(self) -> str:
        """Devuelve el nombre de la gorra.

        Returns:
            El nombre de la gorra.
        """
        return self.nombre

    def clean(self) -> None:
        """Impide activar una gorra con precio 0.

        Raises:
            ValidationError: Si la gorra está activa y su precio es 0.
        """
        super().clean()
        if self.activa and self.precio is not None and self.precio == 0:
            raise ValidationError({"activa": MENSAJE_PRECIO_CERO})

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Guarda la gorra reforzando precio > 0 al activar y limpiando huérfanos.

        Una imagen nueva es la que aún no se escribió en el almacenamiento
        (`_committed` es False). Si Pillow o la base de datos fallan, no quedan
        archivos huérfanos.

        Args:
            *args: Argumentos posicionales de `Model.save`.
            **kwargs: Argumentos con nombre de `Model.save`.

        Raises:
            ValidationError: Si está activa con precio 0 o Pillow falla.
        """
        if self.activa and self.precio is not None and self.precio == 0:
            raise ValidationError({"activa": MENSAJE_PRECIO_CERO})
        _actualizar_campos_imagen(self, self.nombre)
        _guardar_con_limpieza_huerfanos(self, super().save, *args, **kwargs)


class ImagenGorra(models.Model):
    """Foto adicional asociada a una gorra del catálogo.

    Attributes:
        gorra: Gorra propietaria de la imagen.
        imagen: Imagen adicional validada y optimizada a WebP (máx. 1200 px).
        imagen_miniatura: Miniatura WebP (máx. 400 px) generada automáticamente.
        orden: Posición de aparición dentro de la galería.
        creada_en: Fecha y hora de creación.
    """

    gorra = models.ForeignKey(
        Gorra,
        on_delete=models.CASCADE,
        related_name="imagenes_extra",
        verbose_name="gorra",
    )
    imagen = models.ImageField(
        "imagen",
        upload_to=ruta_imagen,
        validators=[validar_extension, validar_peso, validar_contenido_imagen],
    )
    imagen_miniatura = models.ImageField(
        "miniatura", upload_to=ruta_imagen, blank=True, editable=False
    )
    orden = models.PositiveSmallIntegerField("orden", default=0)
    creada_en = models.DateTimeField("creada en", auto_now_add=True)

    class Meta:
        """Opciones del modelo."""

        ordering = ["orden", "id"]
        verbose_name = "foto adicional"
        verbose_name_plural = "fotos adicionales"
        indexes = [
            models.Index(
                fields=["gorra", "orden", "id"],
                name="imggorra_gorra_orden_idx",
            ),
        ]

    def _etiqueta_sin_consulta(self, respaldo: str) -> str:
        """Obtiene una etiqueta legible sin disparar consultas SQL adicionales.

        Args:
            respaldo: Texto por defecto si no hay `gorra_id`.

        Returns:
            Nombre de la gorra si ya está en caché, `Gorra #<id>` o `respaldo`.
        """
        if ImagenGorra.gorra.is_cached(self) and self.gorra is not None:
            return self.gorra.nombre
        if self.gorra_id:
            return f"Gorra #{self.gorra_id}"
        return respaldo

    def __str__(self) -> str:
        """Devuelve una etiqueta legible con la gorra y su posición.

        Returns:
            Nombre/ID de la gorra y número de orden sin consultas extra.
        """
        etiqueta = self._etiqueta_sin_consulta("Gorra")
        return f"{etiqueta} (foto #{self.orden})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Guarda la foto adicional procesando imagen y limpiando huérfanos.

        Args:
            *args: Argumentos posicionales de `Model.save`.
            **kwargs: Argumentos con nombre de `Model.save`.

        Raises:
            ValidationError: Si Pillow no puede procesar la imagen.
        """
        etiqueta = self._etiqueta_sin_consulta("foto adicional")
        _actualizar_campos_imagen(self, etiqueta)
        _guardar_con_limpieza_huerfanos(self, super().save, *args, **kwargs)


class ClienteSatisfecho(models.Model):
    """Testimonio o foto de entrega real de un cliente satisfecho.

    Attributes:
        nombre: Nombre o iniciales visibles del cliente.
        ciudad: Ciudad o comuna opcional.
        comentario: Reseña breve del cliente.
        imagen: Foto opcional del cliente o entrega (WebP máx. 1200 px, sin EXIF).
        imagen_miniatura: Miniatura WebP (máx. 400 px) generada automáticamente.
        orden: Posición de aparición (menor número primero).
        activo: Indica si el testimonio es visible en el catálogo público.
        creado_en: Fecha y hora de creación.
    """

    nombre = models.CharField("nombre del cliente", max_length=80)
    ciudad = models.CharField("ciudad o comuna", max_length=60, blank=True)
    comentario = models.CharField("testimonio", max_length=240)
    imagen = models.ImageField(
        "foto de entrega",
        upload_to=ruta_imagen,
        blank=True,
        validators=[validar_extension, validar_peso, validar_contenido_imagen],
    )
    imagen_miniatura = models.ImageField(
        "miniatura", upload_to=ruta_imagen, blank=True, editable=False
    )
    orden = models.PositiveSmallIntegerField("orden", default=0)
    activo = models.BooleanField("activo", default=True)
    creado_en = models.DateTimeField("creado en", auto_now_add=True)

    class Meta:
        """Opciones del modelo."""

        ordering = ["orden", "-creado_en", "-id"]
        verbose_name = "cliente satisfecho"
        verbose_name_plural = "clientes satisfechos"
        indexes = [
            models.Index(
                fields=["activo", "orden", "-creado_en", "-id"],
                name="cliente_act_orden_idx",
            ),
        ]

    def __str__(self) -> str:
        """Devuelve el nombre del cliente (y su ciudad si está definida)."""
        if self.ciudad:
            return f"{self.nombre} ({self.ciudad})"
        return self.nombre

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Procesa la foto si es nueva y guarda limpiando huérfanos ante fallos."""
        _actualizar_campos_imagen(self, self.nombre or "cliente satisfecho")
        _guardar_con_limpieza_huerfanos(self, super().save, *args, **kwargs)
