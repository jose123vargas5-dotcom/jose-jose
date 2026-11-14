# Arquitectura: registro de decisiones

## Uso de django-environ en lugar de un helper propio
- Decisión: leer el .env con environ.Env de django-environ en config/settings/base.py.
- Motivo: ya convierte tipos (bool, list) y es una librería mantenida; un helper propio sería código extra que mantener y probar.
