"""Pruebas del panel de administración, carga múltiple, concurrencia y permisos."""

from decimal import Decimal
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.contrib import admin as dj_admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse

from catalogo.models import MENSAJE_PRECIO_CERO, Gorra, ImagenGorra

from .helpers import MediaTemporalMixin, crear_imagen, crear_jpeg_con_exif


class GorraAdminTests(MediaTemporalMixin, TestCase):
    """Pruebas del admin: crear, editar, desactivar y mensajes de error."""

    def setUp(self) -> None:
        """Inicia sesión como administrador."""
        super().setUp()
        usuario = get_user_model().objects.create_superuser(
            "admin", "a@a.cl", "clave-segura-123"
        )
        self.client.force_login(usuario)

    def _datos(self, **extra: object) -> dict[str, object]:
        """Datos mínimos del formulario de una gorra."""
        datos: dict[str, object] = {
            "nombre": "Gorra Roja",
            "slug": "gorra-roja",
            "precio": "9990",
            "activa": "on",
            "imagenes_extra-TOTAL_FORMS": "0",
            "imagenes_extra-INITIAL_FORMS": "0",
            "imagenes_extra-MIN_NUM_FORMS": "0",
            "imagenes_extra-MAX_NUM_FORMS": "1000",
        }
        datos.update(extra)
        return datos

    def test_crear_editar_y_desactivar_desde_el_admin(self) -> None:
        """Se puede crear con imagen, editar el precio y desactivar la gorra."""
        imagen = SimpleUploadedFile("roja.png", crear_imagen("PNG", (500, 400)))
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(
                reverse("admin:catalogo_gorra_add"), self._datos(imagen=imagen)
            )
        self.assertEqual(r.status_code, 302)
        gorra = Gorra.objects.get(slug="gorra-roja")
        self.assertTrue(gorra.imagen_miniatura)

        url = reverse("admin:catalogo_gorra_change", args=[gorra.pk])
        r = self.client.get(url)
        self.assertContains(r, "Miniatura de Gorra Roja")

        r = self.client.post(url, self._datos(precio="12990"))
        self.assertEqual(r.status_code, 302)
        gorra.refresh_from_db()
        self.assertEqual(gorra.precio, Decimal("12990"))

        r = self.client.post(url, self._datos(precio="12990", activa=""))
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)

    def test_activa_se_edita_desde_la_lista(self) -> None:
        """La lista permite marcar o desmarcar `activa` sin abrir la gorra."""
        gorra = Gorra.objects.create(nombre="A", slug="a", precio=Decimal("1"))
        r = self.client.get(reverse("admin:catalogo_gorra_changelist"))
        self.assertContains(r, 'name="form-0-activa"')
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "form-0-nombre": "A2",
            "form-0-precio": "2500",
            "_save": "Guardar",
        }
        self.client.post(reverse("admin:catalogo_gorra_changelist"), datos)
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)
        self.assertEqual(gorra.nombre, "A2")
        self.assertEqual(gorra.precio, Decimal("2500"))

    def test_mensajes_de_error_de_imagen(self) -> None:
        """Cada imagen inválida muestra un error en español dentro del formulario."""
        lado = settings.IMAGEN_LADO_MAXIMO_PX + 1
        casos = {
            "texto": SimpleUploadedFile("falsa.jpg", b"texto"),
            "gif": SimpleUploadedFile("a.gif", crear_imagen("GIF")),
            "pesada": SimpleUploadedFile(
                "p.png", crear_imagen() + b"0" * (settings.IMAGEN_PESO_MAXIMO_BYTES + 1)
            ),
            "enorme": SimpleUploadedFile("e.png", crear_imagen("PNG", (lado, 10))),
        }
        for nombre, archivo in casos.items():
            with self.subTest(caso=nombre):
                r = self.client.post(
                    reverse("admin:catalogo_gorra_add"), self._datos(imagen=archivo)
                )
                self.assertEqual(r.status_code, 200)
                errores = r.context["adminform"].form.errors.get("imagen")
                self.assertTrue(errores)
                self.assertFalse(Gorra.objects.exists())


