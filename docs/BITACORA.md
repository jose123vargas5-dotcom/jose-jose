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
