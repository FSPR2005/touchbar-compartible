# Revisión 2 de la Touch Bar v2: música con progreso y saltos (2026-10-24)

Nada de esto está aplicado: la barra instalada sigue con la v1 y MTMR no se tocó. Esta carpeta es la **revisión 2** con sus vistas previas, sus guiones y los dos scripts para ponerla y quitarla
(sin `--aplicar` solo enseñan lo que harían; con `--aplicar` solo cuando él diga "va"). La raíz de `v2/` tiene la **revisión 1.1**; la 2 es la 1.1 más la música nueva, y se aplica **después de la 1.1**
(como actualización: el script reconoce la huella de la 1.1 y conserva las copias de la v1) o directo desde la v1. Diseño, cuentas y lo que falta probar: `DISENO-V2.md`. Lo ensayado: `ENSAYO.md`.

| Archivo | SHA-256 |
|---|---|
| `items-v2.json` | `2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b` |
| `actualizar-a-v2.sh` | `89d5df5f66785dddbb594556ed15474112eeb0a66ab4a7e2456cac4199ba6a41` |
| `regresar-a-v1.sh` | `4e002b9d16e7ba9eadcd1fa5b4129bb98930bf92fb336c4445f73439b455e241` |
| `acciones.sh` y `sesion-claude.py` (están en la raíz; son los mismos en las dos revisiones y ya traen `musica-saltar`) | `70b66bbcf1e927ab4ba2e1beee04e7f08f8c872f0faa38ca7d3f4c18ed8d10fa` y `18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197` |

`actualizar-a-v2.sh` comprueba esas huellas, la de la 1.1 (`3a72686a…`, como "anterior") y la del preset que está instalado hoy (la v1), y se niega si algo no coincide.

## Qué cambia respecto a la 1.1

| Dónde | Qué cambia |
|---|---|
| Barra principal | Entre ⏮ ⏯ ⏭ entran **−10 s** y **+10 s**; el título con ecualizador (218 pt) se vuelve el **progreso "1:47 ▮▮▮▮▯▯▯▯"** (136 pt). Sigue sumando 1085 pt (744 + 341) con los "▸" de 110, 110 y 128 pt |
| Control ▸ Música ▸ | Pasa de 692 pt usados y 393 negros a 1085 pt: ⏮ **−30 −10** ⏯ **+10 +30** ⏭ (íconos de 44 pt), aleatorio y repetir solo con ícono, volumen − +, "Abrir", el título que corre con el ecualizador y el progreso con el total "1:47 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:35" |
| Lo demás | Igual que la 1.1 (Claudes con /clear y Cierre, Control, Capturas, Más, muñequito, guardián) |

**Cómo funciona el progreso.** La hora avanza cada segundo con el reloj del sistema (`current date`), sin mandarle nada a Spotify. Se le pregunta cada ~5 s (`player state`, `player position`, `duration` e `id` de `current track`, nombres del diccionario de Spotify, `Spotify.sdef` leído del paquete de la app),
enseguida después de un botón (⏯ ⏮ ⏭ "Abrir" o un salto) y cuando el reloj dice que la canción terminó. Los saltos hacen `set player position to …` con la posición más los segundos: nunca bajan de 0 ni pasan de la duración menos 1 s.
Un cambio hecho dentro de la app de Spotify (pausa, otra canción, mover la barra) se ve en la siguiente pregunta: hasta 5 s después. Los botones de salto llaman a `acciones.sh musica-saltar <segundos>` (un entero con signo), el mismo contrato que podrá usar un gesto.

## Qué pasa sin Spotify abierto y sin el permiso (con un doble; no se mandó ningún evento a Spotify)

| Situación | Botón de progreso | Botones de salto y de transporte |
|---|---|---|
| Spotify cerrado | "Spotify" (solo pregunta si está abierto; no lo abre ni le manda eventos) | Notificación "Spotify no está abierto. Toca el botón verde de música para abrirlo."; ⏯ y "Abrir" lo abren |
| Abierto sin canción | "Spotify" | "Spotify no tiene una canción cargada." |
| Sin permiso de Automatización | "Dar permiso" | "Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Automatización." |

