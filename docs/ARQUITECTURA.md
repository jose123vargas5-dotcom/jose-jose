# Arquitectura: registro de decisiones

## Uso de django-environ en lugar de un helper propio
- Decisión: leer el .env con environ.Env de django-environ en config/settings/base.py.
- Motivo: ya convierte tipos (bool, list) y es una librería mantenida; un helper propio sería código extra que mantener y probar.

## WebP, 1200 px y 400 px para las imágenes
- Decisión: toda imagen se guarda en WebP (calidad 85), con lado mayor máximo de 1200 px, y se genera una miniatura de 400 px.
- Motivo: WebP pesa bastante menos que JPG/PNG con calidad visual similar y lo soportan todos los navegadores actuales. 1200 px basta para ver la gorra con detalle en pantallas normales sin cargar fotos de varios MB. 400 px es suficiente para las tarjetas de la grilla y la hace cargar rápido.

## Límites de entrada de imágenes y logger de Pillow (2026-11-14)
- Decisión: peso máximo de subida 10 MB y lado mayor máximo de entrada 8000 px (antes 5 MB y 6000 px). El logger ""PIL"" se fija en WARNING.
- Motivo: las fotos de celular de 48 MP miden unos 8000 px de lado y pesan más de 5 MB, así que los límites anteriores las rechazaban; luego se reducen solas a 1200 px y WebP.
- Motivo (logger): en DEBUG, Pillow escribe en los logs datos internos de las imágenes, incluidos los metadatos; se silencia por privacidad, ya que los metadatos (p. ej. ubicación GPS) se eliminan al guardar.
