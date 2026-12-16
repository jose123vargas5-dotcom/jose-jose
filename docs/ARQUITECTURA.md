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


## Protección anti-bots por middleware e intentos fallidos por señal (2026-12-02)
- Decisión: limitar peticiones por IP (`REMOTE_ADDR`) mediante `RateLimitMiddleware` (Chain of Responsibility) con `django.core.cache` (`5` intentos/60s en `POST /admin/login/` y `60` req/60s en `GET /`) y auditar fallos de login vía señal `user_login_failed` (Observer).
- Motivo: corta fuerza bruta y scraping antes de tocar SQLite sin ensuciar `views.py`, sin instalar librerías externas ni confiar en `X-Forwarded-For` falsificable; SQLi y XSS permanecen cubiertos por ORM parametrizado y auto-escape en lugar de filtros de lista negra.


## Galería de fotos adicionales por gorra y carga bajo demanda (2026-12-02)
- Decisión: almacenar fotos extra en un modelo separado `ImagenGorra` (Master-Detail con `TabularInline` en el Admin y limpieza por señales) y entregarlas vía endpoint JSON `GET /gorras/<slug>/fotos/` bajo demanda para alimentar el modal `#gorra-modal` (`galeria.js`).
- Motivo: evitar columnas fijas (`imagen_2`, `imagen_3`) que limitan la cantidad de ángulos y rompen 1NF, y evitar incrustar fotos de 1200 px o `prefetch_related` en la portada para mantener `GET /` en 2 consultas SQL constantes.


## Carrito de consultas múltiples en cliente con localStorage (2026-12-02)
- Decisión: almacenar la selección del carrito en `localStorage` (`"gorra_carrito_v1"`) mediante `static/catalogo/js/carrito.js` (patrón Client-Side Repository + Observer UI Sync) y armar dinámicamente el enlace `wa.me/?text=...` con códigos, cantidades y total en CLP.
- Motivo: mantener `GET /` en 2 consultas SQL constantes sin escrituras en `db.sqlite3` por visitantes/bots, conservar la selección al navegar entre páginas de la paginación y no introducir dependencias ni endpoints `POST` innecesarios.


## Auditoría OWASP, endurecimiento de producción, WCAG y modularización (2026-12-12)
- Decisión: centralizar seguridad transversal en `catalogo/seguridad.py` (`obtener_ip_cliente` con `TRUSTED_PROXY_IPS`, `sanear_para_log` anti-CWE-117, `url_archivo_segura` y `url_marcador_segura`), activar `ContentSecurityPolicyMiddleware` nativo de Django 6.1, endurecer `config/settings/prod.py` (`DEBUG=False`, HSTS/HTTPS, `ManifestStaticFilesStorage`, caché compartida Redis/FileBased, `MAILERS` SMTP) y apuntar `wsgi.py`/`asgi.py` a `config.settings.prod`.
- Motivo: cerrar vectores de falsificación de IP, inyección de logs, archivos huérfanos tras fallo de BD, bombas de píxeles, sobrescritura de permisos de otras apps en Admin y fallos ante archivos faltantes o despliegues inseguros, garantizando `manage.py check --deploy` limpio con 0 advertencias.
- Decisión: modularizar parciales HTML (`marca_logo`, `icono_whatsapp`, `modal_galeria`, `modal_carrito`), centralizar `WHATSAPP_TELEFONO` por context processor, mover Google Fonts a `<link>` en `base.html`, mejorar contraste WCAG AA (`#7a5c28` y `#0e7a3e`), agregar trampa de foco y dividir `tests.py` en el paquete `catalogo/tests/`.
- Motivo: eliminar duplicación y `@import` bloqueante, cumplir WCAG AA/SEO/CLS sin introducir dependencias externas y mantener una suite de pruebas aislada y mantenible.

