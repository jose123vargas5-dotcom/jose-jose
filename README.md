# Catálogo de gorras

## Requisitos previos
- Python 3.12 o superior
- Git

## Instalación
1. Crear y activar el entorno virtual (Windows PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Instalar dependencias: `pip install -r requirements.txt`
3. Copiar `.env.example` a `.env` (`Copy-Item .env.example .env`) y completar los valores.
4. Aplicar migraciones: `python manage.py migrate`

## Variables de entorno principales
| Nombre | Qué hace | Ejemplo | Obligatoria |
|---|---|---|---|
| `SECRET_KEY` | Clave secreta de Django | `una-clave-larga-y-aleatoria` | Sí |
| `DEBUG` | Activa el modo depuración (forzado a `False` en `prod`) | `True` | No (defecto `False`) |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por coma | `localhost,127.0.0.1` | Sí en producción |
| `ADMIN_URL` | Ruta oculta del panel admin (distinta de `admin/` en `prod`) | `gestion-caps-9f3k/` | Sí en producción |
| `WHATSAPP_TELEFONO` | Teléfono del negocio para enlaces `wa.me` (solo dígitos) | `56912345678` | No |
| `INSTAGRAM_URL` | Enlace oficial `https://` a Instagram (opcional) | `https://www.instagram.com/capsrough/` | No |
| `TIKTOK_URL` | Enlace oficial `https://` a TikTok (opcional) | `https://www.tiktok.com/@capsrough` | No |
| `TRUSTED_PROXY_IPS` | IPs/CIDR de proxies inversos confiables para `X-Forwarded-For` | `127.0.0.1,10.0.0.0/8` | No |
| `REDIS_URL` | Caché compartida en producción (si falta usa `FileBasedCache`) | `redis://127.0.0.1:6379/1` | No |
| `EMAIL_HOST` / `EMAIL_*` | Configuración SMTP para `MAILERS['default']` en producción | `smtp.tusitio.cl` | No |

Ver `.env.example` para todas las variables opcionales de HTTPS/HSTS, CSRF y correo. Si falta `SECRET_KEY` (o `ALLOWED_HOSTS` en `prod`), el arranque falla indicando la variable.

## Ejecutar y verificar
- Servidor (dev): `python manage.py runserver`
- Pruebas: `python manage.py test`
- Chequeo de producción (PowerShell):
  ```powershell
  $env:DJANGO_SETTINGS_MODULE="config.settings.prod"
  python manage.py check --deploy
  python manage.py collectstatic
  ```
- En Linux/macOS: `DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py check --deploy` (y `collectstatic`).

## Documentación
- [docs/OPERACION.md](docs/OPERACION.md): guía no técnica para administrar gorras, fotos múltiples y clientes satisfechos.
- [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md): registro de decisiones técnicas y de seguridad.
- [docs/BITACORA.md](docs/BITACORA.md): historial cronológico de cambios y verificaciones.

> **Antes de subir a GitHub:** confirma que `.env`, `db.sqlite3`, `media/`, `staticfiles/`, `.cache/` y `.venv/` sigan ignorados en `.gitignore`.
