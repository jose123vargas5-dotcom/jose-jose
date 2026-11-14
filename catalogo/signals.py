"""Señales de la app `catalogo`: limpieza de archivos de imagen huérfanos."""

import logging
from typing import Any

from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Gorra

logger = logging.getLogger(__name__)

CAMPOS_ARCHIVO = ("imagen", "imagen_miniatura")


def borrar_archivo(almacenamiento: Any, nombre: str) -> None:
    """Borra un archivo del almacenamiento sin fallar si ya no existe.

    Args:
        almacenamiento: Almacenamiento de Django que contiene el archivo.
        nombre: Ruta del archivo dentro del almacenamiento.
    """
    try:
        if not almacenamiento.exists(nombre):
            logger.warning("El archivo %s ya no existe; no hay nada que borrar.", nombre)
            return
        almacenamiento.delete(nombre)
    except OSError:
        logger.error("No se pudo borrar el archivo %s.", nombre, exc_info=True)


def _programar_borrado(nombres: list[str]) -> None:
    """Programa el borrado de archivos para cuando la transacción se confirme.

    Args:
        nombres: Rutas de los archivos a borrar.
    """
    almacenamiento = Gorra._meta.get_field("imagen").storage

    def borrar() -> None:
        """Borra todos los archivos de la lista."""
        for nombre in nombres:
            borrar_archivo(almacenamiento, nombre)

    if nombres:
        transaction.on_commit(borrar)


@receiver(pre_save, sender=Gorra)
def recordar_archivos_anteriores(
    sender: type[Gorra], instance: Gorra, raw: bool = False, **kwargs: Any
) -> None:
    """Anota los archivos que tenía la gorra antes de guardar.

    Args:
        sender: Modelo que envía la señal.
        instance: Gorra que se va a guardar.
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
def borrar_archivos_reemplazados(
    sender: type[Gorra], instance: Gorra, **kwargs: Any
) -> None:
    """Borra los archivos reemplazados una vez confirmada la transacción.

    Args:
        sender: Modelo que envía la señal.
        instance: Gorra ya guardada.
        **kwargs: Resto de argumentos de la señal.
    """
    nombres = getattr(instance, "_archivos_a_borrar", [])
    instance._archivos_a_borrar = []
    _programar_borrado(nombres)


@receiver(post_delete, sender=Gorra)
def borrar_archivos_de_gorra_eliminada(
    sender: type[Gorra], instance: Gorra, **kwargs: Any
) -> None:
    """Borra la imagen y la miniatura de una gorra eliminada.

    Args:
        sender: Modelo que envía la señal.
        instance: Gorra eliminada.
        **kwargs: Resto de argumentos de la señal.
    """
    nombres = [
        getattr(instance, campo).name
        for campo in CAMPOS_ARCHIVO
        if getattr(instance, campo)
    ]
    _programar_borrado(nombres)
