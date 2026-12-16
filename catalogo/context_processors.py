"""Procesadores de contexto públicos de la app `catalogo`."""

import re
from urllib.parse import urlparse

from django.conf import settings
from django.http import HttpRequest

HOSTS_INSTAGRAM = frozenset({"instagram.com", "www.instagram.com"})
HOSTS_TIKTOK = frozenset({"tiktok.com", "www.tiktok.com"})


def _url_social_segura(valor: object, hosts_permitidos: frozenset[str]) -> str:
    """Valida que una URL de red social use `https:` y un dominio oficial.

    Args:
        valor: Valor leído desde `settings`.
        hosts_permitidos: Dominios oficiales permitidos para esa red social.

    Returns:
        URL limpia si es válida y segura, o cadena vacía.
    """
    crudo = str(valor or "").strip()
    if not crudo:
        return ""
    parsed = urlparse(crudo)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in hosts_permitidos:
        return ""
    return crudo


def configuracion_catalogo(request: HttpRequest) -> dict[str, str]:
    """Expone configuración pública centralizada del catálogo a las plantillas.

    Args:
        request: Petición HTTP actual.

    Returns:
        Diccionario con WhatsApp (`whatsapp_telefono`, `whatsapp_base_url`) y
        redes sociales validadas (`instagram_url`, `tiktok_url`).
    """
    bruto = getattr(settings, "WHATSAPP_TELEFONO", "") or ""
    telefono = re.sub(r"\D", "", str(bruto))
    whatsapp_base_url = f"https://wa.me/{telefono}" if telefono else "https://wa.me/"
    instagram_raw = getattr(settings, "INSTAGRAM_URL", "")
    tiktok_raw = getattr(settings, "TIKTOK_URL", "")
    instagram_url = _url_social_segura(instagram_raw, HOSTS_INSTAGRAM)
    tiktok_url = _url_social_segura(tiktok_raw, HOSTS_TIKTOK)
    if getattr(settings, "DEBUG", False):
        if not str(instagram_raw or "").strip():
            instagram_url = "https://www.instagram.com/"
        if not str(tiktok_raw or "").strip():
            tiktok_url = "https://www.tiktok.com/"
    return {
        "whatsapp_telefono": telefono,
        "whatsapp_base_url": whatsapp_base_url,
        "instagram_url": instagram_url,
        "tiktok_url": tiktok_url,
    }
