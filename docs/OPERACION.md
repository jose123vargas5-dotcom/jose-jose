# Cómo administrar el catálogo de gorras

Esta guía es para quien carga y mantiene las gorras. No necesitas saber de computación.

## Entrar al panel
Escribe la dirección de tu sitio seguida de `/admin/`, por ejemplo `www.tusitio.cl/admin/`. Ingresa con tu usuario y contraseña y haz clic en **Gorras**.

## Subir una gorra nueva
1. Haz clic en **Agregar gorra**.
2. Escribe el **nombre** y el **precio** (solo números, sin signo de peso ni puntos).
3. El campo **Slug** se completa solo a partir del nombre. Déjalo como está.
4. En **Imagen**, haz clic en **Elegir archivo** y selecciona la foto. Es opcional: puedes agregarla después.
5. Deja marcada la casilla **Activa** si quieres que la gorra se vea en el catálogo.
6. Haz clic en **Guardar**. Verás una vista previa de la foto.

## Subir varias gorras a la vez (carga múltiple)
1. En la lista de **Gorras**, haz clic en **Carga múltiple** (arriba a la derecha).
2. Haz clic en **Elegir archivos** y selecciona hasta **10 fotos** de una vez (JPG, PNG o WEBP).
3. Presiona **Cargar fotos**.
4. Verás un resumen: para cada foto, si se cargó o por qué se rechazó. Una foto con problemas no impide cargar las demás, y de esa no queda nada guardado.
5. Quedarás en la lista de gorras **inactivas**. Cada gorra nueva tiene precio 0 y como nombre el del archivo (sin la extensión, con espacios en vez de guiones). Corrige **nombre** y **precio** directamente en la lista, marca **Activa** y presiona **Guardar** al final.

Si eliges más de 10 fotos no se carga ninguna: repite el envío con menos. Solo puede usarlo quien tenga permiso para agregar gorras.
## Editar una gorra
Haz clic en su nombre en la lista, cambia lo que necesites (nombre, precio o foto) y presiona **Guardar**. Si cambias la foto, la anterior se borra sola.

## Activar o desactivar una gorra
- **Desde la lista:** marca o desmarca la casilla de la columna **Activa** y presiona **Guardar** al final de la lista.
- **Desde la gorra:** marca o desmarca **Activa** y guarda.

Una gorra desactivada no se muestra en el catálogo, pero no se pierde: puedes activarla de nuevo cuando quieras. En cambio, si usas **Eliminar**, la gorra y sus fotos se borran para siempre.

## Una gorra con precio 0 no se puede activar
Si marcas **Activa** en una gorra con precio 0, al guardar verás este mensaje junto a la casilla y no se guardará nada:

*No se puede activar una gorra con precio 0. Ponle un precio mayor a 0 o déjala inactiva.*

Qué hacer: escribe el precio (mayor a 0) y vuelve a guardar, o deja la gorra desmarcada. Esto vale tanto en el formulario de la gorra como al editar desde la lista. Las gorras de la carga múltiple nacen inactivas con precio 0, así que primero ponles precio y luego actívalas.

## Usuarios y grupos
Solo el **superusuario** puede crear usuarios y grupos y asignarles permisos. Al hacerlo, la lista de permisos muestra únicamente los del catálogo (agregar, cambiar, borrar y ver gorras); los de otras partes del sistema no aparecen, para que nadie los asigne por error.

## Fotos: qué se acepta
- Formatos: **JPG, JPEG, PNG y WEBP**. No se aceptan GIF ni SVG.
- Peso máximo: **10 MB** por foto.
- Tamaño máximo: **8000 píxeles** en el lado más largo.

## Lo que el sistema hace por ti
- **Las fotos grandes se reducen solas.** Puedes subir la foto del celular tal como sale (incluso las de 48 MP); el sistema la deja liviana para que el catálogo cargue rápido.
- **Se quitan los datos de ubicación.** Las fotos de celular suelen guardar dónde y cuándo se tomaron. El sistema borra esa información, así que no queda visible para nadie.

## Mensajes de error de la foto
| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| *Este tipo de archivo no está permitido. Formatos aceptados: JPG, JPEG, PNG, WEBP.* | El archivo no es de un formato aceptado. | Usa una foto en uno de esos formatos. |
| *La imagen pesa más de 10 MB. Elige una imagen más liviana.* | La foto ocupa demasiado. | Elige otra foto o redúcela con la app de fotos del celular. |
| *La imagen es demasiado grande. El lado mayor no puede pasar de 8000 píxeles.* | La foto tiene dimensiones excesivas. | Usa una foto de menor tamaño. |
| *Envíe una imagen válida. El fichero que ha enviado no era una imagen o se trataba de una imagen corrupta.* | El archivo no es una foto real o está dañado. | Prueba con otra foto. |
| *No pudimos procesar la imagen. Prueba con otra foto.* | La foto no se pudo preparar. | Prueba con otra foto. |

Si el error persiste, avisa a quien mantiene el sitio.

## Respaldos
Las fotos se guardan en la carpeta **`media/`** del sitio. Esa carpeta **debe incluirse en tus respaldos**, junto con la base de datos; si no, al restaurar se perderían las fotos.

