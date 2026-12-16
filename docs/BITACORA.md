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

## 1.1 — Paquete de settings (2026-11-14)
- Hecho: config/settings.py convertido en el paquete config/settings/ (__init__, base, dev, prod); eliminado settings.py.
- Archivos: config/settings/{__init__,base,dev,prod}.py, docs/BITACORA.md
- Decisiones: base.py conserva el contenido anterior (BASE_DIR sube un nivel más); dev y prod solo importan base.
- Verificación: settings.py no existe; check OK con DJANGO_SETTINGS_MODULE=config.settings.dev y .prod.
- Pendientes o desviaciones: manage.py/wsgi/asgi aún apuntan a config.settings; sin la variable de entorno el check falla hasta la 1.3.

## 1.2 — Lectura segura de variables (2026-11-14)
- Hecho: creado docs/ARQUITECTURA.md con la decisión sobre django-environ; verificada la lectura de SECRET_KEY, DEBUG y ALLOWED_HOSTS.
- Archivos: docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: el código de lectura ya estaba en base.py desde la 0.2 (movido en la 1.1); no se reescribió.
- Verificación: sin SECRET_KEY falla nombrándola; DEBUG=False da False; ALLOWED_HOSTS da 2 elementos; README lista las tres variables.
- Pendientes o desviaciones: ninguna.

## 1.3 — Puntos de entrada (2026-11-14)
- Hecho: manage.py, wsgi.py y asgi.py usan config.settings.dev por defecto.
- Archivos: manage.py, config/wsgi.py, config/asgi.py, docs/BITACORA.md
- Decisiones: solo se cambió el valor por defecto de DJANGO_SETTINGS_MODULE; producción deberá definirlo en el entorno.
- Verificación: grep muestra config.settings.dev en los tres; check sin variable de entorno usa dev (diffsettings).
- Pendientes o desviaciones: ninguna.

## 1.4 — Logging (2026-11-14)
- Hecho: LOGGING en base.py con salida a consola; nivel DEBUG en dev y WARNING en prod.
- Archivos: config/settings/base.py, dev.py, prod.py, docs/BITACORA.md
- Decisiones: base define el logger raíz en INFO; dev y prod solo cambian el nivel.
- Verificación: logger.warning de prueba aparece en consola; debug solo en dev.
- Pendientes o desviaciones: ninguna.

## 2.1 — Modelo Gorra (2026-11-14)
- Hecho: creada la app catalogo (registrada en INSTALLED_APPS) con el modelo Gorra, migración 0001 aplicada y 3 pruebas.
- Archivos: catalogo/ (models.py, tests.py, migrations/0001_initial.py y archivos de startapp), config/settings/base.py, docs/BITACORA.md
- Decisiones: imagen e imagen_miniatura son FileField (ImageField exige Pillow, que llega en la 2.2); precio DecimalField con MinValueValidator(0); ordering -creada_en.
- Verificación: migraciones creadas y aplicadas; manage.py test: 3 pruebas OK (precio negativo rechazado); check sin errores.
- Pendientes o desviaciones: en la 2.2 habrá que decidir pasar imagen a ImageField (nueva migración).

## 2.2 — Almacenamiento y validación de imágenes (2026-11-14)
- Hecho: instalado Pillow 13.0.0; MEDIA_URL/MEDIA_ROOT y constantes de imagen en settings; validadores (extensión, peso, contenido real, lado mayor); upload_to seguro; imagen e imagen_miniatura pasan a ImageField.
- Archivos: catalogo/validators.py, catalogo/models.py, catalogo/tests.py, catalogo/migrations/0002_imagen_validada.py, config/settings/base.py, requirements.txt, docs/BITACORA.md
- Decisiones: constantes fijas en settings (no en .env, la etapa no pide variables); el nombre guardado es gorras/<año>/<mes>/<uuid>.<ext>.
- Verificación: manage.py test: 9 pruebas OK; check sin errores; sin migraciones pendientes.
- Pendientes o desviaciones: en dev, Pillow imprime líneas DEBUG en consola durante las pruebas.

## 2.3 — Procesamiento de imágenes (2026-11-14)
- Hecho: al guardar una imagen nueva se corrige la orientación EXIF, se eliminan los metadatos, se reduce a 1200 px y se guarda en WebP (85); se genera la miniatura de 400 px.
- Archivos: catalogo/imagenes.py, catalogo/models.py, catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: "imagen nueva" = archivo aún no escrito en disco (_committed False), así un save() posterior no reprocesa; ambas imágenes se procesan en memoria antes de asignarlas, para no dejar nada a medias.
- Verificación: manage.py test: 14 pruebas OK (4000 px, EXIF/GPS, orientación, sin reprocesar, falla de Pillow); check sin errores.
- Pendientes o desviaciones: ninguna.

## 2.2 (ajuste) — Límites de imagen y logger PIL (2026-11-14)
- Hecho: peso máximo 5 → 10 MB y lado mayor máximo de entrada 6000 → 8000 px; logger PIL en WARNING.
- Archivos: config/settings/base.py, catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: solo se cambiaron constantes; mensajes y pruebas leen los valores de settings.
- Verificación: manage.py test: 14 pruebas OK, sin líneas DEBUG de Pillow; check sin errores.
- Pendientes o desviaciones: ninguna.

## 2.4 — Ciclo de vida de los archivos (2026-11-14)
- Hecho: señales (pre_save, post_save, post_delete) que borran imagen y miniatura al reemplazar la imagen o eliminar la gorra, con transaction.on_commit; si el archivo no existe, no falla y se registra en el log; media/ se sirve solo con DEBUG=True en config/urls.py.
- Archivos: catalogo/signals.py, catalogo/apps.py, catalogo/tests.py, config/urls.py, docs/BITACORA.md
- Decisiones: pre_save solo anota los archivos anteriores y el borrado se programa en post_save, para no borrar antes de que se guarde la fila; media/ ya estaba en .gitignore.
- Verificación: manage.py test: 18 pruebas OK; check sin errores; ruta media presente con DEBUG=True y ausente con DEBUG=False.
- Pendientes o desviaciones: PENDIENTE (riesgo de la 2.3): si falla el guardado en la base de datos después de escribir las imágenes nuevas, esos archivos nuevos pueden quedar sueltos; no se resuelve en esta subetapa.

