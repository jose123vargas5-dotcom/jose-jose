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

## Páginas inexistentes y paginación del catálogo
- Decisión: `?page=` fuera de rango o no numérico (`999`, `abc`, `0`, `-1`) responde 404 con plantilla propia; `?page=last` y la última página real funcionan. Paginación fija de 12 gorras por página, solo activas, con orden explícito `-creada_en, -id`.
- Motivo: es el comportamiento nativo de ListView y evita que un enlace roto devuelva contenido distinto al pedido (y que se indexen páginas duplicadas); `-id` desempata gorras creadas en el mismo instante para que ninguna se repita ni se pierda entre páginas.

## Carga múltiple: máximo 10 archivos por envío
- Decisión: la vista de admin Carga múltiple acepta hasta 10 archivos por envío; si se pasa, se rechaza el envío completo. Cada archivo se procesa de forma independiente (ull_clean() + save() dentro de su propia transacción) y crea una gorra inactiva, precio 0.
- Motivo: cada imagen se procesa (Pillow, WebP, miniatura) dentro de la petición web; con fotos de hasta 10 MB y 8000 px, un lote grande podría agotar el tiempo o la memoria del servidor. 10 es suficiente para un lote de trabajo y mantiene la petición rápida.

## Permisos de otras apps ocultos en Usuarios y Grupos
- Decisión: en el admin de Grupos y de Usuarios, los campos de permisos solo ofrecen los de la app `catalogo`; los superusuarios siguen gestionando ambos.
- Motivo: se ocultan los permisos de otras apps (auth, sessions, admin...) para evitar que se asignen por error; con ellos, un usuario del catálogo podría crear usuarios o cambiar permisos.

## Bootstrap 5 por CDN con versión fija y SRI
- Decisión: Bootstrap 5.3.9 se carga desde jsDelivr con versión fija, atributo `integrity` (SHA-384) y `crossorigin="anonymous"`, sin descargarlo ni mezclarlo con otra fuente, antes de `estilos.css`.
- Motivo: ahorra mantener y servir archivos de terceros desde el proyecto; fijar la versión evita roturas inesperadas, SRI garantiza que el navegador rechace archivos alterados y cargar primero Bootstrap permite sobrescribir sus estilos desde `estilos.css`.
