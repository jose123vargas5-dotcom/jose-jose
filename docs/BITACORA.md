# Bitácora

## 0.1 — Dependencias (2026-11-14)
- Hecho: instalado django-environ en .venv; creado requirements.txt con versiones exactas; creada esta bitácora.
- Archivos: requirements.txt, docs/BITACORA.md
- Decisiones: requirements.txt generado con pip freeze del .venv (incluye dependencias transitivas fijadas con ==).
- Verificación: pip freeze coincide con requirements.txt; manage.py check sin errores.
- Pendientes o desviaciones: el shell no tenía .venv activo; se usó .venv\Scripts\python. El archivo de reglas se llama REGLAS.MD.

## 0.2 — Variables de entorno y git (2026-11-14)
- Hecho: creados .env, .env.example, .gitignore y README.md; settings.py lee SECRET_KEY, DEBUG y ALLOWED_HOSTS con django-environ.
- Archivos: .env (ignorado), .env.example, .gitignore, README.md, config/settings.py, docs/BITACORA.md
- Decisiones: SECRET_KEY sin valor por defecto; si falta, ImproperlyConfigured con mensaje en español que nombra la variable.
- Verificación: manage.py check OK con .env; sin .env falla nombrando SECRET_KEY; .env ignorado por git.
- Pendientes o desviaciones: la lectura queda en settings.py (aún no hay paquete settings, Etapa 1).