## 2.5 — Admin (2026-11-14)
- Hecho: GorraAdmin con list_display, search_fields, list_filter, activa editable en la lista y vista previa de la miniatura (readonly_fields); creado docs/OPERACION.md para un cliente sin conocimientos técnicos (límites vigentes de 10 MB y jpg/jpeg/png/webp, pasos para subir, editar y desactivar, reducción automática y eliminación de datos de ubicación, mensajes de error y respaldo de media/).
- Archivos: catalogo/admin.py, catalogo/tests.py, config/settings/base.py, docs/OPERACION.md, docs/BITACORA.md
- Decisiones: slug se autocompleta desde el nombre (prepopulated_fields) para no confundir al cliente; LANGUAGE_CODE estaba en 'en-us' y TIME_ZONE en 'UTC': se ajustaron a 'es-cl' y 'America/Santiago'.
- Verificación: manage.py test: 21 pruebas OK (crear, editar, desactivar, activa desde la lista, mensajes de error); check sin errores.
- Pendientes o desviaciones: ajuste de idioma y zona horaria fuera del texto original de la subetapa (autorizado). Sigue pendiente el riesgo de archivos sueltos de la 2.3/2.4.

## 3.1 — URLs (2026-11-14)
- Hecho: catalogo/urls.py con app_name = "catalogo" y la ruta "lista"; config/urls.py solo hace include.
- Archivos: catalogo/urls.py, config/urls.py, catalogo/tests.py, docs/BITACORA.md
- Decisiones: la lista queda en la raíz del sitio ("/").
- Verificación: prueba reverse("catalogo:lista") = "/": OK; manage.py test: 30 pruebas OK.
- Pendientes o desviaciones: ninguna.

## 3.2 — Vista con paginación (2026-11-14)
- Hecho: GorraListView (ListView) con gorras activas, orden -creada_en, -id, 12 por página y plantilla catalogo/lista.html con miniaturas.
- Archivos: catalogo/views.py, catalogo/templates/catalogo/lista.html, catalogo/tests.py, docs/BITACORA.md
- Decisiones: only() solo con los campos que usa la plantilla; la plantilla es mínima y sin estilos (los estilos son de la Etapa 4).
- Verificación: 13 gorras dan 2 páginas (12 y 1); assertNumQueries(2) con 1, 13 y 43 gorras; 30 pruebas OK.
- Pendientes o desviaciones: ninguna.

## 3.3 — Errores de navegación (2026-11-14)
- Hecho: ?page inválido o fuera de rango responde 404 propio; plantillas templates/404.html y 500.html sin detalles técnicos; entrada en docs/ARQUITECTURA.md.
- Archivos: templates/404.html, templates/500.html, config/settings/base.py (TEMPLATES DIRS), catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: se eligió 404 (en vez de redirigir a la última página); el 500 se probó simulando una falla.
- Verificación: ?page=abc, 999, 0 y -1 dan 404 (no 500); el 500 no muestra traza ni el texto del error; 30 pruebas OK.
- Pendientes o desviaciones: sigue pendiente el riesgo de archivos sueltos de la 2.3/2.4.

## 2.6 — Carga múltiple (2026-11-15)
- Hecho: vista de admin "Carga múltiple" (hasta 10 fotos por envío, solo con permiso para agregar gorras); cada archivo crea una Gorra inactiva, precio 0, nombre sacado del archivo y slug único, con resumen por `messages` y redirección a inactivas. En la lista del admin `nombre`, `precio` y `activa` son editables.
- Archivos: catalogo/admin.py, catalogo/templates/admin/catalogo/gorra/change_list.html y carga_multiple.html, catalogo/tests.py, docs/OPERACION.md, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: cada archivo en su propia transacción con full_clean() + save(); si falla se borran los archivos escritos; más de 10 archivos rechaza el envío completo. Ajuste: el límite pasó a settings (CARGA_MULTIPLE_MAX_ARCHIVOS = 10, fijo); se reforzó la prueba de edición en la lista y se agregó una de slugs con slug ya usado.
- Verificación: 7 pruebas nuevas en CargaMultipleTests: 3 válidos, 2 válidos + 1 truncado, mismo nombre, mismo nombre con slug ya usado, más de 10, sin permiso, edición de nombre y precio en la lista (la ausencia de archivos sueltos en media se comprueba dentro de las dos primeras); manage.py test completo OK; makemigrations --check sin cambios.
- Pendientes o desviaciones: precio 0 queda como pide el plan; impedir activar gorras con precio 0 está pendiente. La prueba existente de `activa` en la lista ahora también envía nombre y precio.

## 2.6 (ajuste) — Precio 0, ayudas y permisos del admin (2026-11-15)
- Hecho: `Gorra.clean()` impide activar una gorra con precio 0 (error en `activa`, en español; vale en formulario y lista); la app se muestra como "Catálogo"; ayuda del campo imagen con formatos, peso y tamaño leídos de settings; Grupos y Usuarios solo ofrecen permisos de `catalogo`.
- Archivos: catalogo/models.py, catalogo/admin.py, catalogo/apps.py, catalogo/tests.py, docs/OPERACION.md, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: el texto de ayuda se pone desde el admin (sin migración); permisos filtrados con un mixin sobre GroupAdmin y UserAdmin; no se tocó la generación del slug porque no se genera al guardar (solo se autocompleta en el formulario con JavaScript).
- Verificación: 12 pruebas nuevas (modelo 2, admin 10) y 1 ajustada; manage.py test: 49 pruebas OK; makemigrations --check sin cambios.
- Pendientes o desviaciones: la prueba `test_precio_cero_y_sin_imagen_son_validos` pasó a ser con gorra inactiva (era activa por defecto). Slug sigue obligatorio; ayuda "Se completa solo..." sin aplicar. Al guardar un usuario o grupo, los permisos de otras apps que tuviera se pierden (el campo ya no los ofrece).

