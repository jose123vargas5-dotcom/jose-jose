# Etapa 2 — App `catalogo` y modelo `Gorra`
(Reglas generales en `REGLAS.md`.)

## 2.1 Modelo
- Crear la app `catalogo` y registrarla en `INSTALLED_APPS`.
- Campos: nombre, slug (único), precio, imagen, imagen_miniatura (se llena en la 2.3), activa, creada_en.
- Validaciones: nombre no vacío, precio mayor o igual a 0.
- Índices en los campos de filtro y orden (`activa`, `creada_en`).
- `__str__` y `Meta.ordering` definidos.
- [ ] Migraciones creadas y aplicadas
- [ ] Una gorra con precio negativo es rechazada por validación

## 2.2 Almacenamiento y validación de imágenes
- Instalar Pillow (versión fija) y configurar `MEDIA_URL` (`/media/`) y `MEDIA_ROOT` (`BASE_DIR / "media"`).
- Constantes en settings: formatos permitidos (jpg, jpeg, png, webp; **sin SVG ni GIF**), peso máximo de subida (5 MB) y lado mayor máximo de entrada (6000 px).
- `upload_to` con función que genera un nombre seguro: `gorras/<año>/<mes>/<uuid>.<ext>`. Nunca se usa el nombre original del archivo.
- Validadores en `catalogo/validators.py`: extensión, peso y **contenido real** (abrir con Pillow y llamar a `verify()`). No se confía en la extensión ni en el tipo MIME que declara el navegador.
- Mensajes de error en español, sin términos técnicos y con el límite explícito (por ejemplo: "La imagen pesa más de 5 MB").
- La imagen es opcional: el modelo debe tolerar gorras sin imagen.
- [ ] Un archivo de texto renombrado como `.jpg` es rechazado
- [ ] Un archivo de más de 5 MB es rechazado y el mensaje indica el límite
- [ ] El archivo guardado no conserva el nombre original

## 2.3 Procesamiento de imágenes
- Al guardar una imagen nueva: corregir la orientación según EXIF, **eliminar los metadatos** (EXIF, incluida la ubicación GPS), redimensionar a un máximo de 1200 px en el lado mayor y guardar optimizada en WebP (calidad 85).
- Generar una miniatura de 400 px en el lado mayor en `imagen_miniatura`. La grilla usa la miniatura.
- Procesar solo cuando la imagen cambia, no en cada `save()`.
- Si Pillow falla al procesar, se lanza `ValidationError` con mensaje claro, se registra en el log y no se guarda nada a medias.
- Agregar entrada en `docs/ARQUITECTURA.md`: por qué WebP y por qué 1200 px y 400 px.
- [ ] Una imagen de 4000 px queda en 1200 px o menos
- [ ] La imagen guardada no tiene metadatos EXIF
- [ ] Guardar la gorra sin cambiar la imagen no vuelve a procesarla

## 2.4 Ciclo de vida de los archivos
- Al reemplazar la imagen o eliminar la gorra, se borran los archivos anteriores (original y miniatura) para no dejar huérfanos. Se hace con signals y `transaction.on_commit`.
- Si el archivo ya no existe, el borrado no falla; se registra en el log.
- En desarrollo, `media/` se sirve solo con `DEBUG=True` (en el `urls.py` global, dentro de `if settings.DEBUG`).
- `media/` está en `.gitignore`.
- [ ] Eliminar una gorra borra sus dos archivos del disco
- [ ] Reemplazar la imagen borra los archivos anteriores

## 2.5 Admin
- `list_display`, `search_fields`, `list_filter` y `activa` editable desde la lista.
- Vista previa de la miniatura en el formulario del admin (`readonly_fields`).
- Crear `docs/OPERACION.md`: cómo subir una gorra, formatos y peso permitidos (según 2.2), que las imágenes grandes se reducen solas (según 2.3), cómo activar o desactivar una gorra, qué significa cada mensaje de error de imagen y que la carpeta `media/` debe incluirse en los respaldos.
- [ ] Se puede crear, editar y desactivar una gorra desde el admin
- [ ] `docs/OPERACION.md` explica esos pasos sin términos técnicos
