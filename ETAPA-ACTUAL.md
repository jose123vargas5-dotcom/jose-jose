# Etapa 3 — URLs y vista pública
(Reglas generales en `REGLAS.md`.)

## 3.1 URLs
- `catalogo/urls.py` con `app_name = "catalogo"` y la ruta `lista` en la raíz del sitio (`/`). El `config/urls.py` solo hace `include`.
- [x] `reverse("catalogo:lista")` devuelve `/`

## 3.2 Vista con paginación
- `GorraListView` (`ListView`) con solo gorras activas, orden explícito `-creada_en, -id` (el `id` desempata) y **12 por página**.
- Consultas optimizadas, sin N+1. `only()` incluye solo los campos que usa la plantilla.
- Plantilla `catalogo/lista.html` mínima, con miniaturas y sin estilos: los estilos son de la Etapa 4.
- [x] Con 13 gorras hay 2 páginas (12 y 1)
- [x] `assertNumQueries` da el mismo número de consultas con 1, 13 y 43 gorras

## 3.3 Errores de navegación
- Una página inexistente o inválida (`?page=abc`, `999`, `0`, `-1`) responde **404 propio**. No se redirige a la última página.
- Plantillas propias `404.html` y `500.html` en `templates/` (incluida en `TEMPLATES["DIRS"]`), sin detalles técnicos.
- El 500 se prueba simulando una falla y no debe mostrar traza ni el texto del error.
- Agregar entrada en `docs/ARQUITECTURA.md` con el comportamiento elegido para páginas inexistentes y la política de paginación (12 por página, orden explícito).
- [x] `?page=abc`, `999`, `0` y `-1` dan 404 y nunca 500
- [x] El 500 no muestra traza ni el texto del error
- [ ] La decisión sobre `?page=` quedó registrada en `docs/ARQUITECTURA.md`