# Etapa 4 — Plantilla y estilos
(Reglas generales en `REGLAS.md`.)

## 4.1 Archivos estáticos y estructura de estilos
- Configurar `STATIC_URL` y `STATICFILES_DIRS` en `base.py` (`STATIC_ROOT` queda para la 6.2).
- Estructura: `static/catalogo/css/estilos.css` y `static/catalogo/img/` (marcador de posición para gorras sin imagen).
- Bootstrap 5 se carga desde CDN con **versión fija** y atributo `integrity` (SRI) con `crossorigin="anonymous"`. No se descarga ni se mezcla con otra fuente.
- Orden de carga: primero Bootstrap, después `estilos.css`.
- Registrar en `docs/ARQUITECTURA.md` por qué Bootstrap por CDN con SRI.
- [x] `python manage.py findstatic catalogo/css/estilos.css` encuentra el archivo
- [x] La entrada de ARQUITECTURA existe

## 4.2 Plantilla base
- Ubicación: `base.html`, `404.html` y `500.html` en `templates/` (ya está en `TEMPLATES["DIRS"]` desde la 3.3). Las plantillas de la app, en `catalogo/templates/catalogo/`.
- La `lista.html` actual es mínima y sin estilos: esta etapa la reestiliza sobre `base.html`.
- `base.html` con `{% load static %}`, `<meta name="viewport">`, bloques `title`, `content` y `extra_head`, y zona de mensajes de Django (alertas Bootstrap con `role="alert"`).
- Todas las plantillas extienden `base.html`, salvo `500.html`, que debe ser **autocontenida** (no depende de nada que pueda fallar).
- `404.html` y `500.html` usan los mismos estilos que el resto del sitio.
- [ ] Un mensaje de Django se ve como alerta Bootstrap
- [ ] `500.html` se renderiza sin extender otra plantilla

## 4.3 CSS propio
- Todo estilo propio vive en `estilos.css`. Sin estilos inline, sin `<style>` en plantillas y sin `!important` (salvo caso justificado con comentario).
- Colores, tipografía y espaciados como variables CSS en `:root` (por ejemplo `--color-primario`). Para cambiar la apariencia de Bootstrap, sobrescribir sus variables CSS en lugar de pelear con sus clases.
- Mobile-first: los estilos base son para celular y se amplían con `@media (min-width: ...)`, usando los mismos puntos de quiebre de Bootstrap.
- Clases propias con prefijo `gorra-` (por ejemplo `gorra-card`) para distinguirlas de las de Bootstrap.
- [ ] `grep -rn 'style="' --include=*.html templates catalogo/templates` no devuelve resultados (revisa ambas carpetas)
- [ ] `estilos.css` no contiene `!important` sin comentario

## 4.4 Grilla de tarjetas
- Grilla responsiva con utilidades de Bootstrap (`row row-cols-1 row-cols-sm-2 row-cols-lg-3 row-cols-xl-4 g-3`).
- La tarjeta usa `imagen_miniatura`. Imagen con proporción fija (`ratio` o `aspect-ratio` con `object-fit: cover`) para que la página no "salte" al cargar, `img-fluid`, `loading="lazy"` y `alt` igual al nombre de la gorra.
- Si no hay imagen, se usa el marcador de posición.
- [ ] Una gorra sin imagen no rompe la tarjeta
- [ ] A 375 px de ancho no hay scroll horizontal

## 4.5 Paginación, estado vacío y accesibilidad
- Controles de paginación (anterior, siguiente, página actual) con `aria-label`.
- Sin gorras activas: mensaje amable en lugar de una grilla vacía.
- Accesibilidad mínima: contraste suficiente de texto, foco visible en enlaces y botones, y botones con tamaño táctil de al menos 44 px.
- [ ] El estado vacío se muestra con 0 gorras
- [ ] Todos los botones y enlaces son operables con teclado y se ve el foco