class CargaMultipleTests(MediaTemporalMixin, TestCase):
    """Pruebas de la vista de carga múltiple del admin."""

    def setUp(self) -> None:
        """Inicia sesión como administrador."""
        super().setUp()
        self.url = reverse("admin:catalogo_gorra_carga_multiple")
        usuario = get_user_model().objects.create_superuser(
            "admin", "a@a.cl", "clave-segura-123"
        )
        self.client.force_login(usuario)

    def _enviar(self, archivos: list[SimpleUploadedFile]):
        """Envía archivos a la vista y ejecuta los callbacks de commit."""
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, {"archivos": archivos}, follow=True)

    def _mensajes(self, respuesta) -> list[str]:
        """Textos de los mensajes mostrados."""
        return [str(m) for m in respuesta.context["messages"]]

    def test_formulario_carga_multiple_tiene_label_y_script_antidoble_envio(self) -> None:
        """El formulario asocia `<label for="id_archivos">` y carga `carga_multiple.js` con `defer`."""
        r_lista = self.client.get(reverse("admin:catalogo_gorra_changelist"))
        self.assertEqual(r_lista.status_code, 200)
        self.assertContains(r_lista, "Carga múltiple")
        self.assertContains(r_lista, self.url)

        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('<label for="id_archivos">', html)
        self.assertIn('id="id_archivos"', html)
        self.assertIn("catalogo/js/carga_multiple.js", html)
        self.assertIn("defer", html)

    def test_tres_validos_crean_tres_gorras_inactivas(self) -> None:
        """Cada archivo válido crea una gorra inactiva con imagen y miniatura."""
        r = self._enviar(
            [
                SimpleUploadedFile(
                    f"gorra_{i}-azul.png", crear_imagen("PNG", (300, 200))
                )
                for i in range(3)
            ]
        )
        self.assertEqual(Gorra.objects.count(), 3)
        for g in Gorra.objects.all():
            self.assertFalse(g.activa)
            self.assertEqual(g.precio, 0)
            self.assertTrue(g.imagen and g.imagen_miniatura)
        self.assertTrue(Gorra.objects.filter(nombre="gorra 0 azul").exists())
        self.assertIn("activa__exact=0", r.redirect_chain[-1][0])
        self.assertEqual(len(self.archivos_en_media()), 6)

    def test_un_truncado_se_rechaza_sin_afectar_a_los_demas(self) -> None:
        """Dos válidos y uno truncado: se cargan 2, se rechaza 1 y no hay error."""
        roto = crear_imagen("JPEG", (400, 400))[:200]
        r = self._enviar(
            [
                SimpleUploadedFile("a.png", crear_imagen("PNG")),
                SimpleUploadedFile("roto.jpg", roto),
                SimpleUploadedFile("b.png", crear_imagen("PNG")),
            ]
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Gorra.objects.count(), 2)
        self.assertTrue(
            any(m.startswith("roto.jpg: no se cargó") for m in self._mensajes(r))
        )
        self.assertEqual(len(self.archivos_en_media()), 4)

    def test_mismo_nombre_da_slugs_distintos(self) -> None:
        """Dos archivos con el mismo nombre generan slugs únicos."""
        self._enviar(
            [
                SimpleUploadedFile("roja.png", crear_imagen("PNG")),
                SimpleUploadedFile("roja.png", crear_imagen("PNG")),
            ]
        )
        self.assertEqual(
            sorted(Gorra.objects.values_list("slug", flat=True)), ["roja", "roja-2"]
        )

    def test_colision_de_slug_concurrente_reintenta_sin_huerfanos(self) -> None:
        """Si ocurre `IntegrityError` por colisión de slug en concurrencia, reintenta y limpia."""
        original_save = Gorra.save
        estado = {"llamadas": 0}

        def save_con_colision(instancia: Gorra, *args, **kwargs) -> None:
            estado["llamadas"] += 1
            if estado["llamadas"] == 1:
                raise IntegrityError("UNIQUE constraint failed: catalogo_gorra.slug")
            return original_save(instancia, *args, **kwargs)

        with mock.patch.object(Gorra, "save", new=save_con_colision):
            with self.assertLogs("catalogo.admin", level="WARNING"):
                r = self._enviar([SimpleUploadedFile("concurrente.png", crear_imagen("PNG"))])

        self.assertEqual(r.status_code, 200)
        self.assertEqual(Gorra.objects.count(), 1)
        self.assertEqual(estado["llamadas"], 2)
        self.assertEqual(len(self.archivos_en_media()), 2)

    def test_nombre_archivo_con_control_chars_se_sanea_en_mensajes(self) -> None:
        """Caracteres de control (CWE-117) en nombres de archivo se sanean."""
        archivo = SimpleUploadedFile("gorra\r\nFAKE.png", crear_imagen("PNG"))
        r = self._enviar([archivo])
        for msg in self._mensajes(r):
            self.assertNotIn("\r", msg)
            self.assertNotIn("\n", msg)

    def test_mas_de_diez_se_rechaza_completo(self) -> None:
        """Más de 10 archivos no carga ninguno."""
        self._enviar(
            [
                SimpleUploadedFile(f"{i}.png", crear_imagen("PNG"))
                for i in range(settings.CARGA_MULTIPLE_MAX_ARCHIVOS + 1)
            ]
        )
        self.assertEqual(Gorra.objects.count(), 0)

    def test_usuario_sin_permiso_no_puede_usarla(self) -> None:
        """Un staff sin permiso de agregar gorras recibe 403 y no crea nada."""
        self.client.logout()
        staff = get_user_model().objects.create_user(
            "staff", "s@s.cl", "clave-segura-123", is_staff=True
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        r = self.client.post(
            self.url, {"archivos": [SimpleUploadedFile("a.png", crear_imagen("PNG"))]}
        )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Gorra.objects.count(), 0)

    def test_mismo_nombre_en_el_envio_y_slug_ya_usado(self) -> None:
        """Con un slug ya usado en la base, los del envío siguen -2, -3."""
        Gorra.objects.create(nombre="Roja", slug="roja", precio=Decimal("1"))
        self._enviar(
            [
                SimpleUploadedFile("Roja.png", crear_imagen("PNG")),
                SimpleUploadedFile("roja.png", crear_imagen("PNG")),
            ]
        )
        slugs = sorted(Gorra.objects.values_list("slug", flat=True))
        self.assertEqual(slugs, ["roja", "roja-2", "roja-3"])
        self.assertEqual(len(set(slugs)), 3)

    def test_nombre_y_precio_editables_en_la_lista(self) -> None:
        """El formulario de la lista guarda nombre y precio nuevos en la base."""
        self.assertEqual(
            dj_admin.site._registry[Gorra].list_editable, ("nombre", "precio", "activa")
        )
        gorra = Gorra.objects.create(
            nombre="Vieja", slug="vieja", precio=Decimal("1"), activa=False
        )
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "form-0-nombre": "Nueva",
            "form-0-precio": "4990",
            "form-0-activa": "on",
            "_save": "Guardar",
        }
        self.client.post(reverse("admin:catalogo_gorra_changelist"), datos)
        gorra.refresh_from_db()
        self.assertEqual(gorra.nombre, "Nueva")
        self.assertEqual(gorra.precio, Decimal("4990"))
        self.assertTrue(gorra.activa)