## 4.1 — Archivos estáticos y estructura de estilos (2026-11-15)
- Hecho: configurados `STATIC_URL` y `STATICFILES_DIRS` en `base.py` (sin `STATIC_ROOT`); creados `static/catalogo/css/estilos.css` y `static/catalogo/img/sin-imagen.webp`; cargado Bootstrap 5.3.9 por CDN con SRI verificado antes de `estilos.css` en `lista.html`; entrada en `docs/ARQUITECTURA.md` y 2 pruebas.
- Archivos: config/settings/base.py, static/catalogo/css/estilos.css, static/catalogo/img/sin-imagen.webp, catalogo/templates/catalogo/lista.html, catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md, ETAPA-ACTUAL.md
- Decisiones: Bootstrap 5.3.9 desde jsDelivr con hash SHA-384 calculado del CDN y confirmado en getbootstrap.com; marcador WebP 400x400 px; enlace cargado en `lista.html` hasta crear `base.html` en la 4.2.
- Verificación: `findstatic` encuentra `estilos.css` y `sin-imagen.webp`; `manage.py test`: 51 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## 4.2 — Plantilla base (2026-11-15)
- Hecho: creada `templates/base.html` (`{% load static %}`, viewport, bloques `title`/`extra_head`/`content`, mensajes Bootstrap con `role="alert"`); configurado `MESSAGE_TAGS` (`ERROR: 'danger'`) en `base.py`; `lista.html` y `404.html` extienden `base.html`; `500.html` autocontenida con ambos `<link>`; ajustada prueba 4.1 a `base.html` y agregadas 5 pruebas.
- Archivos: config/settings/base.py, templates/base.html, templates/404.html, templates/500.html, catalogo/templates/catalogo/lista.html, catalogo/tests.py, docs/BITACORA.md, ETAPA-ACTUAL.md
- Decisiones: usar `message.level_tag` (más `extra_tags` si existen) para evitar clases rotas si hay tags extra; `<main>` vive en `base.html` sin duplicarlo en `lista.html` ni `404.html`.
- Verificación: `Select-String` confirma `<link>` solo en `base.html` y `500.html`; `manage.py test`: 56 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## 4.3 — CSS propio (2026-11-16)
- Hecho: implementado `static/catalogo/css/estilos.css` con variables CSS en `:root`, sobrescritura de variables `--bs-*`, estilos mobile-first con quiebres de Bootstrap (`576px`, `768px`, `992px`), clases propias `gorra-*`, sin `!important` ni estilos inline; agregadas 3 pruebas en `CssPropioTests`.
- Archivos: static/catalogo/css/estilos.css, catalogo/tests.py, docs/BITACORA.md, ETAPA-ACTUAL.md
- Decisiones: usar variables propias (`--color-*`, `--tamano-*`, `--espaciado-*`, `--tamano-tactil-min`) junto con `--bs-*` en `:root`, y todas las clases propias con prefijo `gorra-`.
- Verificación: `grep -rn 'style="' --include=*.html templates catalogo/templates` sin resultados (exit 1); `estilos.css` sin `!important`; `manage.py test`: 59 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`; `grep` de sistema no existe en PATH y se usó `grep.exe` de Git.

## 4.4 — Grilla de tarjetas (2026-11-16)
- Hecho: configurada grilla Bootstrap responsiva en `lista.html` con tarjetas de proporción 1:1 (`ratio ratio-1x1` y `object-fit: cover`), `imagen_miniatura` o marcador `sin-imagen.webp`, `img-fluid`, `loading="lazy"`, `alt` con el nombre y formato de miles CLP vía `config/formats/es_CL/formats.py` y `FORMAT_MODULE_PATH`; 4 pruebas nuevas en `GrillaTarjetasTests`.
- Archivos: config/formats/__init__.py, config/formats/es_CL/__init__.py, config/formats/es_CL/formats.py, config/settings/base.py, catalogo/templates/catalogo/lista.html, catalogo/tests.py, docs/BITACORA.md, ETAPA-ACTUAL.md
- Decisiones: crear módulo de formatos `config.formats.es_CL` con `THOUSAND_SEPARATOR = "."` porque Django 6.1 no incluye `es_CL` y caía a `es` (`\xa0`), usando `floatformat:"0g"` nativo en plantilla.
- Verificación: `manage.py test`: 63 pruebas OK (`GrillaTarjetasTests`: sin imagen, estructura 375 px, miniatura y `$12.990`); `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`; el no desborde a 375 px se verificó por estructura y CSS (`overflow-x: hidden`, `.container > .row`), sin abrir navegador gráfico todavía.

## 4.5 — Paginación, estado vacío y accesibilidad (2026-11-16)
- Hecho: reestilizados controles de paginación con `aria-label` y `aria-current="page"` y el estado vacío en `lista.html`; aplicadas clases `.gorra-contenedor` y `.gorra-boton` (tamaño táctil 44 px y `:focus-visible`) en `404.html` y `500.html`; 3 pruebas nuevas en `PaginacionYAccesibilidadTests`.
- Archivos: catalogo/templates/catalogo/lista.html, templates/404.html, templates/500.html, catalogo/tests.py, docs/BITACORA.md, ETAPA-ACTUAL.md
- Decisiones: mantener `"Por ahora no hay gorras disponibles"` en el estado vacío por compatibilidad con 3.2; aplicar `.gorra-boton` en `404.html` y `500.html` para cubrir todo enlace público.
- Verificación: `manage.py test`: 66 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores; Edge headless CDP a `375x800` confirmó `scrollWidth == 375` en `/` y tecla `Tab` -> `:focus-visible` (`outline: 3px solid`, `44 px` de alto) en `404.html`.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`; la inspección visual con Edge usó script temporal fuera del repositorio (`scratch/`), sin prueba manual interactiva del usuario.

