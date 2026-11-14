# Etapa 1 — Settings separados
(Reglas generales en `REGLAS.md`.)

## 1.1 Paquete de settings
- Convertir `config/settings.py` en `config/settings/` con `__init__.py`, `base.py` (común), `dev.py` y `prod.py` (solo diferencias). Eliminar el `settings.py` original.
- [ ] No existe `config/settings.py`
- [ ] `python manage.py check` sin errores

## 1.2 Lectura segura de variables
- Usar `django-environ` (`environ.Env`) en `base.py` para leer el `.env`. No crear helper propio.
- `SECRET_KEY` obligatoria y sin valor por defecto: si falta, `ImproperlyConfigured` nombra la variable.
- `DEBUG` con `env.bool("DEBUG", default=False)`.
- `ALLOWED_HOSTS` con `env.list("ALLOWED_HOSTS", default=[])`. En `.env.example` se documenta que los valores van separados por coma y sin espacios.
- Crear `docs/ARQUITECTURA.md` con su primera entrada: uso de `django-environ` en lugar de un helper propio. Verificar que `SECRET_KEY`, `DEBUG` y `ALLOWED_HOSTS` estén en la tabla del README (agregarlas si faltan).
- [ ] Sin `SECRET_KEY` el arranque falla nombrando la variable
- [ ] `DEBUG=False` en `.env` da el booleano `False`
- [ ] `ALLOWED_HOSTS=localhost,127.0.0.1` da una lista de dos elementos limpios
- [ ] `docs/ARQUITECTURA.md` existe y la tabla del README incluye las tres variables

## 1.3 Puntos de entrada
- `manage.py`, `wsgi.py` y `asgi.py` usan `config.settings.dev` por defecto.
- [ ] `python manage.py check` usa `dev`
- [ ] `grep` en los tres archivos muestra `config.settings.dev`

## 1.4 Logging
- Configurar `LOGGING` en `base.py` con salida a consola. `dev`: nivel `DEBUG`. `prod`: nivel `WARNING`.
- [ ] Un `logger.warning(...)` de prueba aparece en consola
