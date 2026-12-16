"""Utilidades compartidas de seguridad para logs, IP de cliente y URLs de archivos."""

import ipaddress
import logging
import re
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.templatetags.static import static

logger = logging.getLogger(__name__)

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_ESPACIOS_RE = re.compile(r"\s+")


def sanear_para_log(valor: object, largo_maximo: int = 120) -> str:
    """Elimina caracteres de control/ANSI y acota longitud para prevenir CWE-117.

    Args:
        valor: Valor arbitrario a registrar en logs o mensajes.
        largo_maximo: Longitud máxima permitida del resultado.

    Returns:
        Cadena limpia en una sola línea, truncada si supera `largo_maximo`.
    """
    texto = "" if valor is None else str(valor)
    texto = _ANSI_ESCAPE_RE.sub("", texto)
    texto = _CONTROL_CHARS_RE.sub(" ", texto)
    texto = _ESPACIOS_RE.sub(" ", texto).strip()
    if len(texto) > largo_maximo:
        if largo_maximo > 3:
            return f"{texto[: largo_maximo - 3]}..."
        return texto[:largo_maximo]
    return texto


def _es_proxy_confiable(ip_texto: str) -> bool:
    """Comprueba si una dirección IP pertenece a `settings.TRUSTED_PROXY_IPS`.

    Args:
        ip_texto: Dirección IP en texto plano.

    Returns:
        `True` si coincide con alguna IP o subred CIDR confiable.
    """
    proxies = getattr(settings, "TRUSTED_PROXY_IPS", [])
    if not proxies or not ip_texto:
        return False
    try:
        ip_obj = ipaddress.ip_address(ip_texto)
    except ValueError:
        return False
    for entrada in proxies:
        entrada_limpia = str(entrada).strip()
        if not entrada_limpia:
            continue
        try:
            red = ipaddress.ip_network(entrada_limpia, strict=False)
        except ValueError:
            logger.warning(
                "Entrada inválida en TRUSTED_PROXY_IPS ignorada: %s",
                sanear_para_log(entrada_limpia, 60),
            )
            continue
        if ip_obj in red:
            return True
    return False


def obtener_ip_cliente(request: HttpRequest | None) -> str:
    """Extrae de forma segura la IP real del cliente detrás de un proxy confiable.

    Solo consulta `X-Forwarded-For` si `REMOTE_ADDR` pertenece a
    `settings.TRUSTED_PROXY_IPS`. Recorre la lista de derecha a izquierda para
    evitar falsificación de cabeceras por parte del cliente.

    Args:
        request: Petición HTTP entrante, o `None`.

    Returns:
        Dirección IP saneada del cliente, o `"desconocida"`.
    """
    if request is None:
        return "desconocida"

    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    if not remote_addr:
        return "desconocida"

    if _es_proxy_confiable(remote_addr):
        xff = request.META.get("HTTP_X_FORWARDED_FOR") or ""
        candidatos = [parte.strip() for parte in xff.split(",") if parte.strip()]
        primer_valido: str | None = None
        for candidato in reversed(candidatos):
            try:
                ip_normalizada = str(ipaddress.ip_address(candidato))
            except ValueError:
                continue
            if primer_valido is None:
                primer_valido = ip_normalizada
            if not _es_proxy_confiable(ip_normalizada):
                return sanear_para_log(ip_normalizada, 45) or "desconocida"
        if primer_valido is not None:
            return sanear_para_log(primer_valido, 45) or "desconocida"

    return sanear_para_log(remote_addr, 45) or "desconocida"


def url_archivo_segura(campo: Any) -> str | None:
    """Obtiene la URL de un `FieldFile` solo si existe en el almacenamiento.

    Protege vistas, plantillas y admin ante archivos eliminados del disco o
    fallos del backend de almacenamiento.

    Args:
        campo: Instancia de `FieldFile` / `ImageFieldFile`.

    Returns:
        URL pública del archivo, o `None` si no existe o falla el almacenamiento.
    """
    if not campo or not getattr(campo, "name", ""):
        return None
    try:
        if not campo.storage.exists(campo.name):
            logger.warning(
                "Archivo de media faltante en almacenamiento: %s",
                sanear_para_log(campo.name, 200),
            )
            return None
        return campo.url
    except (ValueError, OSError):
        logger.warning(
            "No se pudo resolver la URL del archivo: %s",
            sanear_para_log(getattr(campo, "name", ""), 200),
            exc_info=True,
        )
        return None


def url_marcador_segura() -> str:
    """Devuelve la URL del marcador `sin-imagen.webp` tolerando falta de manifiesto.

    Returns:
        URL estática del marcador de imagen.
    """
    ruta_relativa = "catalogo/img/sin-imagen.webp"
    try:
        return static(ruta_relativa)
    except ValueError:
        logger.error(
            "No se encontró %s en el manifiesto de archivos estáticos.",
            ruta_relativa,
            exc_info=True,
        )
        base = getattr(settings, "STATIC_URL", "/static/")
        if not base.endswith("/"):
            base = f"{base}/"
        return f"{base}{ruta_relativa}"