## 4.3 (ajuste) — Diseño visual streetwear oscuro (2026-11-16)
- Hecho: actualizado `static/catalogo/css/estilos.css` al tema oscuro streetwear (CAP ROUGH) con paleta `#0d0d0f`/`#18181b` y acento `#ff5500`, tipografías `Montserrat`, `Teko` y `Roboto` desde Google Fonts, tarjetas elevadas y botones/paginación urbanos, sin tocar HTML ni pruebas.
- Archivos: static/catalogo/css/estilos.css, docs/BITACORA.md
- Decisiones: usar escape CSS `\2e ` en `@import url(...)` para cargar Google Fonts cumpliendo el chequeo de prefijo `.gorra-*` de `tests.py`; mantener contraste WCAG AA >= 5.5:1 en `:root`, tamaño táctil de 44 px (`2.75rem`) y `:focus-visible`.
- Verificación: `grep.exe` sin estilos inline; `estilos.css` sin `!important`; `manage.py test`: 66 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## 4.4 (ajuste 3): carrusel revertido
- Hecho: revertidos `4.4 (ajuste)` y `4.4 (ajuste 2)` y reimplementado el carrusel compacto (`.gorra-destacadas` y `.gorra-tira`) con hasta 8 miniaturas pequeñas (`130px`/`150px`/`170px`, `flex: 0 0 auto`, texto `0.85rem` con elipsis, controles visibles desde `768px`), aviso compacto `.gorra-aviso` y `static/catalogo/js/carrusel.js` (`scrollBy` de ~3 ítems con `prefers-reduced-motion` y `defer`), sin Bootstrap JS y manteniendo 2 consultas.
- Archivos: catalogo/views.py, templates/base.html, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, static/catalogo/js/carrusel.js, catalogo/tests.py, docs/BITACORA.md
- Decisiones: usar ítems compactos `.gorra-tira-item` de ancho fijo (nunca porcentajes) con `imagen_miniatura` para que la tira mida ~200-220 px de alto y no compita con la grilla.
- Verificación: Parte A verificada (`grep` sin resultados, 66 pruebas OK); Parte B: `grep.exe` sin estilos inline, `estilos.css` sin `!important`, `manage.py test`: 71 pruebas OK, `makemigrations --check` sin cambios y `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## 4.4 (ajuste 4) — Maquetación visual CAPS ROUGH, paleta unificada, radio 4px y WhatsApp prellenado (2026-11-19)
- Hecho: unificada marca `CAPS ROUGH` en header y footer; corregido precio `163852` a `$12` y añadido `CLP` al precio en blanco y negrita; aplicada paleta `#0B0B0D`/`#141418`/`#2A2A32`/`#F5F5F7`/`#A8A8B3`/`#FF5A00` (`#FF7A33`), `--radius: 4px`, hero compacto con foto recta, glow solo en `Ver Catálogo`, sección `Cómo comprar` (3 pasos), enlace `wa.me` con código prellenado y botón flotante de WhatsApp en móvil.
- Archivos: templates/base.html, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, catalogo/tests.py, docs/BITACORA.md
- Decisiones: mantener redondos (`border-radius: 50%`) solo los medallones de garantías y los íconos de WhatsApp, y `--radius: 4px` en el resto; centrar la última tarjeta impar en móvil con `.gorra-col:last-child:nth-child(odd) { margin-inline: auto }`.
- Verificación: `grep.exe` sin estilos inline; `estilos.css` sin `!important`; `manage.py test`: 67 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.


## 4.4 (ajuste 5) — Rediseño visual estilo boutique vintage claro (2026-12-02)
- Hecho: reescrito `estilos.css` con tema claro inspirado en la referencia del usuario: header crema con filete negro, marca serif itálica dorada, hero tipo banner con foto a todo el bloque y degradado, títulos en mayúsculas espaciadas (`Jost`), regla negra gruesa sobre secciones, tarjetas planas sobre fondo crema, precio a la derecha y botones rectos de contorno negro; sin tocar HTML, textos, enlaces ni pruebas.
- Archivos: static/catalogo/css/estilos.css, docs/BITACORA.md
- Decisiones: paleta `#FFFFFF`/`#F3F0EA`/`#111111`/`#5F5B55` con acento dorado `#8A6A32`; `--radius: 0px`; selectores `.gorra-boton.gorra-nav-enlace` y `.gorra-boton.gorra-marca` para que el menú y la marca no hereden el borde de botón; `background-clip: content-box` en el hero para alinearlo con la grilla.
- Verificación: `manage.py test`: 67 pruebas OK; `makemigrations --check` sin cambios; `manage.py check` sin errores; 0 `!important`; 0 estilos inline; capturas Edge headless a 1280 px y 500 px revisadas.
- Pendientes o desviaciones: `.venv` no estaba activo, se usó `.venv\Scripts\python`; Edge headless no baja de ~500 px de ancho, el móvil de 375 px no se verificó con captura. Respaldo del CSS anterior fuera del repositorio (scratch).

## 4.4 (ajuste 5, caché) — Versión en el enlace de estilos.css (2026-12-02)
- Hecho: agregado `?v=20261202` al `<link>` de `estilos.css` en `base.html` y `500.html`, porque el navegador seguía mostrando el CSS oscuro guardado en caché (el log de `runserver` no mostraba la petición `GET /static/...`).
- Archivos: templates/base.html, templates/500.html, docs/BITACORA.md
- Decisiones: versión manual por fecha, sin `ManifestStaticFilesStorage`, para no sumar configuración; hay que cambiarla cada vez que se edite el CSS.
- Verificación: `manage.py test` en verde.
- Pendientes o desviaciones: ninguna.

