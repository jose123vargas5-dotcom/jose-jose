"""Señales de la app `catalogo`: limpieza de imágenes huérfanas y auditoría de acceso."""

import logging
from typing import Any

from django.contrib.auth.signals import user_login_failed
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from django.http import HttpRequest

from .models import ClienteSatisfecho, Gorra, ImagenGorra
from .seguridad import obtener_ip_cliente, sanear_para_log

logger = logging.getLogger(__name__)

CAMPOS_ARCHIVO = ("imagen", "imagen_miniatura")


def borrar_archivo(almacenamiento: Any, nombre: str) -> None:
    """Borra un archivo del almacenamiento sin fallar si ya no existe.

    Args:
        almacenamiento: Almacenamiento de Django que contiene el archivo.
        nombre: Ruta del archivo dentro del almacenamiento.
    """
    nombre_seguro = sanear_para_log(nombre, 200)
    try:
        if not almacenamiento.exists(nombre):
            logger.warning(
                "El archivo %s ya no existe; no hay nada que borrar.",
                nombre_seguro,
            )
            return
        almacenamiento.delete(nombre)
    except OSError:
        logger.error("No se pudo borrar el archivo %s.", nombre_seguro, exc_info=True)


def _programar_borrado(sender: type[Gorra | ImagenGorra], nombres: list[str]) -> None:
    """Programa el borrado de archivos para cuando la transacción se confirme.

    Args:
        sender: Modelo dueño de los campos de archivo.
        nombres: Rutas de los archivos a borrar.
    """
    almacenamiento = sender._meta.get_field("imagen").storage

    def borrar() -> None:
        """Borra todos los archivos de la lista."""
        for nombre in nombres:
            borrar_archivo(almacenamiento, nombre)

    if nombres:
        transaction.on_commit(borrar)


@receiver(pre_save, sender=Gorra)
@receiver(pre_save, sender=ImagenGorra)
@receiver(pre_save, sender=ClienteSatisfecho)
def recordar_archivos_anteriores(
    sender: type[Gorra | ImagenGorra | ClienteSatisfecho],
    instance: Gorra | ImagenGorra | ClienteSatisfecho,
    raw: bool = False,
    **kwargs: Any,
) -> None:
    """Anota los archivos que tenía el registro antes de guardar.

    Args:
        sender: Modelo que envía la señal.
        instance: Registro que se va a guardar.
        raw: True si se guarda desde una carga de fixtures (se ignora).
        **kwargs: Resto de argumentos de la señal.
    """
    instance._archivos_a_borrar = []
    if raw or instance.pk is None:
        return
    anteriores = sender.objects.filter(pk=instance.pk).values(*CAMPOS_ARCHIVO).first()
    if anteriores is None:
        return
    for campo in CAMPOS_ARCHIVO:
        anterior = anteriores[campo]
        if anterior and anterior != getattr(instance, campo).name:
            instance._archivos_a_borrar.append(anterior)


@receiver(post_save, sender=Gorra)
@receiver(post_save, sender=ImagenGorra)
@receiver(post_save, sender=ClienteSatisfecho)
def borrar_archivos_reemplazados(
    sender: type[Gorra | ImagenGorra | ClienteSatisfecho],
    instance: Gorra | ImagenGorra | ClienteSatisfecho,
    **kwargs: Any,
) -> None:
    """Borra los archivos reemplazados una vez confirmada la transacción.

    Args:
        sender: Modelo que envía la señal.
        instance: Registro ya guardado.
        **kwargs: Resto de argumentos de la señal.
    """
    nombres = getattr(instance, "_archivos_a_borrar", [])
    instance._archivos_a_borrar = []
    _programar_borrado(sender, nombres)


@receiver(post_delete, sender=Gorra)
@receiver(post_delete, sender=ImagenGorra)
@receiver(post_delete, sender=ClienteSatisfecho)
def borrar_archivos_de_gorra_eliminada(
    sender: type[Gorra | ImagenGorra | ClienteSatisfecho],
    instance: Gorra | ImagenGorra | ClienteSatisfecho,
    **kwargs: Any,
) -> None:
    """Borra la imagen y la miniatura de un registro eliminado.

    Args:
        sender: Modelo que envía la señal.
        instance: Registro eliminado.
        **kwargs: Resto de argumentos de la señal.
    """
    nombres = [
        getattr(instance, campo).name
        for campo in CAMPOS_ARCHIVO
        if getattr(instance, campo)
    ]
    _programar_borrado(sender, nombres)


@receiver(user_login_failed)
def registrar_login_fallido(
    sender: Any,
    credentials: dict[str, Any],
    request: HttpRequest | None = None,
    **kwargs: Any,
) -> None:
    """Registra cada intento fallido de inicio de sesión saneando entrada (CWE-117).

    Nunca registra contraseñas ni otros secretos; utiliza la misma extracción
    segura de IP que `RateLimitMiddleware`.

    Args:
        sender: Origen que emite la señal de autenticación.
        credentials: Credenciales enviadas en el intento (solo se lee el usuario).
        request: Petición HTTP asociada, si está disponible.
        **kwargs: Resto de argumentos de la señal.
    """
    usuario = sanear_para_log(credentials.get("username") or "", 100) or "<vacío>"
    ip = sanear_para_log(obtener_ip_cliente(request), 45)
    logger.warning(
        "Intento fallido de inicio de sesión para el usuario '%s' desde la IP %s.",
        usuario,
        ip,
    )
