## 4.4 (ajuste 3) Revertir carrusel y rehacerlo en formato compacto

### Parte A. Revertir (volver al estado previo al carrusel)
- No usar git reset, checkout, restore, stash ni clean: deshacer a mano solo lo agregado en los ajustes `4.4 (ajuste)` y `4.4 (ajuste 2)`.
- `lista.html`: quitar el aviso, el carrusel de Bootstrap y la tira de tarjetas. Debe quedar como antes de esos ajustes (título + grilla).
- `views.py`: quitar `destacadas` de `get_context_data` y volver el `.only()` a `"id", "nombre", "slug", "precio", "imagen_miniatura"`.
- `base.html`: quitar `bootstrap.bundle.min.js` si se agregó, y cualquier `<script>` de carrusel. Dejar los `<link>` como estaban.
- `estilos.css`: quitar las reglas `.gorra-aviso*`, `.gorra-carrusel*`, `.gorra-tira*` y `.gorra-destacadas*`.
- Eliminar `static/catalogo/js/carrusel.js` si existe, y las pruebas añadidas para esos ajustes.
- `ARQUITECTURA.md` y `BITACORA.md`: quitar lo que ya no aplica y dejar una línea `4.4 (ajuste 3): carrusel revertido`.
- Verificar: `manage.py test` en verde, `makemigrations --check`, `check`, y que `grep -rn "gorra-carrusel\|gorra-tira\|bootstrap.bundle" templates catalogo static` no devuelva resultados.

### Parte B. Carrusel compacto (miniaturas pequeñas, no tarjetas grandes)
- Es una tira horizontal de **miniaturas pequeñas**, de unos 200-240 px de alto en total. No debe parecerse a la grilla ni acercarse a su tamaño.
- Vista: en `get_context_data`, solo si `page_obj.number == 1`, `destacadas` = las primeras 8 gorras de `page_obj.object_list` que tengan imagen. Usa `imagen_miniatura` y no agrega consultas (el total sigue en 2).
- `lista.html`: bajo el título, un aviso compacto `.gorra-aviso` (`role="note"`, una o dos líneas, borde naranjo a la izquierda, con el texto de la captura de pantalla) y, debajo, la sección `.gorra-destacadas` con título pequeño "Nuevos ingresos", botones anterior/siguiente (`<button type="button">` con `aria-label`) y un contenedor `.gorra-tira` (`role="region"`, `aria-label`, `tabindex="0"`). Cada `.gorra-tira-item` lleva imagen cuadrada (`loading="lazy"`, `alt` = nombre), nombre y precio `$12.990` en letra chica. Solo si hay `destacadas`.
- `estilos.css` (prefijo `gorra-`, variables de `:root`, mobile-first, sin `!important` ni estilos inline):
  - `.gorra-tira`: `display: flex; gap: 0.75rem; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: thin`.
  - `.gorra-tira-item`: **ancho fijo**, `flex: 0 0 auto; scroll-snap-align: start`. Base 130px, desde 576px 150px, desde 992px 170px. Nunca porcentajes del contenedor.
  - Imagen: `aspect-ratio: 1 / 1; object-fit: cover; width: 100%`.
  - Nombre y precio en `0.85rem`, una línea con elipsis.
  - Botones anterior/siguiente de >= 44 px, con foco visible; ocultos en celular (se desliza con el dedo) y visibles desde 768px.
- Script `static/catalogo/js/carrusel.js` (sin dependencias, sin `onclick` en el HTML): los botones hacen `scrollBy` de aprox. 3 ítems con `behavior: "smooth"`, o `"auto"` si hay `prefers-reduced-motion`. Cargarlo con `{% static %}` y `defer`. Sin Bootstrap JS.
- Pruebas: página 1 muestra aviso y tira con hasta 8 ítems; página 2 y estado vacío no la muestran; gorra sin imagen no rompe; `assertNumQueries(2)`; suite en verde, `makemigrations --check` limpio, cero `!important`.
- Detenerse y esperar autorización.