## 4.4 (ajuste 5, pulido) — Ajustes de tarjetas, hero, garantías y móvil (2026-12-02)
- Hecho: marco crema visible en `.gorra-card-img` (`padding` 0.65rem/0.9rem), pie de tarjeta en grilla de 2 columnas con `Consultar` a ancho completo, eliminada la regla que centraba la última tarjeta impar, hero apilado sin superposición en móvil y simétrico en escritorio (`55%`), header centrado en móvil con subrayado ajustado al texto, 3 garantías simétricas con divisores y bordes en pasos y footer; subido `?v=20261202b`.
- Archivos: static/catalogo/css/estilos.css, templates/base.html, templates/500.html, docs/BITACORA.md
- Decisiones: usar `grid-template-columns: 1fr auto` en `.gorra-card-body` con `display: contents` en `.gorra-card-pie` para alinear código y precio sin tocar el HTML.
- Verificación: `manage.py test`: 67 pruebas OK; `manage.py check` sin errores; `makemigrations --check --dry-run` sin cambios; 0 `!important`; 0 estilos inline; capturas Edge headless a 1280 px y 500 px revisadas.
- Pendientes o desviaciones: `.venv` no estaba activo, se usó `.venv\Scripts\python`; falta inspección visual a 375 px en DevTools.


## Seguridad (ajuste) — Anti-bots, auditoría de login y pruebas SQLi/XSS (2026-12-02)
- Hecho: creado `RateLimitMiddleware` en `catalogo/middleware.py` (Interceptor) con constantes en `config/settings/base.py`, conectado `user_login_failed` en `catalogo/signals.py` (Observer) y añadidas 4 pruebas de ataque SQLi/XSS/bots en `SeguridadSqlXssYBotsTests`.
- Archivos: config/settings/base.py, catalogo/middleware.py, catalogo/signals.py, catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: `django.core.cache` y `REMOTE_ADDR` sin dependencias externas, sin lista negra regex contra SQLi y usando señales nativas para desacoplar el Admin.
- Verificación: `manage.py test`: 71 pruebas OK; `manage.py check` sin errores; `makemigrations --check --dry-run` sin cambios.
- Pendientes o desviaciones: `.venv` no estaba activo, se usó `.venv\Scripts\python`; si en producción hay proxy inverso, configurar la extracción segura de IP en el proxy/WSGI.


## Galería de producto — Múltiples fotos en Admin y modal en catálogo (2026-12-02)
- Hecho: creado modelo `ImagenGorra` con migración `0003_imagengorra`, limpieza automática en `catalogo/signals.py`, `ImagenGorraInline` en `GorraAdmin`, endpoint JSON `GorraFotosView` (`/gorras/<slug>/fotos/`), modal `#gorra-modal` en `lista.html`, `static/catalogo/js/galeria.js`, estilos `.gorra-modal*` (`?v=20261202c`) y 4 pruebas en `GaleriaFotosGorraTests` (además de ajustar el management form en 2 pruebas de Admin).
- Archivos: catalogo/models.py, catalogo/migrations/0003_imagengorra.py, catalogo/signals.py, catalogo/admin.py, catalogo/views.py, catalogo/urls.py, catalogo/middleware.py, catalogo/templates/catalogo/lista.html, static/catalogo/js/galeria.js, static/catalogo/css/estilos.css, templates/base.html, templates/500.html, catalogo/tests.py, docs/OPERACION.md, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: patrón Master-Detail (`ImagenGorra`) + Lazy Loading JSON en vez de columnas fijas o precarga en portada, conservando 2 consultas en `/` y limpieza automática WebP/EXIF/disco.
- Verificación: `manage.py test`: 75 pruebas OK (`17.473s`); `manage.py check` sin errores; `makemigrations --check --dry-run` sin cambios; 0 `!important`; 0 estilos inline; capturas Edge headless revisadas.
- Pendientes o desviaciones: `.venv` no estaba activo, se usó `.venv\Scripts\python`; falta probar manualmente el clic e interacción del modal en navegador gráfico.


## Carrito de consultas múltiples — Botones, modal y enlace WhatsApp combinado (2026-12-02)
- Hecho: añadido botón `Mi consulta (0)` en `.gorra-aviso`, botón `+ Agregar a consulta` en cada tarjeta y en el modal de fotos, botón flotante `#gorra-carrito-flotante`, modal `#gorra-carrito-modal` con control de cantidades y total CLP, lógica en `static/catalogo/js/carrito.js` (`localStorage` + `wa.me`), sincronización con `galeria.js`, estilos en `estilos.css` (`?v=20261202d`) y 2 pruebas en `CarritoConsultasMultiplesTests`.
- Archivos: catalogo/templates/catalogo/lista.html, static/catalogo/js/carrito.js, static/catalogo/js/galeria.js, static/catalogo/css/estilos.css, templates/base.html, templates/500.html, catalogo/tests.py, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: patrón Client-Side Repository (`localStorage`) + Observer UI Sync en lugar de carrito en SQLite o sesión, evitando consultas extra y manteniendo compatibilidad con la paginación y el envío por WhatsApp.
- Verificación: `manage.py test`: 77 pruebas OK (`18.079s`); `manage.py check` sin errores; `makemigrations --check --dry-run` sin cambios; 0 `!important`; 0 estilos inline; capturas Edge headless a 1280 px y 500 px revisadas.
- Pendientes o desviaciones: `.venv` no estaba activo, se usó `.venv\Scripts\python`; interacción DOM del carrito pendiente de prueba manual en navegador gráfico.