## Ruta oculta de admin, refactor de admin.py y mejoras frontend (2026-12-12)
- Decisión: parametrizar la ruta del admin con `ADMIN_URL` (obligatoria distinta de `admin/` en `prod.py`), unificar mixins/helpers en `catalogo/admin.py` y añadir mejoras UX (búsqueda/orden en 2 consultas, botón `Mi consulta` en header, botón `Ver fotos` en esquina superior, jerarquía de botones, swipe táctil, indicador de carga y toast).
- Motivo: reducir ataques automatizados contra `/admin/`, eliminar código duplicado en el panel y mejorar la usabilidad y jerarquía visual del catálogo sin romper la carga diferida ni las 2 consultas SQL de portada.

## Redes sociales y Clientes satisfechos (2026-12-12)
- Decisión: exponer `INSTAGRAM_URL` y `TIKTOK_URL` vía `.env` con validación estricta de esquema `https://` y dominio oficial en `configuracion_catalogo`, y crear el modelo administrable `ClienteSatisfecho` (máx. 6 visibles, con limpieza WebP/EXIF y señales en `signals.py`), manteniendo `GET /` en 3 consultas SQL constantes.
- Motivo: evitar enlaces rotos o esquemas inseguros en redes sociales, permitir al administrador gestionar prueba social real sin editar código ni perder protección EXIF/GPS en fotos de clientes.

## Quiénes somos, Políticas, Cookies, FAQ y Footer en 3 columnas (2026-12-12)
- Decisión: separar textos legales en 3 rutas dedicadas (`envios-y-cambios/`, `privacidad/`, `cookies/`) con `PaginaInformativaView` (0 consultas SQL), añadir bloque editorial `#quienes-somos` + acordeón nativo `<details>` `#preguntas-frecuentes` en portada, footer en 3 columnas, aviso de almacenamiento local/cookies no intrusivo (`cookies.js` con `localStorage`) y favicon SVG propio.
- Motivo: generar confianza comercial y claridad legal sin sobrecargar la portada de texto ni emitir cookies de rastreo ni agregar dependencias externas.

## Paginación a 16 gorras y páginas dedicadas /nosotros/ y /preguntas-frecuentes/ (2026-12-15)
- Decisión: ajustar `GORRAS_POR_PAGINA = 16` en `catalogo/views.py`, crear `PaginaConMuestraView` (1 consulta SQL) para `/nosotros/` y `/preguntas-frecuentes/` con fotos de muestra del catálogo, simplificar la portada a bandas contrastadas (Hero → Cómo comprar → Catálogo → Clientes satisfechos → Footer) y usar paleta crema mate oscura sin rojo con contraste WCAG AA.
- Motivo: cubrir 30 gorras en exactamente 2 pantallas completas, despejar la portada de bloques largos de texto y mantener 3 consultas SQL constantes en `/`.

## Subida múltiple de fotos adicionales por gorra en Admin (2026-12-15)
- Decisión: agregar la ruta `<object_id>/subir-fotos/` (`GorraAdmin.subir_fotos_view`) y el botón **Subir varias fotos** en `change_form.html`, reutilizando `carga_multiple.js`, `CARGA_MULTIPLE_MAX_ARCHIVOS` y la validación/optimización WebP de `ImagenGorra`.
- Motivo: permitir completar ángulos de una gorra existente en un solo envío sin migraciones ni dependencias adicionales, conservando `ImagenGorraInline` para reordenar o eliminar fotos.

## Fuentes autoalojadas WOFF2, CSP font-src 'self' y WCAG 2.5.3 (2026-12-15)
- Decisión: servir los subconjuntos latinos `jost-latin.woff2` y `cormorant-garamond-italic.woff2` localmente desde `static/catalogo/css/fuentes.css` con `font-display: optional` y `<link rel="preload" as="font">`, retirar orígenes de Google Fonts de `SECURE_CSP` (`font-src 'self'`) y alinear `aria-label` con el texto visible en Hero y tarjetas (`lista.html`, `carrito.js`).
- Motivo: eliminar el bloqueo de renderizado externo (~3,6 s) y los saltos de fuente (`CLS 0.46 → 0.00`, `LCP 3779 ms → 601 ms`), reducir superficie externa en CSP y cumplir WCAG 2.1 SC 2.5.3 (`label-content-name-mismatch`, Lighthouse `100/100/100/100`).
