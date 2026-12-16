"""Middlewares de seguridad de la app `catalogo`."""

import logging
from collections.abc import Callable

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse

from .seguridad import obtener_ip_cliente, sanear_para_log

logger = logging.getLogger(__name__)


def _ruta_login_admin() -> str:
    """Construye la ruta de login del admin a partir de `settings.ADMIN_URL`."""
    admin_slug = (getattr(settings, "ADMIN_URL", "admin/") or "admin/").strip().strip("/")
    return f"/{admin_slug}/login" if admin_slug else "/admin/login"


def _obtener_ambito_y_limite(request: HttpRequest) -> tuple[str, int] | None:
    """Determina el ámbito protegido y su límite para la petición recibida.

    Args:
        request: Petición HTTP entrante.

    Returns:
        Tupla `(ambito, limite)` si la ruta está protegida, o `None`.
    """
    if request.method == "POST" and request.path.rstrip("/") == _ruta_login_admin():
        return "login", settings.RATE_LIMIT_LOGIN_MAX
    if request.method in ("GET", "HEAD") and (
        request.path
        in (
            "/",
            "/nosotros/",
            "/preguntas-frecuentes/",
            "/envios-y-cambios/",
            "/privacidad/",
            "/cookies/",
        )
        or request.path.startswith("/gorras/")
    ):
        return "catalogo", settings.RATE_LIMIT_CATALOGO_MAX
    return None


def _incrementar_contador(clave: str, ventana: int) -> int:
    """Incrementa de forma segura el contador de ventana fija en caché.

    Si el backend de caché presenta un fallo de E/S momentáneo, registra el
    error y degrada devolviendo `1` para evitar indisponibilidad total.

    Args:
        clave: Clave única de caché para el ámbito e IP.
        ventana: Duración de la ventana en segundos.

    Returns:
        Cantidad acumulada de peticiones en la ventana actual.
    """
    try:
        if cache.add(clave, 1, timeout=ventana):
            return 1
        try:
            return cache.incr(clave)
        except ValueError:
            # La clave expiró justo entre `add` e `incr`; se reinicia la ventana.
            cache.set(clave, 1, timeout=ventana)
            return 1
    except OSError:
        logger.error(
            "Error al acceder al caché en RateLimitMiddleware para clave %s.",
            sanear_para_log(clave, 80),
            exc_info=True,
        )
        return 1


class RateLimitMiddleware:
    """Interceptor que limita peticiones por IP contra bots y fuerza bruta."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        """Inicializa el middleware con el siguiente manejador de la cadena.

        Args:
            get_response: Siguiente callable en la cadena de middlewares.
        """
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Evalúa el límite por IP antes de delegar a la vista.

        Args:
            request: Petición HTTP entrante.

        Returns:
            Respuesta HTTP 429 si se excede el límite, o la respuesta de la vista.
        """
        objetivo = _obtener_ambito_y_limite(request)
        if objetivo is None:
            return self.get_response(request)

        ambito, limite = objetivo
        ventana = settings.RATE_LIMIT_VENTANA_SEG
        ip = obtener_ip_cliente(request)
        clave = f"ratelimit:{ambito}:{ip}"
        cuenta = _incrementar_contador(clave, ventana)

        if cuenta > limite:
            logger.warning(
                "Límite de peticiones excedido en %s desde IP %s (%d/%d en %ds).",
                ambito,
                sanear_para_log(ip, 45),
                cuenta,
                limite,
                ventana,
            )
            respuesta = HttpResponse(
                f"Demasiadas solicitudes. El límite permitido es de {limite} cada "
                f"{ventana} segundos. Por favor, intenta de nuevo más tarde.",
                status=429,
                content_type="text/plain; charset=utf-8",
            )
            respuesta["Retry-After"] = str(ventana)
            return respuesta

        return self.get_response(request)