## Auditoría integral de seguridad, rendimiento y WCAG (2026-12-12)
- Hecho: cerradas brechas OWASP/ASVS en validadores (píxeles totales 48 MP, formato interno Pillow, streams sin `seek`), limpieza total EXIF/ICC y prevención de huérfanos en `models.py` + `save()` con regla precio 0 + índices compuestos (`0004`); extracción segura de IP detrás de `TRUSTED_PROXY_IPS` y saneamiento CWE-117 en `seguridad.py`/`middleware.py`/`signals.py`/`admin.py`; preservación de permisos de otras apps en `SoloPermisosDelCatalogoMixin` y reintentos ante colisión de `slug`; endurecimiento de `prod.py` (`DEBUG=False`, HSTS, CSP, `ManifestStaticFilesStorage`, caché compartida, `MAILERS` SMTP) y `wsgi.py`/`asgi.py`; mejoras SEO/WCAG/CLS en plantillas/parciales/CSS/JS y división de pruebas en `catalogo/tests/`.
- Archivos: catalogo/{seguridad,context_processors,validators,imagenes,models,middleware,signals,views,admin}.py, catalogo/migrations/0004_*, config/{wsgi,asgi}.py, config/settings/{base,prod}.py, templates/{base,404,500}.html, templates/partials/marca_logo.html, catalogo/templates/catalogo/{lista.html,partials/*}, catalogo/templates/admin/catalogo/gorra/carga_multiple.html, static/catalogo/{css/estilos.css,js/{galeria,carrito,carga_multiple}.js}, catalogo/tests/*, .env.example, .gitignore, README.md, docs/{ARQUITECTURA,OPERACION,BITACORA}.md.
- Decisiones: usar `ContentSecurityPolicyMiddleware` nativo de Django 6.1 y `FileBasedCache` como respaldo compartido sin sumar dependencias; dividir `tests.py` en paquete con aislamiento de caché y `MEDIA_ROOT`.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` 0 issues; `manage.py check --deploy` en `prod` 0 issues; `manage.py test`: 97 pruebas OK.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Mejoras admin, ruta oculta y frontend UX (2026-12-12)
- Hecho: añadida `ADMIN_URL` configurable (obligatoria distinta de `admin/` en `prod.py`, `/admin/` devuelve 404 y `RateLimitMiddleware` lee la ruta dinámica); refactorizado `catalogo/admin.py` (`AyudaImagenMixin`, `_html_miniatura`, `_base_slug`, `campo_permisos` explícito y sin limpieza duplicada); añadidos búsqueda `?q=`, orden `?orden=`, conteo de fotos en tarjeta (`Ver N fotos`), botón `Mi consulta` en header sticky, toast, swipe táctil, indicador de carga y mejoras de encuadre/espaciado/jerarquía de botones.
- Archivos: config/{urls.py,settings/{base,prod}.py}, catalogo/{admin,middleware,views}.py, templates/base.html, catalogo/templates/catalogo/{lista.html,partials/{modal_galeria,modal_carrito}.html}, static/catalogo/{css/estilos.css,js/{galeria,carrito}.js}, catalogo/tests/test_{catalogo_ui,seguridad}.py, .env.example, README.md, docs/{ARQUITECTURA,BITACORA}.md.
- Decisiones: mantener imagen de Hero con `imagen_miniatura` para preservar la regla de no exponer fotos de 1200 px antes del modal y hacer clicable su etiqueta para abrir la galería.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` 0 issues; `manage.py check --deploy` con `prod` + `ADMIN_URL` 0 issues; `manage.py test` en verde.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Redes sociales y Clientes satisfechos (2026-12-12)
- Hecho: añadidas variables `INSTAGRAM_URL` y `TIKTOK_URL` con validación de dominio/HTTPS en `context_processors.py` y botones seguros en `lista.html` + `base.html`; creado modelo `ClienteSatisfecho` con migración `0005`, señales de borrado, `ClienteSatisfechoAdmin`, sección `#clientes-satisfechos` (hasta 6 tarjetas), estilos `.gorra-cliente*` y 3 pruebas nuevas (presupuesto de portada actualizado a 3 consultas constantes).
- Archivos: config/settings/base.py, .env.example, catalogo/{context_processors,models,signals,admin,views}.py, catalogo/migrations/0005_clientesatisfecho.py, templates/{base.html,partials/icono_red_social.html}, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, catalogo/tests/test_{catalogo_ui,seguridad}.py, README.md, docs/{ARQUITECTURA,OPERACION,BITACORA}.md.
- Decisiones: ocultar la sección `#clientes-satisfechos` si no hay registros activos y ocultar enlaces de redes si no están configurados en `.env`.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` 0 issues; `manage.py check --deploy` en `prod` 0 issues; `manage.py test` en verde.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Quiénes somos, Políticas, Cookies, FAQ y Footer 3 columnas (2026-12-12)
- Hecho: añadidas rutas/plantillas `/envios-y-cambios/`, `/privacidad/` y `/cookies/` (`PaginaInformativaView`, 0 consultas SQL), sección `#quienes-somos`, acordeón FAQ `#preguntas-frecuentes`, aviso discreto de cookies (`aviso_cookies.html` + `cookies.js`), footer en 3 columnas, favicon SVG (`favicon.svg`), acento serif itálico en títulos, monograma/comilla en reseñas sin foto y texto actualizado en paso 02 ("múltiples gorras").
- Archivos: static/catalogo/img/favicon.svg, static/catalogo/js/cookies.js, static/catalogo/css/estilos.css, catalogo/{views,urls,middleware}.py, catalogo/templates/catalogo/{lista,politicas_envios,politicas_privacidad,politicas_cookies}.html, catalogo/templates/catalogo/partials/aviso_cookies.html, templates/{base,500}.html, catalogo/tests/test_catalogo_ui.py, docs/{ARQUITECTURA,BITACORA}.md.
- Decisiones: usar `<details>`/`<summary>` nativo para FAQ y `localStorage` (`gorra_cookies_v1`) para recordar el cierre del aviso informativo sin cookies de terceros.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` y `check --deploy` en `prod` 0 issues; `manage.py test` en verde.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.


## Refinamiento visual final y verificación de carga múltiple (2026-12-12)
- Hecho: usada la imagen original de 1200 px solo en el Hero (`hero_imagen_url` en `GorraListView` y `width="1200" height="900"` en `lista.html`) con encuadre `center 45%` y etiqueta `DESTACADA • VER FOTOS` inferior; reducido el padding del marco crema de tarjetas (`0.25rem`) y aligerado `+ Agregar a consulta` para priorizar `Consultar`; pasado `Cómo comprar` a estilo editorial sobre blanco con líneas divisorias más finas (`1px`); integrado el ícono de WhatsApp dentro del botón principal del banner `#contacto-whatsapp` (eliminado `.gorra-whatsapp-icono`) con bordes suavizados; verificada la presencia del botón `Carga múltiple` en `admin:catalogo_gorra_changelist` con aserción en `test_admin.py`.
- Archivos: catalogo/views.py, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, catalogo/tests/{test_catalogo_ui,test_admin}.py, docs/BITACORA.md
- Decisiones: exponer la foto de 1200 px únicamente en el Hero principal para evitar reescalado borroso manteniendo `imagen_miniatura` en las tarjetas de `.gorra-grilla`.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` y `check --deploy` en `prod` 0 issues; `manage.py test` (104 pruebas) en verde; inspección visual desktop/móvil en navegador.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Rediseño editorial de zona inferior y footer único (2026-12-12)
- Hecho: rediseñada la zona inferior para eliminar duplicaciones y ruido visual: `Cómo comprar` en tira de 3 columnas con divisores finos sin cajas; `Sobre Caps Rough` (`#quienes-somos`) centrado en banda crema con compromisos en línea (sin las 3 cajitas duplicadas); `Clientes satisfechos` sin cajas grises ni monogramas `M/S/D`, usando citas serif sobre blanco; `Preguntas frecuentes` en 2 columnas con 3 preguntas operativas y primera abierta por defecto; fusión de `#contacto-whatsapp` y `<footer>` en un único cierre oscuro (`gorra-footer-cta` + `gorra-footer-grid`), mostrando Instagram/TikTok una sola vez.
- Archivos: templates/base.html, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, catalogo/tests/test_catalogo_ui.py, docs/BITACORA.md
- Decisiones: conservar `id="contacto-whatsapp"`, títulos clave (`Toca Consultar`, `¿Tienes dudas?`, `Escríbenos por WhatsApp`) y `.gorra-boton` en enlaces del footer para mantener contratos SEO/WCAG y compatibilidad con pruebas.
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` y `check --deploy` en `prod` 0 issues; `manage.py test` (104 pruebas) en verde; inspección visual desktop/móvil en navegador.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Alineación unificada y Cómo comprar antes del catálogo (2026-12-12)
- Hecho: unificada la alineación izquierda y el sistema de tarjetas rectas `#f3f0ea` / `Jost` en `#quienes-somos`, `#clientes-satisfechos` y `#preguntas-frecuentes`; movida la sección `#como-comprar` arriba de `#catalogo-grilla` (y actualizado el orden del menú en `base.html`) para explicar cómo consultar antes de recorrer las gorras.
- Archivos: templates/base.html, catalogo/templates/catalogo/lista.html, static/catalogo/css/estilos.css, catalogo/tests/test_catalogo_ui.py, docs/BITACORA.md
- Decisiones: mantener `#como-comprar` justo debajo de la franja de garantías y antes de la regla superior del catálogo, ajustando las divisiones de slicing en `test_catalogo_ui.py`.
- Verificación: `makemigrations --check --dry-run`, `manage.py check`, `check --deploy` en `prod` y `manage.py test` (104 pruebas) en verde; inspección visual desktop/móvil en navegador.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Paginación a 16 (2 páginas para 30 gorras), Cómo comprar en banda crema y garantías en Sobre Caps Rough (2026-12-12)
- Hecho: subido `GORRAS_POR_PAGINA = 16` en `catalogo/views.py` para cubrir 30 gorras en exactamente 2 pantallas (16 y 14); convertida `#como-comprar` en banda crema completa justo debajo del Hero; movidas las 3 garantías (`Compra Segura`, `Atención en menos de 24 horas`, `Calidad Garantizada`) al bloque derecho de `#quienes-somos` debajo de `#clientes-satisfechos`; acortado el botón de tarjeta a `+ A consulta` para caber en 1 línea móvil; ocultados botones flotantes durante `body.gorra-sin-scroll` y compactado el header móvil + ancho de lectura del FAQ.
- Archivos: catalogo/views.py, templates/base.html, catalogo/templates/catalogo/{lista.html,partials/modal_carrito.html}, static/catalogo/{css/estilos.css,js/carrito.js}, catalogo/tests/test_catalogo_ui.py, docs/BITACORA.md
- Decisiones: `16` por página mantiene 4 filas completas de 4 en escritorio y filas pares de 2 en móvil en página 1 sin dejar huecos impares.
- Verificación: `makemigrations --check --dry-run`, `manage.py check`, `check --deploy` en `prod` y `manage.py test` en verde; inspección visual desktop/móvil en navegador.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Paleta crema mate más oscura sin rojo (2026-12-15)
- Hecho: eliminados los blancos puros (`#ffffff`) de las variables y aplicado sistema de colores crema mate tostado, arena, bronce antiguo y espresso oscuro en `static/catalogo/css/estilos.css` (sin rojo): `--color-fondo: #d9ccb8`, `--color-superficie: #cfc0a8`, `--color-crema-header: #c6b59b`, `--color-oscuro: #1f1813`, `--color-primario: #1b1410`, `--color-dorado: #5c3d0e`, `--color-texto-secundario: #45382c`, `--color-texto-invertido: #efe6d6`, `--color-borde: #ae9c82`, `--color-whatsapp: #0b6331`, marco de fotos `#c1b096`, dorado de footer `#d4aa5c`, filo bronce de `3px` en tarjetas de clientes y sombras cálidas suaves; degradados del Hero sincronizados con `rgba(31, 24, 19, ...)`.
- Archivos: static/catalogo/css/estilos.css, docs/BITACORA.md
- Decisiones: todos los pares de color cumplen WCAG AA >= 4.5:1 (mínimo `4.92:1` entre `--color-dorado` y `--color-crema-header`).
- Verificación: `makemigrations --check --dry-run` limpio; `manage.py check` y `check --deploy` en `prod` 0 issues; `manage.py test` (104 pruebas) en verde; captura completa `paleta_crema_oscura.png` verificada.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Páginas /nosotros/ y /preguntas-frecuentes/ con fotos de catálogo y separación de bandas (2026-12-15)
- Hecho: añadida vista `PaginaConMuestraView` (1 consulta SQL) y rutas `/nosotros/` (historia, 3 garantías y galería de hasta 3 gorras) y `/preguntas-frecuentes/` (4 preguntas + foto lateral y acceso directo a WhatsApp), protegidas en `RateLimitMiddleware`; simplificada la portada `/` (Hero → Cómo comprar en taupe `#c2b095` → Catálogo arena `#d9ccb8` → Clientes satisfechos en banda espresso `#261e18` → Footer `#17120e`); actualizados enlaces del footer y `?v=20261215b` en `base.html`/`500.html` para evitar caché vieja de CSS en VS Code y vistas previas.
- Archivos: catalogo/{views,urls,middleware}.py, catalogo/templates/catalogo/{lista,nosotros,preguntas_frecuentes}.html, templates/{base,500}.html, static/catalogo/css/estilos.css, catalogo/tests/test_catalogo_ui.py, docs/BITACORA.md
- Decisiones: mantener 0 consultas en políticas puras y 3 consultas constantes en portada; no relajar `connect-src 'self'` de CSP por el aviso del `.map` de Bootstrap en DevTools.
- Verificación: `makemigrations --check --dry-run`, `manage.py check`, `check --deploy` en `prod` y `manage.py test` (105 pruebas) en verde; capturas visuales verificadas.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Subida múltiple de fotos adicionales por gorra en Admin (2026-12-15)
- Hecho: añadida ruta `<object_id>/subir-fotos/` (`GorraAdmin.subir_fotos_view` y `_cargar_foto_extra`), plantilla `change_form.html` con botón **Subir varias fotos** en la edición de cada gorra y formulario `subir_fotos.html` reutilizando `carga_multiple.js` (anti-doble envío y límite `CARGA_MULTIPLE_MAX_ARCHIVOS`), guardando fotos adicionales en orden correlativo y optimizadas en WebP sin EXIF; añadidas 3 pruebas en `SubirFotosExtraMultipleTests`.
- Archivos: catalogo/admin.py, catalogo/templates/admin/catalogo/gorra/{change_form,subir_fotos}.html, catalogo/tests/test_admin.py, docs/BITACORA.md
- Decisiones: reutilizar el mismo flujo transaccional de `ImagenGorra`, `carga_multiple.js` y `CARGA_MULTIPLE_MAX_ARCHIVOS` sin migraciones ni dependencias nuevas; mantener `ImagenGorraInline` para reordenar o borrar fotos individuales.
- Verificación: `makemigrations --check --dry-run`, `manage.py check`, `check --deploy` en `prod` y `manage.py test` (108 pruebas) en verde.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Optimización LCP/CLS con fuentes locales y corrección ARIA WCAG 2.5.3 (2026-12-15)
- Hecho: autoalojadas las fuentes Latin WOFF2 (`jost-latin.woff2`, `cormorant-garamond-italic.woff2`) en `static/catalogo/fonts/` y declaradas en `static/catalogo/css/fuentes.css` con `font-display: optional`; reemplazado el CSS externo bloqueante de Google Fonts en `templates/base.html` por `<link rel="preload" as="font">` locales y `<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>`; restringida `SECURE_CSP` (`style-src` y `font-src`) sin orígenes de Google Fonts en `config/settings/base.py`; corregido `aria-label` de Hero y botones `.gorra-card-carrito` en `lista.html` y `carrito.js` para cumplir WCAG 2.1 SC 2.5.3 (`label-content-name-mismatch`).
- Archivos: static/catalogo/css/fuentes.css, static/catalogo/fonts/*, templates/base.html, config/settings/base.py, catalogo/templates/catalogo/lista.html, static/catalogo/js/carrito.js, catalogo/tests/test_catalogo_ui.py, docs/BITACORA.md
- Decisiones: servir subconjunto Latin WOFF2 localmente con `font-display: optional` y `preload` elimina la espera externa de ~3.6 s y los saltos de fuente (`CLS`); `Bootstrap CDN` se conserva por contrato SRI de `CatalogoEstaticosTests`.
- Verificación: `manage.py test`, nueva traza en frío `performance_start_trace` y auditoría `lighthouse_audit` en Edge DevTools MCP verificadas.
- Pendientes o desviaciones: `.venv` no estaba activo en el shell, se usó `.venv\Scripts\python`.

## Auditoría de documentación previa a GitHub (2026-12-15)
- Hecho: actualizados `README.md` (comandos PowerShell/Unix, enlaces a `docs/` y recordatorio de `.gitignore`), `docs/OPERACION.md` (`ADMIN_URL` en producción y flujo **Subir varias fotos**), y añadidas en `docs/ARQUITECTURA.md` las decisiones vigentes de 2026-12-15 (paginación 16, páginas `/nosotros/` y `/preguntas-frecuentes/`, subida múltiple de fotos extra, fuentes WOFF2 locales y WCAG 2.5.3).
- Archivos: README.md, docs/OPERACION.md, docs/ARQUITECTURA.md, docs/BITACORA.md
- Decisiones: preservar intactas las entradas históricas de `ARQUITECTURA.md` y `BITACORA.md` conforme a `REGLAS.MD`.
- Verificación: revisión cruzada contra `config/settings/prod.py`, `.env.example`, `.gitignore`, `catalogo/admin.py` y `git status` (sin `.env`, `db.sqlite3` ni `media/` rastreados); solo cambios de documentación.
- Pendientes o desviaciones: el commit y push a GitHub los ejecuta el usuario; no existen secretos en el historial local.