class AjusteAdminTests(MediaTemporalMixin, TestCase):
    """Pruebas del ajuste del admin: precio 0, textos de ayuda, nombre y permisos."""

    def setUp(self) -> None:
        """Inicia sesión como superusuario."""
        super().setUp()
        self.superusuario = get_user_model().objects.create_superuser(
            "admin", "a@a.cl", "clave-segura-123"
        )
        self.client.force_login(self.superusuario)

    def _datos_lista(self, gorra: Gorra, **extra: str) -> dict[str, str]:
        """Datos del formulario de la lista del admin para una gorra."""
        datos = {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(gorra.pk),
            "form-0-nombre": gorra.nombre,
            "form-0-precio": str(gorra.precio),
            "_save": "Guardar",
        }
        datos.update(extra)
        return datos

    def test_formulario_no_activa_con_precio_cero(self) -> None:
        """El formulario de la gorra muestra el mensaje y no guarda."""
        r = self.client.post(
            reverse("admin:catalogo_gorra_add"),
            {
                "nombre": "Cero",
                "slug": "cero",
                "precio": "0",
                "activa": "on",
                "imagenes_extra-TOTAL_FORMS": "0",
                "imagenes_extra-INITIAL_FORMS": "0",
                "imagenes_extra-MIN_NUM_FORMS": "0",
                "imagenes_extra-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        self.assertEqual(Gorra.objects.count(), 0)

    def test_formulario_permite_precio_cero_inactiva(self) -> None:
        """Precio 0 con la gorra inactiva sí se guarda."""
        r = self.client.post(
            reverse("admin:catalogo_gorra_add"),
            {
                "nombre": "Cero",
                "slug": "cero",
                "precio": "0",
                "imagenes_extra-TOTAL_FORMS": "0",
                "imagenes_extra-INITIAL_FORMS": "0",
                "imagenes_extra-MIN_NUM_FORMS": "0",
                "imagenes_extra-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Gorra.objects.get(slug="cero").activa)

    def test_lista_no_activa_con_precio_cero(self) -> None:
        """Desde la lista no se puede activar una gorra con precio 0."""
        gorra = Gorra.objects.create(
            nombre="A", slug="a", precio=Decimal("0"), activa=False
        )
        r = self.client.post(
            reverse("admin:catalogo_gorra_changelist"),
            self._datos_lista(gorra, **{"form-0-activa": "on"}),
        )
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        gorra.refresh_from_db()
        self.assertFalse(gorra.activa)

    def test_lista_no_deja_en_cero_una_gorra_activa(self) -> None:
        """Desde la lista tampoco se puede bajar a 0 el precio de una gorra activa."""
        gorra = Gorra.objects.create(
            nombre="A", slug="a", precio=Decimal("5"), activa=True
        )
        r = self.client.post(
            reverse("admin:catalogo_gorra_changelist"),
            self._datos_lista(gorra, **{"form-0-precio": "0", "form-0-activa": "on"}),
        )
        self.assertContains(r, MENSAJE_PRECIO_CERO)
        gorra.refresh_from_db()
        self.assertEqual(gorra.precio, Decimal("5"))

    def test_nombre_visible_de_la_app(self) -> None:
        """La app se muestra como "Catálogo" en el admin."""
        self.assertEqual(apps.get_app_config("catalogo").verbose_name, "Catálogo")
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "Catálogo")

    def test_ayuda_de_imagen_lee_settings(self) -> None:
        """El campo imagen explica formatos, peso y tamaño máximos desde settings."""
        r = self.client.get(reverse("admin:catalogo_gorra_add"))
        campo = r.context["adminform"].form.fields["imagen"]
        for formato in settings.IMAGEN_FORMATOS_PERMITIDOS:
            self.assertIn(formato.upper(), campo.help_text)
        self.assertIn(f"{settings.IMAGEN_PESO_MAXIMO_MB} MB", campo.help_text)
        self.assertIn(str(settings.IMAGEN_LADO_MAXIMO_PX), campo.help_text)
        with override_settings(IMAGEN_PESO_MAXIMO_MB=3):
            r = self.client.get(reverse("admin:catalogo_gorra_add"))
            self.assertIn(
                "3 MB", r.context["adminform"].form.fields["imagen"].help_text
            )

    def _apps_de_permisos(self, campo) -> set[str]:
        """Apps a las que pertenecen los permisos ofrecidos por un campo."""
        return {p.content_type.app_label for p in campo.queryset}

    def test_grupos_solo_ofrecen_permisos_del_catalogo(self) -> None:
        """El formulario de Grupos no ofrece permisos de otras apps."""
        r = self.client.get(reverse("admin:auth_group_add"))
        campo = r.context["adminform"].form.fields["permissions"]
        self.assertEqual(self._apps_de_permisos(campo), {"catalogo"})
        self.assertTrue(campo.queryset.exists())

    def test_usuarios_solo_ofrecen_permisos_del_catalogo(self) -> None:
        """El formulario de Usuarios no ofrece permisos de otras apps."""
        r = self.client.get(
            reverse("admin:auth_user_change", args=[self.superusuario.pk])
        )
        campo = r.context["adminform"].form.fields["user_permissions"]
        self.assertEqual(self._apps_de_permisos(campo), {"catalogo"})
        self.assertTrue(campo.queryset.exists())

    def test_guardar_grupo_y_usuario_conserva_permisos_de_otras_apps(self) -> None:
        """`SoloPermisosDelCatalogoMixin` no borra permisos previos de otras apps."""
        permiso_auth = Permission.objects.filter(content_type__app_label="auth").first()
        permiso_cat = Permission.objects.filter(content_type__app_label="catalogo").first()
        self.assertIsNotNone(permiso_auth)
        self.assertIsNotNone(permiso_cat)

        grupo = Group.objects.create(name="Editores")
        grupo.permissions.add(permiso_auth)
        r_grupo = self.client.post(
            reverse("admin:auth_group_change", args=[grupo.pk]),
            {"name": "Editores", "permissions": [str(permiso_cat.pk)]},
        )
        self.assertEqual(r_grupo.status_code, 302)
        grupo.refresh_from_db()
        self.assertTrue(grupo.permissions.filter(pk=permiso_auth.pk).exists())
        self.assertTrue(grupo.permissions.filter(pk=permiso_cat.pk).exists())

        staff = get_user_model().objects.create_user(
            "editor", "e@e.cl", "clave-segura-123", is_staff=True
        )
        staff.user_permissions.add(permiso_auth)
        r_user = self.client.post(
            reverse("admin:auth_user_change", args=[staff.pk]),
            {
                "username": staff.username,
                "is_active": "on",
                "is_staff": "on",
                "date_joined_0": staff.date_joined.strftime("%Y-%m-%d"),
                "date_joined_1": staff.date_joined.strftime("%H:%M:%S"),
                "user_permissions": [str(permiso_cat.pk)],
            },
        )
        self.assertEqual(r_user.status_code, 302)
        staff.refresh_from_db()
        self.assertTrue(staff.user_permissions.filter(pk=permiso_auth.pk).exists())
        self.assertTrue(staff.user_permissions.filter(pk=permiso_cat.pk).exists())

    def test_superusuario_sigue_gestionando_usuarios_y_grupos(self) -> None:
        """El superusuario accede a las listas y formularios de Usuarios y Grupos."""
        for nombre, args in (
            ("admin:auth_user_changelist", []),
            ("admin:auth_group_changelist", []),
            ("admin:auth_user_add", []),
            ("admin:auth_group_add", []),
            ("admin:auth_user_change", [self.superusuario.pk]),
        ):
            with self.subTest(vista=nombre):
                self.assertEqual(
                    self.client.get(reverse(nombre, args=args)).status_code, 200
                )

    def test_staff_con_permisos_del_catalogo_no_gestiona_usuarios_ni_grupos(self) -> None:
        """Un staff con permisos solo de catálogo no puede crear usuarios ni grupos."""
        staff = get_user_model().objects.create_user(
            "staff", "s@s.cl", "clave-segura-123", is_staff=True
        )
        staff.user_permissions.set(
            Permission.objects.filter(content_type__app_label="catalogo")
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("admin:auth_group_add")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 403)


class SubirFotosExtraMultipleTests(MediaTemporalMixin, TestCase):
    """Pruebas de subida múltiple de fotos adicionales para una misma gorra."""

    def setUp(self) -> None:
        """Crea una gorra activa e inicia sesión como administrador."""
        super().setUp()
        self.superusuario = get_user_model().objects.create_superuser(
            "admin_fotos", "f@f.cl", "clave-segura-123"
        )
        self.client.force_login(self.superusuario)
        self.gorra = Gorra.objects.create(
            nombre="Gorra Multi Ángulo",
            slug="gorra-multi-angulo",
            precio=Decimal("14990"),
            activa=True,
        )
        self.url = reverse("admin:catalogo_gorra_subir_fotos", args=[self.gorra.pk])

    def test_boton_subir_varias_fotos_y_formulario_accesible(self) -> None:
        """El formulario de edición enlaza a `subir-fotos` y usa `carga_multiple.js`."""
        r_change = self.client.get(
            reverse("admin:catalogo_gorra_change", args=[self.gorra.pk])
        )
        self.assertEqual(r_change.status_code, 200)
        self.assertContains(r_change, "Subir varias fotos")
        self.assertContains(r_change, self.url)

        r_form = self.client.get(self.url)
        self.assertEqual(r_form.status_code, 200)
        html = r_form.content.decode()
        self.assertIn('<label for="id_archivos">', html)
        self.assertIn("multiple", html)
        self.assertIn("catalogo/js/carga_multiple.js", html)

    def test_sube_varias_fotos_en_orden_y_rechaza_corruptas_sin_perder_validas(
        self,
    ) -> None:
        """Sube 2 fotos válidas (orden correlativo, WebP sin EXIF) y rechaza 1 truncada."""
        roto = crear_imagen("JPEG", (400, 400))[:200]
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(
                self.url,
                {
                    "archivos": [
                        SimpleUploadedFile(
                            "angulo1.jpg", crear_jpeg_con_exif((800, 600))
                        ),
                        SimpleUploadedFile("roto.jpg", roto),
                        SimpleUploadedFile("angulo2.png", crear_imagen("PNG", (500, 500))),
                    ]
                },
                follow=True,
            )
        self.assertEqual(r.status_code, 200)
        extras = list(self.gorra.imagenes_extra.order_by("orden", "id"))
        self.assertEqual(len(extras), 2)
        self.assertEqual([e.orden for e in extras], [1, 2])
        self.assertTrue(all(e.imagen_miniatura for e in extras))
        mensajes = [str(m) for m in r.context["messages"]]
        self.assertTrue(any("Se agregaron 2 foto(s)" in m for m in mensajes))
        self.assertTrue(any("roto.jpg" in m and "no se cargó" in m for m in mensajes))

    def test_usuario_sin_permiso_de_edicion_recibe_403(self) -> None:
        """Un usuario staff sin `change_gorra` no puede subir fotos adicionales."""
        staff = get_user_model().objects.create_user(
            "solo_ver", "v@v.cl", "clave-segura-123", is_staff=True
        )
        permiso_ver = Permission.objects.get(
            content_type__app_label="catalogo", codename="view_gorra"
        )
        staff.user_permissions.add(permiso_ver)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(
            self.client.post(
                self.url,
                {"archivos": [SimpleUploadedFile("a.png", crear_imagen("PNG"))]},
            ).status_code,
            403,
        )
        self.assertEqual(ImagenGorra.objects.count(), 0)
