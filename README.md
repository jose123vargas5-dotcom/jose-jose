# Catálogo de gorras

## Requisitos previos
- Python 3.12 o superior
- Git

## Instalación
1. Crear y activar el entorno virtual (Windows PowerShell):
   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Instalar dependencias: `pip install -r requirements.txt`
3. Copiar `.env.example` a `.env` (`Copy-Item .env.example .env`) y completar los valores.
4. Aplicar migraciones: `python manage.py migrate`

## Variables de entorno
| Nombre | Qué hace | Ejemplo | Obligatoria |
|---|---|---|---|
| `SECRET_KEY` | Clave secreta de Django | `una-clave-larga-y-aleatoria` | Sí |
| `DEBUG` | Activa el modo depuración | `True` | No (por defecto `False`) |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por coma y sin espacios | `localhost,127.0.0.1` | No (por defecto vacío) |

Si falta `SECRET_KEY`, el arranque falla indicando la variable; revisa `.env.example`.

## Ejecutar
- Servidor: `python manage.py runserver`
- Pruebas: `python manage.py test`
