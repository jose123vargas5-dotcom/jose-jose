"""Pruebas de seguridad OWASP: SQLi, XSS, CWE-117, rate limit, proxy, cabeceras y deploy."""

import importlib
import os
import subprocess
import sys
from decimal import Decimal

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import clear_url_caches, reverse

import config.urls as modulo_urls
from catalogo.models import Gorra

from .helpers import CacheLimpioMixin, crear_gorras


class SeguridadSqlXssYBotsTests(CacheLimpioMixin, TestCase):
    """Pruebas de resistencia ante SQLi, XSS almacenado, log injection, bots y proxies."""

    def test_inyeccion_sql_en_parametro_page_no_compromete_datos(self) -> None:
        """Payloads SQLi en `?page=` devuelven 404 limpio sin alterar ni exponer datos."""
        crear_gorras(2)
        payloads = (
            "1' OR '1'='1",
            "1; DROP TABLE catalogo_gorra;--",
            "1 UNION SELECT password FROM auth_user--",
            "-1 OR 1=1",
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                r = self.client.get(reverse("catalogo:lista"), {"page": payload})
                self.assertEqual(r.status_code, 404)
                html = r.content.decode()
                for prohibido in ("Traceback", "SELECT", "OperationalError"):
                    self.assertNotIn(prohibido, html)
        self.assertEqual(Gorra.objects.count(), 2)

    def test_inyeccion_sql_y_xss_en_nombre_se_escapan_en_html_y_whatsapp(self) -> None:
        """Un nombre con SQLi y `<script>` no ejecuta SQL ni XSS y se codifica en WhatsApp."""
        nombre_malicioso = (
            "Gorra '; DROP TABLE catalogo_gorra;-- <script>alert('xss')</script>"
        )
        Gorra.objects.create(
            nombre=nombre_malicioso,
            slug="gorra-xss-sqli",
            precio=Decimal("12990"),
            activa=True,
        )
        with self.assertNumQueries(3):
            r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Gorra.objects.count(), 1)
        html = r.content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("%3Cscript%3E", html)

    def test_login_fallido_se_registra_y_fuerza_bruta_se_bloquea_con_429(self) -> None:
        """Registra intentos fallidos vía señal y bloquea el exceso con HTTP 429."""
        login_url = reverse("admin:login")
        for intento in range(settings.RATE_LIMIT_LOGIN_MAX):
            with self.subTest(intento=intento + 1):
                with self.assertLogs("catalogo.signals", level="WARNING") as logs_signal:
                    r = self.client.post(
                        login_url,
                        {"username": "atacante", "password": f"clave-{intento}"},
                    )
                self.assertEqual(r.status_code, 200)
                salida = "\n".join(logs_signal.output)
                self.assertIn("atacante", salida)
                self.assertIn("127.0.0.1", salida)
                self.assertNotIn(f"clave-{intento}", salida)

        with self.assertLogs("catalogo.middleware", level="WARNING") as logs_mw:
            r_bloqueado = self.client.post(
                login_url, {"username": "atacante", "password": "extra"}
            )
        self.assertEqual(r_bloqueado.status_code, 429)
        self.assertEqual(
            r_bloqueado["Retry-After"], str(settings.RATE_LIMIT_VENTANA_SEG)
        )
        cuerpo = r_bloqueado.content.decode()
        self.assertIn(str(settings.RATE_LIMIT_LOGIN_MAX), cuerpo)
        salida_mw = "\n".join(logs_mw.output)
        self.assertIn("login", salida_mw)
        self.assertIn("127.0.0.1", salida_mw)

    def test_log_injection_cwe_117_en_login_fallido_se_sanea_y_oculta_clave(self) -> None:
        """CRLF y secuencias ANSI en `username` se sanean en el log y nunca se registra la clave."""
        login_url = reverse("admin:login")
        payload_usuario = "admin\r\nWARNING fake\x1b[31m-entry"
        clave_secreta = "SuperSecreta-999!"
        with self.assertLogs("catalogo.signals", level="WARNING") as logs:
            self.client.post(
                login_url,
                {"username": payload_usuario, "password": clave_secreta},
            )
        self.assertEqual(len(logs.output), 1)
        linea = logs.output[0]
        self.assertNotIn("\r", linea)
        self.assertNotIn("\n", linea)
        self.assertNotIn("\x1b", linea)
        self.assertNotIn(clave_secreta, linea)

    def test_rate_limit_bloquea_rafaga_de_bot_en_catalogo_por_ip(self) -> None:
        """Una ráfaga que excede el límite por IP en `/` recibe 429 sin bloquear otras IPs."""
        crear_gorras(1)
        url = reverse("catalogo:lista")
        with override_settings(RATE_LIMIT_CATALOGO_MAX=3):
            for _ in range(3):
                r = self.client.get(url, REMOTE_ADDR="127.0.0.1")
                self.assertEqual(r.status_code, 200)

            with self.assertLogs("catalogo.middleware", level="WARNING"):
                r_bloqueado = self.client.get(url, REMOTE_ADDR="127.0.0.1")
            self.assertEqual(r_bloqueado.status_code, 429)
            self.assertIn("3", r_bloqueado.content.decode())

            r_otra_ip = self.client.get(url, REMOTE_ADDR="10.0.0.2")
            self.assertEqual(r_otra_ip.status_code, 200)

    @override_settings(RATE_LIMIT_CATALOGO_MAX=2, TRUSTED_PROXY_IPS=[])
    def test_x_forwarded_for_no_confiable_es_ignorado(self) -> None:
        """Sin proxy confiable configurado, falsificar `X-Forwarded-For` no evita el 429."""
        url = reverse("catalogo:lista")
        for i in range(2):
            r = self.client.get(
                url, REMOTE_ADDR="198.51.100.5", HTTP_X_FORWARDED_FOR=f"203.0.113.{i}"
            )
            self.assertEqual(r.status_code, 200)
        with self.assertLogs("catalogo.middleware", level="WARNING"):
            r_bloqueado = self.client.get(
                url, REMOTE_ADDR="198.51.100.5", HTTP_X_FORWARDED_FOR="203.0.113.99"
            )
        self.assertEqual(r_bloqueado.status_code, 429)

    @override_settings(RATE_LIMIT_CATALOGO_MAX=2, TRUSTED_PROXY_IPS=["10.0.0.1"])
    def test_proxy_confiable_extrae_ip_real_sin_aceptar_spoofing_izquierdo(self) -> None:
        """Detrás de proxy confiable se aísla cada cliente real usando XFF de derecha a izquierda."""
        url = reverse("catalogo:lista")
        # El cliente intenta falsificar la IP izquierda, pero el proxy anexa su IP real a la derecha.
        for intento in range(2):
            r = self.client.get(
                url,
                REMOTE_ADDR="10.0.0.1",
                HTTP_X_FORWARDED_FOR=f"1.1.1.{intento}, 198.51.100.20",
            )
            self.assertEqual(r.status_code, 200)

        with self.assertLogs("catalogo.middleware", level="WARNING") as logs:
            r_bloqueado = self.client.get(
                url,
                REMOTE_ADDR="10.0.0.1",
                HTTP_X_FORWARDED_FOR="8.8.8.8, 198.51.100.20",
            )
        self.assertEqual(r_bloqueado.status_code, 429)
        self.assertIn("198.51.100.20", "\n".join(logs.output))

        # Otro cliente detrás del mismo proxy no comparte el cupo del primero.
        r_otro = self.client.get(
            url,
            REMOTE_ADDR="10.0.0.1",
            HTTP_X_FORWARDED_FOR="198.51.100.21",
        )
        self.assertEqual(r_otro.status_code, 200)

    def test_cabeceras_de_seguridad_presentes_en_respuestas(self) -> None:
        """Las respuestas incluyen CSP, X-Frame-Options, nosniff y Referrer-Policy."""
        r = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(
            r.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin"
        )
        csp = r.headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertIn("frame-ancestors 'none'", csp)

    def test_admin_url_oculta_responde_404_en_admin_y_aplica_rate_limit_en_nueva_ruta(
        self,
    ) -> None:
        """Una `ADMIN_URL` personalizada oculta `/admin/` con 404 y conserva el 429 en su login."""
        try:
            with override_settings(ADMIN_URL="gestion-caps-secreta/"):
                importlib.reload(modulo_urls)
                clear_url_caches()
                self.assertEqual(self.client.get("/admin/").status_code, 404)
                login_oculto = reverse("admin:login")
                self.assertEqual(login_oculto, "/gestion-caps-secreta/login/")
                for _ in range(settings.RATE_LIMIT_LOGIN_MAX):
                    r = self.client.post(
                        login_oculto, {"username": "x", "password": "y"}
                    )
                    self.assertEqual(r.status_code, 200)
                with self.assertLogs("catalogo.middleware", level="WARNING"):
                    r_429 = self.client.post(
                        login_oculto, {"username": "x", "password": "y"}
                    )
                self.assertEqual(r_429.status_code, 429)
        finally:
            importlib.reload(modulo_urls)
            clear_url_caches()

    def test_manage_check_deploy_pasa_sin_errores_ni_advertencias_en_prod(self) -> None:
        """`manage.py check --deploy` con `config.settings.prod` finaliza limpio (0 issues)."""
        entorno = os.environ.copy()
        entorno.update(
            {
                "DJANGO_SETTINGS_MODULE": "config.settings.prod",
                "SECRET_KEY": "clave-de-prueba-muy-larga-y-aleatoria-para-check-deploy-1234567890",
                "ALLOWED_HOSTS": "catalogo.example.com",
                "ADMIN_URL": "panel-privado-test/",
            }
        )
        resultado = subprocess.run(
            [sys.executable, str(settings.BASE_DIR / "manage.py"), "check", "--deploy"],
            cwd=str(settings.BASE_DIR),
            env=entorno,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            resultado.returncode,
            0,
            f"check --deploy falló:\nSTDOUT:\n{resultado.stdout}\nSTDERR:\n{resultado.stderr}",
        )
        salida_total = f"{resultado.stdout}\n{resultado.stderr}"
        self.assertIn("System check identified no issues", salida_total)