(La música de la v1 ya preguntaba a Spotify cada 3.5 s: si funciona, MTMR ya tiene ese permiso.)

## Costo de CPU (cuentas en `DISENO-V2.md`, sección 6)

La música v2 sola cuesta **0.46 % de un núcleo sonando y 0.28 % en pausa** (−0.12 % que la de la v1 al sonar): cabe en el 1 %. **Todo lo animado en conjunto no cabe**, y ya no cabía en la v1: muñequito + guardián + música en proceso, 0.76 a 1.26 % en el modelo (MTMR real con la v1 mide 1.86 a 2.30 %, casi el doble de lo que da el modelo para ese estado);
más los Python que lanzan el muñequito (cada 5 s) y el guardián (cada 10 s), 2.0 % medido hoy, el total está entre 2.8 y 3.3 % en el modelo y en ≈ 4 % con las cifras reales. Para bajarlo (propuestas, no se aplicaron; son piezas del dueño y del council 3):
que el guardián corra cada 30 s en vez de 10 (−0.59 %) y el resumen del muñequito cada 10 s en vez de 5 (−0.56 %): queda en 1.6 a 2.1 %; solo sacar Python del camino lo acerca al 1 %.

## Vistas (`vistas/`)

`vista-v2-principal.png` (barra principal con el progreso), `vista-v2-control-musica.png` (panel Música), `vista-v2-progreso-estados-principal.png` y `-panel.png` (seis estados: al empezar, a la mitad, en pausa, casi al final, Spotify cerrado y sin permiso; con los textos que devuelve el guion),
`vista-v2-huecos.png` (todas las barras; lo que quedara sin botón saldría rayado en rojo: no hay rayas), `vista-v2-claudes.png`, `-control.png`, `-control-mas.png` y `-capturas.png` (igual que en la 1.1) y, de referencia, `vista-v1-huecos.png`, `foto-real-v1-principal.png` e `iconos-nuevos-ampliados.png`.

## Cómo aplicarla (cuando él diga "va")

1. Cierra MTMR (ícono en la barra de menús, Quit). Con el vigía instalado, antes crea `PAUSA`: `touch ~/touchbar/instalador/siempre/PAUSA`, y bórrala al terminar.
2. Si la 1.1 todavía no está puesta: ponla primero con el LEEME de la raíz, o salta directo a la 2 (hace lo de la 1.1 y además la música).
3. `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/actualizar-a-v2.sh` enseña lo que haría, con las huellas ya comprobadas.
4. `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/actualizar-a-v2.sh --aplicar`: guarda una copia del preset y del manifiesto de la v1 en `v2/respaldos/` (en la raíz; si ya había una aplicación de la 1.1, las conserva), apunta el estado para regresar,
pone el preset nuevo con solo lectura y candado, les pone candado a `acciones.sh` y `sesion-claude.py` (si no lo tenían) y deja `instalado.sha256` con 13 huellas y `shasum -c` en OK.
5. `open -a MTMR`. Si es la primera vez que usa los botones de Claude o de la música, macOS pide Automatización (Terminal, System Events, Spotify) y Accesibilidad.
6. Medir: `sh ~/touchbar/mtmr/color/v2/herramientas/muestrear_mtmr.sh` en el mismo tipo de momento y comparar con el 1.86 a 2.30 % de la v1; si sube más de 0.3 %, regresar.

## Cómo regresar

- **A la v1:** cierra MTMR y `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/regresar-a-v1.sh --aplicar` (vuelven el preset y el manifiesto de antes, con la huella de cada archivo recalculada y `shasum -c` en OK, y se quita el candado a `acciones.sh` y `sesion-claude.py`).
**El `regresar-a-v1.sh` de la raíz (el de la 1.1) se niega con la 2 puesta**: usa el de esta carpeta.
- **A la 1.1** (sin la música nueva): lo anterior y después `sh ~/touchbar/mtmr/color/v2/actualizar-a-v2.sh --aplicar` (el de la raíz). Queda idéntica a la 1.1 de la primera vez.

