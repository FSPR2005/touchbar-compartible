# LEEME — base de uso de la Touch Bar (creada el 2026-10-24)

Esta carpeta es **solo de esta Mac** y no sube a ningún lado (ni GitHub, ni Drive). Carpeta 700, archivos 600.
Código: `~/touchbar/uso/`.

| Archivo | Qué es |
|---|---|
| `uso.sqlite` | la base (SQLite) |
| `errores.log` | una línea por error del registro: hora, orden y tipo de error, sin contenido (se recorta solo a 90 días) |
| `LEEME.md` | este archivo |
| `.ultima-limpieza` | marca vacía; su fecha dice cuándo corrió `limpiar` por última vez |

Mientras algo escribe, aparece un archivo temporal `uso.sqlite-journal`: es normal y desaparece solo.

## Qué guarda

Solo conteos y nombres cortos. De cada cosa:

| Tabla | Una fila es | Columnas |
|---|---|---|
| `toques` | un toque de la barra | `t` (segundos desde 1970), `boton` (nombre de la acción de `acciones.sh`), `app` (la que estaba al frente), `ok` (1 funcionó, 0 falló), `permiso` (si falló por un permiso: `automatizacion`, `accesibilidad`, `archivos`, `grabacion-pantalla`, `notificaciones` u `otro`) |
| `app_al_frente` | una racha de una app al frente; solo se agrega fila cuando cambia la app | `t` (cuándo pasó al frente), `app`, `hasta` (la última vez que se vio al frente) |
| `claudes` | cuántas sesiones de Claude vivas hay con un ámbito y un estado, en una lectura (las filas de una lectura comparten `t`) | `t`, `ambito` (`empresa`, `personal`, `personal-separado`, `sin-ambito`), `estado` (`trabajando`, `te-necesita`, `error`, `listo`), `n`. Sin sesiones: una fila con `ninguno` y `n = 0` |
| `foto_semanal` | un dato de una foto: un análisis cargado (A, B, C...) o el resumen de una semana | `fecha`, `fuente` (`A`, `B`, `C` o `semanal`), `tipo` (`apps`, `sitios`, `boton`, `app_min`...), `grupo` (por ejemplo el perfil de Chrome), `clave`, `valor`, `detalle` (categoría corta) |

**Nunca guarda contenido:** ni lo que escribes, ni páginas completas, ni títulos, ni búsquedas, ni archivos, ni carpetas, ni
mensajes. De la web, solo el nombre del sitio. De cada sesión de Claude cuenta cuántas hay: no guarda la carpeta, la terminal,
lo que pide ni el número de proceso. Todo lo que sea de la empresa donde trabajas se guarda como `empresa`, sin detalle.
Si una foto trae texto libre (frases, mensajes, rutas, correos), esa parte se omite y `registrar.py foto` dice cuántas filas omitió.

**Retención:** lo crudo (`toques`, `app_al_frente`, `claudes`) se borra al pasar de 90 días. `foto_semanal` nunca se borra, y antes
de borrar lo crudo se deja la foto semanal de esas semanas, para que el resumen se quede.

## Quién llama cada orden

Se corre así (el mismo Python de siempre): `/usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python ~/touchbar/uso/registrar.py <orden>`

| Orden | Quién la llama | Cuándo |
|---|---|---|
| `toque <boton> <app o -> ok o fallo [permiso]` | `acciones.sh`, en segundo plano | en cada toque, al terminar la acción. Con `-` en lugar de la app usa la última que registró `app` |
| `app <nombre>` | el guion del muñequito (MTMR) | al cambiar de app; si además avisa cada ~60 s que sigue la misma, el tiempo al frente sale exacto (sin avisos, cada racha cuenta a lo más 30 min) |
| `claudes` | algo cada 10 min, por definir en la v3 (con tu OK) | cada 10 min; además lanza `limpiar` sola, como mucho una vez por semana |
| `foto <archivo.json>` | tú o la sesión | al cargar un análisis; cargar el mismo archivo otra vez no duplica filas |
| `limpiar` | a mano, o `claudes` | borra lo crudo de más de 90 días |
| `iniciar`, `estado` | a mano | crear la base; ver integridad, conteos y permisos |

En la v3, `acciones.sh` y el guion del muñequito las llaman; mientras no las llamen, la base solo tiene las fotos.
Las órdenes `toque`, `app` y `claudes` no imprimen nada y siempre salen con 0: si fallan, solo anotan una línea en `errores.log`.

Ejemplo para `acciones.sh` (la v3 lo decide): `/usr/bin/python3 -I -S -X pycache_prefix="$casa/Library/Caches/com.apple.python" "$casa/touchbar/uso/registrar.py" toque "$accion" - ok >/dev/null 2>&1 &`

El nombre de la app al frente se lee sin permisos con `/usr/bin/lsappinfo info -only name "$(/usr/bin/lsappinfo front)"`
(imprime `"LSDisplayName"="<app>"`); es lo que el guion del muñequito puede pasarle a `app`.

Costo medido el 2026-10-24 con la Mac ocupada (carga 4): un `toque` tarda unos 44 ms de principio a fin, y de eso unos 37 ms son solo
el arranque de ese Python (`/usr/bin/python3` es un lanzador que busca el Python real); llamando directo a
`/Library/Developer/CommandLineTools/usr/bin/python3` baja a unos 36 ms. Para correr las pruebas y medirlo otra vez:
`.../uso/pruebas.py` y `.../uso/pruebas.py --medir`.

## Ver el reporte

`/usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python ~/touchbar/uso/revisar-uso.py`

Opciones: `--dias 14`, `--salida ~/touchbar/datos/reporte-AAAA-MM-DD.md`, `--guardar` (deja la foto semanal
de cada semana terminada). El reporte dice qué botones se tocan más y cuáles nunca, en qué apps pasas más tiempo, qué botones
fallan y por qué, y trae propuestas numeradas, cada una con su dato. Nada cambia en la barra sin tu OK.

Para mirar la base a mano (solo lectura):
`/usr/bin/sqlite3 -readonly ~/touchbar/datos/uso.sqlite "select boton, count(*) from toques where t > strftime('%s','now','-7 days') group by boton order by 2 desc"`
(`datetime(t,'unixepoch','localtime')` convierte `t` a tu hora).

## Borrar todo

Un solo comando, con la ruta literal:

`rm -rf ~/touchbar/datos`

Borra la base, el log y este archivo. **También apaga el registro**: sin base, `toque`, `app` y `claudes` no hacen nada ni la
vuelven a crear. Para encenderlo otra vez: `registrar.py iniciar` (crea la carpeta 700, la base 600 y este archivo).
Para vaciar la base sin apagar el registro: borra solo `uso.sqlite` y corre `registrar.py iniciar`.
Si tenías análisis cargados con `registrar.py foto`, se vuelven a cargar con esa misma orden.

## Si algo falla

- `registrar.py estado`: integridad de la base (debe decir `ok`), filas por tabla, permisos y cuántos errores hay.
- `errores.log`: hora, orden y tipo de error (por ejemplo `OperationalError: database is locked`). Un error aislado no pierde
  más que ese registro; si se repite todo el día, revisa que nadie tenga abierta la base con una transacción.
- Si `estado` dice "no hay base", el registro está apagado: corre `iniciar`.
