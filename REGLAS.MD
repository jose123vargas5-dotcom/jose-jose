# REGLAS.md — Catálogo de gorras (protocolo del agente)

Este archivo contiene las reglas que aplican a **toda** subetapa. El detalle de cada subetapa está en `etapa-N.md`; solo se te entregará el archivo de la etapa que toca.

## Protocolo de trabajo
1. Lee este archivo completo y `ETAPA-ACTUAL.md` antes de generar cualquier código.
2. Trabaja **una subetapa a la vez** (0.1, 0.2, 1.1...). Al terminarla, entrega el resumen y **detente**. No generes ni menciones código de subetapas posteriores hasta recibir autorización explícita.
3. No modifiques `REGLAS.md` ni los archivos `etapa-*.md`. `ETAPA-ACTUAL.md` es una copia de la etapa vigente: ahí, y solo ahí, marcas las casillas que hayas verificado.
4. Trabaja sobre el proyecto existente (`config`). No ejecutes `startproject`. Al empezar, comprueba que `.venv` esté activo; si no lo está, usa `.venv\Scripts\python` e indícalo en el resumen.
5. Antes de crear un archivo, revisa si ya existe.
6. No agregues dependencias que la subetapa no pida.
7. Cada subetapa incluye al menos una prueba o comando de verificación.
8. **No implementes nada fuera de la subetapa.** Si crees que algo extra sería útil, propónlo en el resumen y espera autorización.

## Resumen obligatorio al terminar cada subetapa
Entrégalo en el chat, con este formato y orden:
1. **Qué se hizo**: 2 a 4 líneas.
2. **Archivos**: creados y modificados.
3. **Comandos ejecutados** y su resultado, resumido (incluye el total de pruebas).
4. **Decisiones tomadas** y por qué (si las hubo).
5. **Checklist**: cada casilla con el resultado real del comando que la verifica.
6. **Desviaciones o problemas** respecto a las reglas o a la etapa.
7. **Commit sugerido**: archivos que lo componen y mensaje (desde la 0.2). El commit lo hace el usuario.
8. Cierre: "Detenido; espero autorización para continuar."

**Honestidad del resumen:** nunca marques una casilla como cumplida si no ejecutaste su verificación. Si no pudiste verificarla, escribe "no verificado" y explica por qué.

## Commits (los hace el usuario)
- **No ejecutes `git add`, `git commit` ni `git push`, ni comandos que descarten o muevan cambios (`git reset`, `git checkout`, `git restore`, `git stash`, `git clean`).** Solo puedes usar comandos de lectura como `git status`, `git diff` y `git log`.
- Al terminar cada subetapa, deja el trabajo **listo para commitear**: `python manage.py test` completo en verde y `python manage.py makemigrations --check` sin cambios pendientes.
- Revisa `git status` y avisa si aparece `.env`, `db.sqlite3`, `media/` o `.venv/`: no deben commitearse.
- En el resumen, propone el commit: lista de archivos y mensaje sugerido en español con formato `tipo(ámbito): descripción` (por ejemplo, `feat(catalogo): lista paginada`).
- El usuario commitea normalmente al terminar cada etapa, no cada subetapa. En el resumen sugiere igualmente el mensaje correspondiente a la subetapa. Si un archivo mezcla cambios de una subetapa y de un ajuste, indícalo.
- Los commits empiezan con la 0.2, cuando ya existe `.gitignore`.
- Si algo quedó sin verificar, dilo explícitamente para que el usuario no commitee todavía.

## Cierre de etapa
Al terminar la última subetapa de una etapa, además del resumen entrega **"Cambios respecto a la etapa"**, tomado de la bitácora, con tres listas: correcciones (algo que la etapa decía mal o dejaba ambiguo), agregados (algo nuevo que no estaba) y descartes (algo que resultó innecesario). No edites `etapa-N.md`: el usuario lo actualiza con esa lista.

## Reglas transversales de código
- Docstrings en módulos, clases y funciones, estilo Google (`Args:`, `Returns:`, `Raises:`). Type hints en parámetros y retornos.
- Ningún secreto en el código: todo vía `.env`.
- Las constantes de negocio (por ejemplo, los límites de imagen) viven en settings. Los mensajes y las pruebas leen el valor de ahí; no repiten el número.
- **Manejo de errores**:
  - Prohibido `except:` o `except Exception:` sin motivo; se captura la excepción específica.
  - Los errores de configuración fallan al arrancar, con mensaje claro en español que nombre la variable y apunte a `.env.example`.
  - Los errores de usuario nunca muestran trazas ni detalles internos; muestran un mensaje amable.
  - Todo error inesperado se registra con `logging` (no con `print`).
- **Alertas al usuario**: mensajes en español, claros y con `role="alert"`. Se usa el framework `messages` de Django y se muestran con clases de alerta de Bootstrap.
- **Plantillas**: las globales (`base.html`, `404.html`, `500.html`) viven en `templates/`, incluida en `TEMPLATES["DIRS"]`. Las de la app, en `catalogo/templates/catalogo/`.
- **Estilos**: se rigen por la Etapa 4. Nunca estilos inline (`style="..."`) ni bloques `<style>` dentro de plantillas.

## Documentación
Forma parte de cada subetapa: si no está actualizada, la subetapa no está terminada.

| Archivo | Qué contiene | Cómo se actualiza |
|---|---|---|
| `README.md` | Máximo una pantalla: requisitos previos, instalación, tabla de variables de entorno, cómo ejecutar el servidor y las pruebas (`python manage.py test`). | **Se crea en la 0.2.** Desde ahí se actualiza cada vez que una subetapa agrega una variable, comando o requisito. Antes de la 0.2 no aplica. |
| `docs/ARQUITECTURA.md` | Registro de decisiones. Cada entrada de 3 o 4 líneas: *Decisión / Motivo*. | Solo se agregan entradas; no se reescribe lo anterior. Se crea en la 1.2. |
| `docs/OPERACION.md` | Una página, en lenguaje no técnico, para quien administra el catálogo. | Se crea en la 2.5 y se actualiza si cambia algo que afecte a quien administra. |
| `docs/BITACORA.md` | Registro cronológico de lo realizado. | **Solo se agregan entradas, nunca se reescriben las anteriores.** Se crea en la 0.1. Una entrada por subetapa. |

**Formato de cada entrada de la bitácora** (máximo 10 líneas):

```
## <subetapa> — <título> (<fecha>)
- Hecho:
- Archivos:
- Decisiones:
- Verificación:
- Pendientes o desviaciones:
```

Si hay que ajustar algo de una subetapa ya cerrada, se agrega una entrada nueva titulada `<subetapa> (ajuste)`; la original no se toca. Las decisiones que no son de una sola subetapa o que quedan pendientes se anotan en *Pendientes o desviaciones*.

La bitácora dice qué se hizo y cuándo; `ARQUITECTURA.md` dice qué se decidió y por qué, de forma duradera. No se reemplazan entre sí.