Todas las rutas de los scripts salen de `$HOME`: con un HOME falso (el ensayo) todo ocurre dentro de esa carpeta. Funcionan igual desde esta carpeta que desde la raíz de `v2/`; `acciones.sh`, `sesion-claude.py` y `respaldos/` son siempre los de la raíz.

## Decisiones que son suyas

1. El **título de la canción y el ecualizador** salen de la barra principal (siguen en el panel Música) para que quepan −10, +10 y el progreso.
2. **Aleatorio y repetir** pasan a solo ícono en el panel Música (para que quepa el progreso).
3. **Separación entre botones de un panel: 8 pt** (supuesto hasta medir con la barra real; si no, un panel queda con negro a la derecha o esconde botones).
4. Bajar el CPU: si quiere acercarse al 1 %, que el guardián corra cada 30 s y el resumen del muñequito cada 10 s (piezas suyas; no se tocaron).

Las decisiones de la 1.1 (el lugar libre dice "libre"; ninguna acción de Claude escribe cuando la sesión "te necesita") siguen siendo suyas: están en el LEEME de la raíz.

## Qué revisar cuando MTMR y Spotify estén corriendo (no se pudo probar sin ellos)

- Que el total del panel diga la duración real de la canción (el diccionario dice "segundos" y Spotify a veces devuelve milisegundos; el guion acepta las dos).
- Que −10, +10, −30 y +30 muevan la canción donde dicen, también en pausa y con un anuncio, y que cerca del principio o del final no se pasen; qué hace Spotify al terminar la canción tras un +30.
- Que el progreso avance de a un segundo sin saltos, y que al terminar una canción cambie a la siguiente en un segundo o dos.
- Que la barra principal y el panel Música no tengan negro a la derecha y que el último botón (el progreso) no desaparezca: `screencapture -x -b ~/foto.png` y `/usr/bin/python3 -I -S ~/touchbar/mtmr/color/v2/herramientas/comparar-foto.py ~/foto.png ~/touchbar/mtmr/color/v2/revisiones/rev-2/items-v2.json ~/touchbar/mtmr/color/v2/escenario-vista.json principal <vista-v2>` (la barra del panel se llama `control/musica`; `vista-v2` es el programa que compila `herramientas/armar_todo.sh` desde `herramientas/vista-v2.swift`).
- Que los íconos de −10, +10, −30 y +30 se vean (PNG de 48×48) y que los textos del progreso no se corten.
- Lo de la 1.1 que sigue pendiente: `/clear` y Cierre de verdad en Terminal, los tres "▸" con y sin `width`, y que el lugar libre diga "libre".

## Qué se corrigió respecto a lo que dejó D

La revisión 2 que D publicó en la raíz a las 12:48 no se podía aplicar donde quedó (los scripts buscaban `acciones.sh` y `respaldos/` en `revisiones/rev-2/`), un corte brusco en la actualización dejaba el preset truncado sin que `regresar` lo arreglara, el contador tardaba hasta 4.8 s en ver la canción siguiente
(ahora 1.4 s), y faltaba el costo de los Python en la cuenta de CPU. Detalle y pruebas: `DISENO-V2.md`, sección 9, y `ENSAYO.md`, sección 2. El `items-v2.json` de D (`1d30572f…`) ya no es el de esta carpeta (`2a627758…`).

## Qué hay en esta carpeta

`items-v2.json`, `actualizar-a-v2.sh`, `regresar-a-v1.sh`, `DISENO-V2.md`, `ENSAYO.md`, este `LEEME.md`; `guiones/` (los 14 guiones de AppleScript tal como van dentro del preset); `vistas/`; `herramientas-rev2/` (los programas con que se probó: HOME falso, flujos, cortes, guion con reloj y Spotify de mentira, validador, sumas de anchos, costo de Python);
`parches/herramientas.diff` (los cambios que les tocan a las plantillas de `../../herramientas/`, que no se tocaron: `cd ../../herramientas && patch -p1 < ../revisiones/rev-2/parches/herramientas.diff`; sin él, `armar_todo.sh` rehace la versión de D).
