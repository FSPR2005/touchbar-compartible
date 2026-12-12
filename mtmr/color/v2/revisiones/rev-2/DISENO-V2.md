# Touch Bar v2: diseño técnico

Estado al 2026-10-24 (revisión 2, revisada y completada por D2): `items-v2.json` (huella `2a627758…`) validado y ensayado; nada instalado y MTMR no se tocó. Complementa a
`../../../DISENO-COLOR.md` (la v1 instalada) y a `../../RESPUESTAS-MTMR.md` (lo que dice el código de MTMR 0.27, con archivo:línea). Este archivo vive en `v2/revisiones/rev-2/`; la raíz de `v2/`
tiene la revisión 1.1 y lo que las dos comparten (`acciones.sh`, `sesion-claude.py`, `herramientas/`, `iconos/`, `escenario-vista.json`, `RESPUESTAS-MTMR.md`). Cómo aplicarla y regresar: `LEEME.md`. Lo ensayado: `ENSAYO.md`.
Lo que se corrigió respecto a lo que dejó el ayudante D: sección 9.

Marcas: **[FOTO]** medido en la foto real de la barra instalada (v1, 2026-10-24 11:35); **[MEDIDO]** medido aquí con AppKit o AppleScript en un programa aparte;
**[PROBADO]** probado con un doble (sin Spotify, sin teclear); **[CÓDIGO]** dice el código o el diccionario citado; **SUPUESTO n** lo que se eligió para avanzar,
con el efecto de moverlo; **[SIN PROBAR]** solo se comprueba con MTMR corriendo o con Spotify abierto.

## 1. Qué cambia respecto a la v1

| Dónde | Qué cambia | Fuente del pedido |
|---|---|---|
| Barra principal | −10 s y +10 s entre ⏮ ⏯ ⏭; el botón del ecualizador se vuelve el progreso "1:47 ▮▮▮▮▯▯▯▯" (hora que avanza por reloj, 8 celdas); los tres "▸" llevan `width` medido; suma 1085 pt | Dueño: música como en Spotify, sin huecos negros |
| Control ▸ Música ▸ | Transporte completo (⏮ −30 −10 ⏯ +10 +30 ⏭), aleatorio y repetir solo con ícono, volumen de Spotify, "Abrir", el título que se desplaza (con el ecualizador de la v1) y el progreso con el total "1:47 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:35"; suma 1085 pt | ídem |
| Claudes ▸ | `🧹 /clear` y `📦 Cierre`; los cuatro lugares pasan a ancho fijo y un lugar libre dice "libre" (sección 4) | Dueño, 2026-10-24 |
| Control ▸ | Sin brillo −/+ ni volumen −/+; luz del teclado, silencio, Oscuro, Wi-Fi, Despierto y candado con más ancho (sección 5) | Dueño, 2026-10-24 |
| Capturas ▸, Control ▸ | Los botones de 40 pt de solo emoji (`📋` ×2, `🎨`, `🔒`) pasan a ícono PNG: salían vacíos (`RESPUESTAS-MTMR.md`, sección 6) | Foto del dueño |
| Todas las barras y paneles | `width` fijo en cada botón y suma exacta de 1085 pt (sección 2) | Regla del dueño: siempre toda la barra usada |

El muñequito, el guardián de memoria, Forzar, Oscuro/Wi-Fi/Despierto (con la misma lógica), Capturas y Más son los de la v1; en Capturas y Más solo se ensancharon botones.

## 2. Anchos: qué se midió y qué se supuso

### 2.1 El modelo [FOTO]

Reproduce la foto real al punto: con la v1 y los "▸" reales (110, 110 y 128 pt), `comparar-foto.py` da los 11 botones con diferencia 0.0 pt (`RESPUESTAS-MTMR.md`, 5.6).

| Concepto | Valor | Origen |
|---|---|---|
| Primer botón | x = 0 pt | [FOTO] |
| Bisel visible | `width` − 2 pt (1 pt de margen por lado) | [FOTO] |
| Entre botones de la izquierda de la barra principal | 8 pt (10 visibles) | `BasicView.swift:29` + [FOTO] |
| Entre botones del centro | 1 pt (3 visibles); el centro empieza 8 pt después del último de la izquierda | `ScrollViewItem.swift:9` + [FOTO] |
| Los tres "▸" de la barra principal | 110, 110 y 128 pt | [FOTO] |
| Ancho útil | 1085 pt: empieza en 0 [FOTO]; hasta el borde derecho [SIN PROBAR] (en capturas de otros Mac del repositorio de MTMR el contenido llega a 3 y 7.5 pt del borde) | `RESPUESTAS-MTMR.md`, 5.2 |

**SUPUESTO 1: la separación entre botones de un panel es de 8 pt**, como en la barra principal. Un panel no usa el `BasicView`: sus botones son elementos del `NSTouchBar` del
sistema (`GroupBarItem.swift:51-59`) y esa separación la pone el sistema. A ojo, en la foto que vio la coordinación del panel Capturas los huecos se ven de unos 10 pt
(8 + 1 por lado), que cuadra. **Efecto de moverlo:** cada pt de diferencia mueve el final de un panel (n − 1) pt: con 8 botones 7 pt, con 16 botones 15 pt. Si es mayor, el sistema
**esconde botones enteros** (`RESPUESTAS-MTMR.md`, 5.4); si es menor, queda negro a la derecha. Se corrige reconstruyendo con `--sep-panel N` (un comando) después de medir:
el dueño abre cada panel y `screencapture -x -b foto.png` + `herramientas/comparar-foto.py` dice dónde cae cada botón.

**SUPUESTO 2: los "▸" anidados** (Música ▸ y Más ▸ dentro de Control) llevan `width` 120 y 119; su ancho natural no se midió. Con `width` explícito mandan los 120 y 119 si MTMR lo aplica
(en AppKit se aplica: [PROBADO]); si no lo aplicara, el botón mediría su tamaño natural.

**SUPUESTO 3: holgura del texto.** Un texto con `width` fijo deja al menos 17 pt entre el contenido y el borde: en la foto real cupo un contenido de 113 pt en un bisel de 130, y los
"▸" naturales traen 19. El validador avisa de lo que quede con menos (hoy solo el chip de memoria de la v1: 14 pt en "RAM OK").

### 2.2 Cuánto usa y cuánto queda negro cada barra (medido con `vista-v2`, el modelo de arriba)

| Barra o panel | v1: usa / hueco negro | v2: usa / hueco negro | Qué parte es medida |
|---|---|---|---|
| Principal | 999 / 86 pt | **1085 / 0** | Medida en la foto (los 11 marcos de la v1 coinciden a 0.0 pt); la v2 usa el mismo modelo |
| Claudes ▸ | 746 / 339 | **1085 / 0** | Estimada: separación de panel (SUPUESTO 1); los lugares de la v1 eran de ancho variable |
| Control ▸ | 1001 / 84 | **1085 / 0** | Estimada: separación de panel y los dos "▸" anidados (SUPUESTO 2) |
| Control ▸ Música ▸ | 692 / 393 | **1085 / 0** | Estimada: separación de panel (SUPUESTO 1) |
| Control ▸ Más ▸ | 1031 / 54 | **1085 / 0** | Estimada: separación de panel |
| Capturas ▸ | 1032 / 53 | **1085 / 0** | Estimada: separación de panel |

"Hueco" es 1085 menos el fin del último marco; el bisel del último botón termina 1 pt antes, así que a la vista queda 1 pt negro en el borde (87.0 pt con la v1 en la foto: 86 + 1).
Las cifras de la v1 en los paneles salen de `vista.swift` con su estimación de los "▸" y lugares; son las de `DISENO-COLOR.md` corregidas con los "▸" reales de la barra principal.
`vistas/vista-v2-huecos.png` dibuja todas las barras con lo que quede sin botón rayado en rojo (en la v2 no hay rayas) y `vistas/vista-v1-huecos.png` es la de la v1.

### 2.3 Cómo suma cada una (todo con `width`; los 8 pt van entre botones a la izquierda y 1 pt entre los del centro)

- **Principal** (1085): esc 48 · muñequito 124 · Claudes ▸ 110 · memoria 100 · Control ▸ 110 · Capturas ▸ 128 · Forzar 68 → 688 + 7 × 8 = 744; centro: ⏮ 40 · −10 40 · ⏯ 40 · +10 40 · ⏭ 40 · progreso 136 = 336 + 5 × 1 = 341; 744 + 341 = **1085**.
- **Claudes ▸** (1085): esc 48 · ✕ 30 · 4 lugares de 176 (704) · /clear 124 · Cierre 123 → 1029 + 7 × 8 = **1085**.
- **Control ▸** (1085): esc 48 · ✕ 30 · luz del teclado − 72 · + 72 · silencio 72 · Oscuro 135 · Wi-Fi 115 · Despierto 150 · candado 72 · Música ▸ 120 · Más ▸ 119 → 1005 + 10 × 8 = **1085**.
- **Música ▸** (1085): esc 48 · ✕ 30 · ⏮ 44 · −30 44 · −10 44 · ⏯ 44 · +10 44 · +30 44 · ⏭ 44 · aleatorio 44 · repetir 44 · vol − 44 · vol + 44 · Abrir 64 · título 132 · progreso 207 → 965 + 15 × 8 = **1085**.
- **Más ▸** (1085): esc 48 · ✕ 30 · Mission Control 136 · Launchpad 131 · Escritorio 119 · Protector 119 · Apagar pantalla 162 · Dormir 101 · Emoji 91 · Salir 76 → 1013 + 9 × 8 = **1085**.
- **Capturas ▸** (1085): esc 48 · ✕ 30 · Área 62 · 📋 Área 87 · Ventana 86 · portapapeles 52 · Pantalla 84 · portapapeles 52 · Grabar 103 · Touch Bar 124 · Carpeta 110 · Última 99 · paleta 52 → 989 + 12 × 8 = **1085**.

`✕` (el tipo `close`) mide siempre 30 pt: MTMR lo fija (`TouchBarController.swift:105-117`).

### 2.4 Sin bailar

Con `width` fijo ningún botón cambia de tamaño al cambiar su texto o su ícono (`TouchBarController.swift:343-345`). Dentro del botón el texto va centrado, así que si su ancho cambiara, el texto se movería: por eso la hora lleva
espacios finos que igualan el ancho de las cifras (sección 3.3). Un botón de AppleScript nunca devuelve texto vacío (MTMR lo encogería a ancho 0, `AppleScriptTouchBarItem.swift:52`): los lugares libres dicen "libre" y los toggles de aleatorio y repetir devuelven un carácter invisible (U+200B).

### 2.5 Si algo no coincide con la foto

`herramientas/comparar-foto.py <foto.png> items-v2.json escenario-vista.json <barra> <vista-v2>` dice, botón por botón, esperado contra medido, y avisa si faltan botones (el sistema los escondió) o si queda negro. Probada con la foto real de la v1: 11 de 11 a 0.0 pt.

## 3. Música v2

### 3.1 Diccionario de Spotify (`/Applications/Spotify.app/Contents/Resources/Spotify.sdef`, leído sin abrir ni mandar eventos a Spotify)

| Nombre exacto | Tipo y unidad | Línea del .sdef | Uso |
|---|---|---|---|
| `player state` | enumeración `ePlS`: `stopped`, `playing`, `paused`; solo lectura | 28 (enumeración 5-15) | estado: suena, pausa, parado |
| `player position` | `real`, en **segundos**; se lee y se escribe | 31 | posición; los saltos hacen `set player position to …` |
| `current track` | `track`; solo lectura | 22 | de ahí salen `duration`, `id`, `name` y `artist` |
| `duration` (de `current track`) | `integer`; el diccionario dice "en **segundos**" | 59 | duración; ver abajo |
| `id` (de `current track`) | texto | 74 | saber si cambió la canción |
| `name`, `artist` (de `current track`) | texto | 77, 50 | el título del panel (guion de la v1) |
| `sound volume` | entero de 0 a 100; se lee y se escribe | 25 | volumen de Spotify (v1) |
| `shuffling`, `repeating` | booleano; se leen y se escriben | 43, 37 | aleatorio y repetir (v1); `shuffling enabled` y `repeating enabled` comparten el código `pReE`: no se usan |
| `next track`, `previous track`, `playpause`, `pause`, `play`, `play track` | comandos | 93-120 | ⏭ ⏮ ⏯ |

**`duration`: unidad sin comprobar.** El diccionario dice segundos, pero Spotify ha devuelto milisegundos (recuerdo de uso, `[SIN VERIFICAR]`); no se puede comprobar sin mandarle un evento a Spotify y se pidió no hacerlo. Los guiones aceptan las dos:
un valor de 10 000 o más que cabe como milisegundos (la posición no pasa de su milésima más 2 s) se toma como milisegundos. El único caso que se equivoca es una canción de menos de 10 s en milisegundos o una de más de 2.8 h en segundos.
Cuando el dueño tenga Spotify abierto se confirma con la barra a la vista: el total del panel tiene que decir la duración real.

### 3.2 La barra de progreso (`guiones/principal-musica-progreso.applescript` y `guiones/musica-progreso-panel.applescript`; la plantilla es `../../herramientas/plantillas/progreso.applescript` con el parche de `parches/herramientas.diff`)

- **La hora sale del reloj del sistema** (`current date`), no de Spotify: guarda en `property` la posición que le dio Spotify (`pos0`), la hora en que se la dio (`t0`), la duración, la canción (`id`) y el estado; cada ejecución calcula `pos0 + (ahora − t0)` sin mandarle nada a Spotify.
- **Cuándo pregunta a Spotify** (con `tPregunta`, la hora de la última pregunta: por reloj, no por cuenta de ejecuciones): (a) cada 5 s; (b) enseguida si un botón dejó la marca (abajo); (c) enseguida si, según el reloj, **la canción acaba de terminar** (la siguiente ya empezó), y después cada 1 s hasta verla o hasta que el estado deje de ser "suena" (agregado por D2: antes la canción nueva tardaba hasta 4.8 s en verse, ahora hasta 1.4 s [PROBADO con doble, sección 5 de `ENSAYO.md`]). Al preguntar **corrige** el contador si cambió la canción (`id`), cambió el estado (suena, pausa, parado) o la posición real se aparta más de 2 s de la calculada; un desfase menor de 2 s no lo mueve (el reloj tiene resolución de 1 s: así el contador no salta hacia atrás). Un cambio hecho en la app de Spotify a media canción (pausa, otra canción, mover la barra) solo se puede ver al preguntar: **hasta 5 s después** (MTMR no recibe avisos de Spotify y no se le mandan eventos de más).
- **Corre cada 0.7 s**: menos de 1 s para que ningún segundo se salte aunque otra ejecución de la misma cola (las que lanzan Python gastan de 55 a 100 ms de CPU, sección 6.2) la retrase unas décimas; cada ejecución cuesta CPU aunque el texto no cambie (sección 6), así que no es más rápido. MTMR repinta una vez por segundo, cuando el texto cambia.
- **Marca de salto o de acción.** `acciones.sh` deja `/tmp/touchbar-<uid>/musica-salto` (un valor que cambia: `fecha.pid`) después de ⏯, ⏮, ⏭, "Abrir" y cada salto. El guion la lee en cada ejecución (328 µs; si el archivo todavía no existe, un intento fallido cuesta 735 µs y no se repite en 10 ejecuciones) y, si cambió, pregunta a Spotify enseguida: el contador reacciona al toque en menos de 1 s en vez de esperar sus 5 s. No lleva datos. Si el guion no la ve, la hora se corrige sola en 5 s. Si todavía no existe el archivo (primera acción después de que `/tmp` se vació), el primer toque se nota en la siguiente pregunta por reloj (hasta 5 s) y desde el segundo, en el tick siguiente [PROBADO con doble: 0.0 a 5.4 s la primera vez, 0.0 a 0.5 s después].
- **Estados.** Suena: "1:47 ▮▮▮▮▯▯▯▯". Pausa: la hora se queda quieta y entre la hora y la barra sale "‖" en lugar de un espacio. Spotify cerrado, abierto sin canción o con un error de tiempo (2 s): "Spotify" (tocarlo abre o reanuda). Sin el permiso de Automatización (error -1743): "Dar permiso". Nunca devuelve texto vacío (MTMR encogería el botón a ancho 0). Las vistas están en `vistas/vista-v2-progreso-estados-*.png` y salen de los textos que de verdad devuelve el guion (`herramientas-rev2/estados_reales.py`).
- **Sin Spotify abierto y sin el permiso** [PROBADO con doble, sin mandar eventos]: con Spotify cerrado el guion solo pregunta `application id "com.spotify.client" is running` (no manda eventos y no lo abre) cada 5 s y el botón dice "Spotify"; los botones de salto y de transporte avisan "Spotify no está abierto. Toca el botón verde de música para abrirlo." (se sabe con `pgrep`) y ⏯ y "Abrir" abren Spotify. Sin el permiso, el intento de preguntar falla con -1743 antes de llegar a Spotify, el botón dice "Dar permiso" y cada acción avisa "Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Automatización." (la v1 ya preguntaba a Spotify cada 3.5 s: si funciona, MTMR ya tiene ese permiso).
- **Cuántas celdas.** Se calculan de lo que cabe: ancho del botón − 20 pt, menos la hora (una o dos veces) y su separador; 8 celdas en la barra principal (136 pt, canciones de menos de 10 min), 12 en el panel con el total (207 pt). Una canción de 10 min o más pierde una celda por la cifra de más; una de una hora o más, tres o cuatro.

### 3.3 ¿Texto o ícono? Texto, con estas medidas [MEDIDO]

- **Ícono: no sirve para una barra larga.** MTMR reduce toda imagen a 24×24 pt como máximo (`SupportHelpers.swift:41-74`, `ItemsParsing.swift:791-793`): una barra de ancho útil no cabe, solo un anillo de 24 pt. Y un cambio de ícono cuesta lo mismo que un cambio de texto (2.6 a 3.0 ms contra 2.4 a 2.6, sección 6).
- **Caracteres de la barra** (ancho a 15 pt con la letra de los botones, en AppKit; todos de color blanco porque MTMR no deja cambiar el color del texto, `CustomButtonTouchBarItem.swift:334-340`):

| Par | Ancho de cada uno | Veredicto |
|---|---|---|
| `▮` `▯` (U+25AE, U+25AF; los dos de Menlo) | 9.0308 y 9.0308 | **El elegido:** iguales, así la barra mide siempre lo mismo |
| `▰` `▱` | 9.0308 y 13.8504 | mezcla de letras: baila |
| `━` `─` (Helvetica Neue) | 15.0 y 15.0 | una línea con perilla muy bonita, pero con celdas de 15 pt caben 6 |
| `█` y los octavos `▉` … `▏` | 15.0 y 14.94 | celdas de 15 pt |
| `●` `○` | 13.645 y 13.68 | celdas de 13.7 pt |
| `■` `□` | 13.37 y 13.40 | celdas de 13.4 pt |
| `▬` `▭` | 9.0308 y 12.975 | mezcla |

- **Las cifras no tienen el mismo ancho** en la letra de los botones: `0` 9.2139, `1` 6.7236, `2` 8.8184, `3` 9.1699, `4` 9.4189, `5` 9.0381, `6` 9.3164, `7` 8.3057, `8` 9.3457, `9` 9.3164 pt (los dos puntos 4.2188). Sin arreglo, "1:11" mide 24.4 pt y "0:00" 31.9: el texto centrado temblaría 3.7 pt de un lado a otro.
  **Arreglo:** detrás de cada cifra van los espacios que la igualan a la más ancha (el 4): espacio fino (1.875 pt) y espacio de pelo (0.8203 pt), por ejemplo el `1` lleva fino + pelo (2.695 pt, exacto). Resultado con las 3600 horas posibles: la etiqueta de "m:ss" varía 1.90 pt de la más angosta a la más ancha y entre un segundo y el siguiente cambia como mucho 0.72 pt (media 0.26); sin arreglo varía 8.09 pt y cambia hasta 2.66 pt (media 0.90). Como va centrada, la mitad. Los guiones arman las etiquetas igual que la réplica con la que se midió (5184 valores, 0 distintos).
  Repetido por D2 con el texto completo que devuelve el guion (`herramientas-rev2/anchos_etiquetas.py`, 598 estados por canción, medidos con AppKit): de 110.23 a 112.13 pt en la barra principal (varía 1.90 pt y cambia 0.72 pt como mucho entre un segundo y el siguiente) y de 182.47 a 184.37 pt en el panel; con minutos de dos cifras, de 110.75 a 112.52 pt y de 182.72 a 184.50 pt, y con horas, de 106.12 a 107.89 pt y de 183.01 a 184.78 pt. El peor caso, 112.52 pt en un bisel de 134 (136 − 2) y 184.78 pt en uno de 205 (207 − 2), deja 21.5 y 20.2 pt de holgura (el mínimo es 17). Con minutos de dos cifras la etiqueta sola varía 2.50 pt (`preparar_v2.py probar`, 3000 valores).

### 3.4 Los botones de salto

Íconos nuevos de 48×48 (`../../iconos/atras10.png`, `adelante10.png`, `atras30.png`, `adelante30.png`: anillo con flecha y el número; el de −10 y −30 lleva la punta de la flecha a la izquierda y el de +10 y +30, a la derecha, comprobado dibujándolos ampliados), con fondo verde oscuro para distinguirlos del transporte. Un botón de 40 o 44 pt con ícono PNG se pinta bien (⏮ ⏯ ⏭ en la foto real): por eso no llevan texto ("−10" ocuparía unos 26 pt y los botones de solo emoji salían vacíos, `RESPUESTAS-MTMR.md`, sección 6).

### 3.5 Contrato de `musica-saltar <segundos>` (para el gesto de deslizar un dedo que estudia el ayudante F)

Es **una sola acción** para todos los saltos: los botones llaman `/bin/sh …/v2/acciones.sh musica-saltar -10`, `10`, `-30` y `30`; un gesto puede llamar la misma con el número que quiera.

| Punto | Contrato |
|---|---|
| Qué recibe | Un entero con signo, de uno a seis cifras: `^[+-]?[0-9]{1,6}$`. Lo que se **suma** a `player position`. Más de 3600 en valor absoluto se recorta a 3600. **No** acepta decimales (pasar segundos enteros) ni texto |
| Qué hace | Lee `player position` (segundos) y `duration of current track` (con la regla de las unidades de 3.1), calcula `destino = posición + segundos` y escribe `set player position to destino`, todo dentro de un mismo `osascript` (2 s de espera por evento) |
| Topes | Nunca baja de **0** y nunca pasa de la **duración menos 1 s** (llegar justo a la duración haría que Spotify saltara a la siguiente canción). Probado con una canción de 215 s: −10 desde 83.7 → 73.7; +30 desde 83.7 → 113.7; −10 desde 3.5 → 0; −30 desde 0 → 0; +30 desde 200 → 214; +10 desde 214.5 → 214; +1 desde 213 → 214; +5000 (se recorta a 3600) → 214; −5000 desde 500 de 900 → 0 |
| Si Spotify está cerrado | Notificación "Spotify no está abierto. Toca el botón verde de música para abrirlo."; no hace nada más; sale con 1. Se sabe con `pgrep`, no manda ningún evento |
| Si falta el permiso | Notificación "Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Automatización."; sale con 1 |
| Otros avisos | Argumento no válido: "Salto no válido: "…". Usa un número entero de segundos, por ejemplo -10 o 30.", sale con 2. Sin canción cargada (`stopped`): "Spotify no tiene una canción cargada." Sin duración: "Spotify no dice cuánto dura esta canción: no puedo saltar." (sale con 1) |
| Si todo sale bien | **En silencio** y sale con 0 (no avisa en cada gesto). Deja la marca `/tmp/touchbar-<uid>/musica-salto` para que los botones de progreso se actualicen enseguida |
| Costo de una llamada | Un `sh` y un `osascript`: **71 ms de CPU y 84 ms de reloj** medidos sin Spotify (el arranque de `osascript` solo son 46 ms de CPU, 59 de reloj) más el costo de los eventos a Spotify. Un gesto que la llame muchas veces por segundo debería juntarlas: sumar los segundos y llamar una vez al soltar |
| Cómo se prueba sin tocar Spotify | `TB_SIMULAR=1 TB_POS=<segundos> TB_DUR=<segundos> sh acciones.sh musica-saltar -10` corre el mismo manejador `destino` (AppleScript puro) y dice el destino; `TB_SPOTIFY=cerrado` simula Spotify cerrado; `TB_FALLA='texto'` simula un error |

## 4. Botones de Claude (panel Claudes ▸)

`🧹 /clear` escribe `/clear` y Return; `📦 Cierre` escribe `kit de cierre` y Return. Antes de escribir (`claude_teclear` en `acciones.sh`), en este orden, y si algo falla avisa y **no escribe nada**:

1. **La app al frente es Terminal** (`lsappinfo front` y `lsappinfo info -only bundleid`, que no mandan eventos a ninguna app); si no: "Abre la pestaña de Claude primero.".
2. **La tty de la pestaña al frente** (`tell application "Terminal" to return tty of selected tab of front window`, como `claude-barra.py`); solo vale `/dev/ttys` + dígitos. Una ventana sin pestañas (Configuración) o sin ventanas da error y se trata como "no es una sesión de Claude".
3. **Esa tty es una sesión de Claude viva**: `sesion-claude.py ttysNNN` lee `/tmp/claude-estado-<uid>/<uuid>.json` con las reglas de `claude-barra.py` (nombre de UUID, estado conocido, pid vivo, tty igual) y dice solo el estado: `trabajando`, `te-necesita`, `error`, `listo` o `ninguna`.
4. **`te-necesita`: ninguna escribe** ("Claude te está pidiendo algo: respóndele primero (no escribí nada)."): un Return contestaría su pregunta o aprobaría un permiso. **`/clear` además se niega si está `trabajando`** ("Claude está trabajando: /clear borraría la sesión a media tarea."). `Cierre` sí escribe con la sesión trabajando (el mensaje queda en cola). *Las dos negativas de "te necesita" y el lugar "libre" no las pidió el dueño; se le presentan como decisión suya.*
5. **El guion que teclea** (un solo `osascript`, el texto y la tty esperada van como argumentos, nunca dentro del guion) vuelve a comprobar que Terminal sigue al frente, **vuelve a leer la tty de Terminal** y la compara con la revisada (si cambió: "Cambiaste de pestaña: no escribí nada."), escribe con `keystroke`, espera 0.2 s, la vuelve a leer y mira otra vez la app (si cambió entre el texto y el Return: no manda el Return y avisa "Cambiaste de pestaña mientras escribía: dejé el texto sin enviar en la pestaña anterior."), y entonces manda Return. Entre la lectura de la tty del paso 2 y el tecleo pasan unos 150 ms (lo que tarda en arrancar el segundo `osascript`): con la segunda lectura dentro del mismo guion queda un margen de unos milisegundos.

Permisos: Automatización de Terminal y de System Events ("Busca MTMR y activa "Terminal" y "System Events"."), Accesibilidad para las teclas, con los mismos avisos de `acciones.sh`. **Con texto a medias en el renglón de Claude**, el comando se le pega y se manda junto: no se borra el renglón por no adivinar atajos (SUPUESTO 4; si prefieres que mande Ctrl+U antes, es una línea).

**Pruebas (todas con `TB_SIMULAR=1`: no se tecleó nada en ninguna app; `ENSAYO.md`, sección 7):** sesión lista, trabajando, que te necesita, tty sin sesión, proceso muerto, dos sesiones en la misma tty, Chrome al frente, app al frente desconocida, ttys con forma rara (`''`, `/dev/tty`, `…;touch x`, `../ttys003`), permisos que fallan (-1743, -1719, 1002, archivos), cambio de pestaña antes de teclear y antes del Return. El guion que teclea se compiló con `osacompile` sin correrlo y es, línea por línea, el de `acciones.sh`.
`[SIN PROBAR]`: teclear de verdad en Terminal con Claude Code (si el menú de comandos con `/` acepta el Return a la primera) y que `keystroke` escriba bien "/" con el teclado en uso.

**Lugares de sesión.** En la v1 un lugar libre devolvía texto vacío y MTMR escondía el botón (ancho 0); con anchos que se encogen no hay forma de llenar el panel (mide lo que mida cada nombre y, si los nombres son largos, se pasa y el sistema esconde botones). En la v2 cada lugar mide 176 pt siempre y uno libre dice "libre" con un anillo (ícono `vacio`); tocarlo da el mismo aviso de la v1 ("no hay sesión en el lugar N").

## 5. Control ▸

Quita brillo −/+ y volumen −/+ (decisión del dueño, 2026-10-24: usará los gestos de MTMR; el volumen con 2 dedos se probó en vivo, de 100 a 12, y MTMR sí manda teclas). Quedan, sin funciones nuevas: luz del teclado − y + (72 pt cada una), silencio (72), Oscuro (135), Wi-Fi (115), Despierto (150), candado (72, ícono en vez de `🔒`),
Música ▸ (120) y Más ▸ (119). Las acciones `brillo-*` y `volumen-*` siguen en `acciones.sh` (nada las llama; el validador lo avisa) por si se vuelven a poner.
Los gestos de 2 y 3 dedos son una preferencia de MTMR (`AppSettings.swift:10-11`): `aplicar-color.sh --sin-gestos` los apaga; la v2 no los toca.

## 6. CPU

**Lo medido en la MTMR real [MEDIDO, solo lectura con `ps`]**, con la v1 puesta y Spotify abierto: **2.30 %** de un núcleo (D, con 4 sesiones de Claude; 2 min en ventanas de 30 s: 2.37, 2.50, 2.20 y 2.13 %) y **1.86 %** (D2, 2026-10-24 de 13:11 a 13:13: 2.17, 1.60, 1.73 y 1.93 %); en toda su vida (8 h 45 min) gasta en promedio 0.73 % (3 min 49 s de CPU, medido por D). `../../herramientas/muestrear_mtmr.sh` repite la medición. **Esa cifra es solo del proceso MTMR: no incluye los Python que lanzan el muñequito y el guardián** (6.2).

**El arnés (réplica de AppKit sin el servidor de la Touch Bar) da menos** para ese mismo estado (alrededor de 1 %): se queda corto por un factor cercano a 2, así que sus cuentas valen para **comparar la v2 con la v1**, no como valor absoluto.
Hallazgo que corrige a `DISENO-COLOR.md` ("texto igual: 0.015 ms"): en cada refresco MTMR pone `imagePosition` y el título (`CustomButtonTouchBarItem.swift:89-94`), y poner `imagePosition` aunque sea el mismo valor cuesta 0.9 ms de CPU: **un botón que se refresca paga 0.9 ms por refresco aunque su texto no cambie**.

| Qué | Costo | Cuentas |
|---|---|---|
| Refresco sin cambio visible (cualquier botón de AppleScript) | 0.91 ms | `imagePosition` + título igual, repintando lo sucio (0.93 solo `imagePosition`, 0.013 solo el título) |
| Refresco con otro texto | 2.4 a 2.6 ms | 8 celdas: 2.38 a 2.48; panel de 22 celdas con total: 2.50 a 2.61 |
| Refresco con otro texto y otro ícono | 2.6 a 3.0 ms | el de la v1 midió 2.5 |
| Una ejecución del guion de progreso (en proceso) | texto igual 132 µs, texto distinto 299 µs (p90 402); panel 118 y 253 µs; la primera, 27 ms | 400 ejecuciones con un doble sin reloj ni archivo |
| `current date` y leer la marca | 302 µs y 328 µs por ejecución | mismo arnés (el error de un archivo que falta: 735 µs, de ahí la espera de 10 ejecuciones) |
| `application id "…" is running` | 513 µs | una vez cada 5 s |
| Eventos a Spotify (cada 5 s) | **sin medir** | no se mandan eventos a Spotify; **SUPUESTO 5**: 1.6 ms por pregunta del lado de MTMR (4 eventos) |

**Por estado** (ms de CPU por segundo; ×10 da el % de un núcleo; suma lo animado y los guiones en proceso, sin los procesos hijos de Python):

| Elemento | Estado | Cuentas | ms/s |
|---|---|---|---|
| Muñequito (cada 0.5 s: 2 refrescos/s) | listo o trabajando (1 cambio/s) | 2.5 + 0.9 + guion 0.4 | 3.8 |
| | te necesita o error (2 cambios/s) | 2 × 2.5 + guion 0.4 | 5.4 |
| Guardián (cada 1 s) | ok o ámbar | 0.9 + 0.1 | 1.0 |
| | rojo (parpadea) | 2.5 + 0.1 | 2.6 |
| Música **v1** (eco cada 0.5 s) | suena (2 cambios/s) | 2 × 2.5 + guion 0.2 + pregunta cada 3.5 s 0.6 | 5.8 |
| | pausa o cerrado | 2 × 0.9 + 0.2 + 0.6 | 2.6 |
| Música **v2** (progreso cada 0.7 s: 1.43 refrescos/s) | suena | 2.5 + 0.43 × 0.9 + guion (1.43 × 0.762 + 0.167) + pregunta 0.42 | 4.6 |
| | pausa | 1.43 × 0.9 + 1.43 × 0.762 + 0.42 | 2.8 |

| Combinación (barra principal) | v1 | v2 | Cuentas de la v2 |
|---|---|---|---|
| En reposo (muñequito listo, memoria ok, música en pausa) | 7.4 ms/s = 0.74 % | 7.6 = 0.76 % | 3.8 + 1.0 + 2.8 |
| Trabajando y música sonando | 10.6 = 1.06 % | 9.4 = 0.94 % | 3.8 + 1.0 + 4.6 |
| Te necesita o error y música sonando (el "peor caso" de la v1) | 12.2 = 1.22 % | 11.0 = 1.10 % | 5.4 + 1.0 + 4.6 |
| Todo a la vez (memoria en rojo) | 13.8 = 1.38 % | 12.6 = 1.26 % | 5.4 + 2.6 + 4.6 |

### 6.1 La música v2 sola

Cuesta 4.6 ms/s sonando (0.46 %) y 2.8 en pausa (0.28 %); la música de la v1, 5.8 y 2.6. Es decir −1.2 ms/s al sonar (el texto cambia una vez por segundo en vez de dos) y +0.2 en pausa (la hora y la marca). **Cabe en el 1 %** y no sube respecto a la v1. La pregunta de más al terminar la canción (D2) no cambia el costo: 207, 213 y 217 µs de CPU por ejecución con el guion de D contra 213, 209 y 217 µs con el nuevo (tres corridas alternadas de `arnes-osa` sobre los dobles, 400 ejecuciones cada una). Las cuentas de una ejecución de D se repitieron: 239 a 310 µs con el doble (incluye lo que hace el doble); lo caro sigue siendo lo que MTMR hace después (2.5 ms por cambio de texto, 0.9 sin cambio).

### 6.2 Lo que el modelo no cuenta: los Python que lanzan el muñequito y el guardián

Los guiones del muñequito (`claude-barra.py resumen`, cada 5 s) y del guardián (`ram.py`, cada 10 s) lanzan Python con `do shell script`. Cada lanzamiento es un proceso aparte: no sale en la CPU de MTMR (`ps`) y tampoco en el arnés. Lo midió D2 el 2026-10-24 con la CPU de usuario más la de sistema de los procesos hijos (`herramientas-rev2/medir_python.py`: `sh -c` más `/usr/bin/python3 -I -S`, 12 corridas por línea, con prioridad baja y con otras sesiones usando la Mac; dos muestras, la segunda unos 20 min después de la primera; con cada una, los dos Python suman 19.3 y 20.6 ms/s):

| Qué | CPU por corrida (muestra 1 / muestra 2) | Cada | Cuentas |
|---|---|---|---|
| `sh -c` solo (lo que abre `do shell script`) | 5.8 / 7.5 ms | | |
| Python del sistema, sin hacer nada (`-c pass`) | 35.3 / 45.5 ms | | el arranque es dos tercios o más de cada corrida |
| `claude-barra.py resumen` (muñequito) | 53.6 / 58.6 ms, promedio 56.1 | 5 s | 56.1 ÷ 5 = **11.2 ms/s** |
| `ram.py` (guardián) | 98.7 y 79.7 / 84.3 y 91.1 (con y sin `ps`), promedio de las cuatro 88.5 | 10 s | 88.5 ÷ 10 = **8.9 ms/s** |
| **Total de los dos** | | | 11.2 + 8.9 = **20.1 ms/s = 2.0 %** de un núcleo (muestra 1: 10.7 + 8.6 = 19.3; muestra 2: 11.7 + 8.9 = 20.6) |

`DISENO-COLOR.md` estimaba 2.6 % (80 ms cada 5 s y 100 ms cada 10 s: 16 + 10 ms/s); lo medido hoy es 1.9 y 2.1 % en las dos muestras. Es lo mismo en la v1, en la 1.1 y en la 2: esta revisión no agrega ningún Python.

### 6.3 Todo lo animado, con las cuentas (barra principal)

| Combinación | En proceso, v1 | En proceso, v2 | Python | Total v2 | Cuentas del total |
|---|---|---|---|---|---|
| En reposo (muñequito listo, memoria ok, música en pausa) | 7.4 | 7.6 | 20.1 | **27.7 ms/s = 2.8 %** | 3.8 + 1.0 + 2.8 + 20.1 |
| Trabajando y música sonando | 10.6 | 9.4 | 20.1 | **29.5 = 3.0 %** | 3.8 + 1.0 + 4.6 + 20.1 |
| Te necesita o error y música sonando | 12.2 | 11.0 | 20.1 | **31.1 = 3.1 %** | 5.4 + 1.0 + 4.6 + 20.1 |
| Todo a la vez (memoria en rojo) | 13.8 | 12.6 | 20.1 | **32.7 = 3.3 %** | 5.4 + 2.6 + 4.6 + 20.1 |

Con las cifras reales de MTMR en vez del arnés (1.86 a 2.30 % con la v1) más los Python (2.0 %), lo animado en conjunto está alrededor de 3.9 a 4.3 % de un núcleo. Con el panel Música abierto se suma, además, el panel: título de la v1 (5.8 ms/s) más progreso (4.6) más los dos interruptores (≈0.6), ≈11 ms/s, **encima de la barra principal, que sigue corriendo escondida** (`GroupBarItem.swift:34-60` solo cambia los botones que muestra; los de la barra siguen vivos hasta que el ✕ recarga el preset, `TouchBarController.swift:105-112`): en proceso ≈ 9.4 + 11.0 = 20.4 ms/s = 2.0 %, y 40.5 ms/s = 4.1 % con los Python. Un panel de Claudes abierto suma sus 4 lugares a 0.5 s (de 7 a 20 ms/s) y sus 4 Python cada 3 s, como en la v1.

### 6.4 ¿Pasa de ~1 % de un núcleo? Sí, el conjunto; la música sola, no. Cómo bajarlo

- **La música v2 sola: 0.46 % sonando y 0.28 % en pausa. Cumple.**
- **Muñequito + guardián + música, solo la parte en proceso: 0.76 a 1.26 % en el modelo** (1.5 a 2.5 % si se escala por el factor de casi 2 con que el arnés se queda corto frente a MTMR real). Pasa de 1 % en los estados con trabajo y no tiene que ver con esta revisión: la v1 daba 0.74 a 1.38 %.
- **Con los Python: 2.8 a 3.3 % en el modelo y ≈ 4 % con las cifras reales.** Ya pasaba de 1 % en la v1 (2.8 a 3.4 %).

Para bajarlo, de lo que más a lo que menos ahorra (cada uno es un número del preset de la v1 o de un guion que no se tocó: el muñequito y el guardián son del dueño y del council 3, así que son propuestas):

| # | Cambio | Ahorro | Cuentas | Lo que cuesta |
|---|---|---|---|---|
| 1 | Guardián: que `ram.py` corra cada 30 s en vez de cada 10 (`espera` de 10 a 30 en `principal-guardian.applescript`) | **5.9 ms/s (0.59 %)** | 8.85 − 88.5 ÷ 30 (2.95) | el chip tarda hasta 30 s en cambiar de color |
| 2 | Muñequito: que `claude-barra.py resumen` corra cada 10 s en vez de cada 5 (`espera` de 10 a 20 en `principal-muequito.applescript`) | **5.6 ms/s (0.56 %)** | 11.22 − 56.1 ÷ 10 (5.61) | un cambio en las sesiones tarda hasta 10 s en verse |
| | Con 1 y 2: Python de 20.1 a 8.6 ms/s (2.95 + 5.61) | 11.5 ms/s (1.15 %) | total en reposo 27.7 → 16.2 ms/s (1.6 %); con música sonando y trabajando, 29.5 → 18.0 (1.8 %); todo a la vez, 32.7 → 21.2 (2.1 %) | |
| 3 | En proceso: muñequito de 0.5 a 0.7 s (−0.15 % en urgente), guardián rojo parpadeando cada 2 s (−0.08 %), progreso a 0.9 s (−0.05 %) | hasta 0.28 % | cifras de D | el progreso a 0.9 s puede saltarse un segundo de vez en cuando |
| 4 | Sacar Python del camino: leer el estado de las sesiones y de la memoria sin arrancar un intérprete | casi todo lo de los Python | el arranque es 35.3 de 53.6 ms (66 %) y `sh -c` solo cuesta 5.8 | rediseño de dos piezas del council 3; sin medir cuánto costaría la versión nueva |

Aun con 1 y 2 el conjunto queda en 1.6 a 2.1 % en el modelo, y los de 3 le quitan como mucho 0.3 % más: **solo el 4 lo acerca al 1 %.** No se recomienda llamar al Python de las herramientas por su ruta directa (ahorra 3.6 a 9 ms por corrida, ≈ 0.1 a 0.2 %) porque esa ruta cambia cuando se actualizan las herramientas de línea de comandos.

**Para comprobarlo de verdad:** después de aplicar, `../../herramientas/muestrear_mtmr.sh` en el mismo tipo de momento y comparar con el 1.86 a 2.30 % de arriba; si sube más de 0.3 %, regresar. Mide solo MTMR; los Python se miden por corrida con `herramientas-rev2/medir_python.py`. Sin medir (necesitan MTMR corriendo o Spotify abierto con un evento): lo que gasta el servidor de la Touch Bar y los eventos a Spotify (SUPUESTO 5: 1.6 ms por pregunta del lado de MTMR; 4 eventos cada 5 s del lado de Spotify).

## 7. Acciones: lo que cambia en `acciones.sh`

`v2/acciones.sh` es el de la v1 (13 236 bytes, huella `6f8d159e…`, con candado en `mtmr/color/acciones.sh`) con cambios puntuales que arma `../../herramientas/construir_acciones_v2.py` (cada reemplazo se comprueba una sola vez): encabezado; `v1=` (brillo.py y forzar.sh siguen siendo los originales); `spotify_abierto` determinista al simular
(`TB_SPOTIFY=cerrado`); la marca de la música tras ⏯, ⏮, ⏭ y "abrir"; y las acciones nuevas `musica-saltar`, `claude-clear` y `claude-cierre` con `sesion-claude.py`. Todo lo demás, línea por línea, igual. El preset llama al de la v2 en **todos** sus botones; el de la v1 queda donde está, con candado, para regresar.
Las huellas y el candado de `acciones.sh` y `sesion-claude.py` quedan fijados al aplicar; por eso son los mismos en las dos revisiones (el candado impide cambiarlos).

## 8. Lo que no se pudo probar sin MTMR ni Spotify, y decisiones

**Sin MTMR corriendo:** el ancho útil exacto de la barra y qué pasa al pasarse (`RESPUESTAS-MTMR.md`, 5.4); la separación entre botones de un panel (SUPUESTO 1); que `width` fije el de un "▸" en la barra real (sí en AppKit); el ancho natural de los "▸" anidados; que un texto con 17 pt de holgura no se corte; que el centro funcione como zona de recorrido; la CPU real de la v2; los permisos de macOS; que el borde derecho de la barra sea de verdad 1085 pt (si el sistema reservara unos puntos, el último botón de la derecha, el progreso, sería el que se esconde).
**Sin Spotify:** la unidad de `duration of current track`; que `set player position` se comporte igual en pausa; qué hace Spotify al llegar al final de una canción por un salto; el costo de los eventos; anuncios (su `current track`); qué hace Spotify al terminar una canción (el guion supone que `current track` cambia y `player position` vuelve a 0, y pregunta cada segundo hasta verlo).
**Sin teclear:** `/clear` y `Cierre` de verdad en Terminal.
**Decisiones que no son mías:** (1) el lugar libre dice "libre" en vez de esconderse; (2) ninguna acción de Claude escribe cuando la sesión "te necesita"; (3) aleatorio y repetir pasan a solo ícono en el panel Música (para que quepa el progreso); (4) el título y el ecualizador de la música salen de la barra principal y viven en el panel; (5) la separación de panel de 8 pt hasta que se mida.


## 9. Revisión de D2 (2026-10-24): qué se encontró y qué se corrigió

D publicó la revisión 2 en la raíz de `v2/` y se detuvo antes de revisarla; D2 la revisó de punta a punta. Cambios respecto a lo que dejó D (el `items-v2.json` de D, `1d30572f…`, se rehace con las herramientas de la raíz tal cual):

| # | Qué se encontró | Qué se hizo |
|---|---|---|
| 1 | Los scripts de `revisiones/rev-2/` buscaban `acciones.sh`, `sesion-claude.py` y `respaldos/` en su propia carpeta: se negaban ("no existe …/rev-2/acciones.sh") y, de aplicarse, habrían dejado el estado para regresar en una carpeta distinta de la que dejó la 1.1 | Los dos scripts usan siempre la raíz de `v2/` (`raiz`, la carpeta que llama el preset); funcionan igual desde la raíz o desde `revisiones/rev-N/` |
| 2 | Un corte brusco (`kill -9`) a mitad de la copia del preset en una **actualización** de la 1.1 a la 2 dejaba un preset truncado que `regresar-a-v1.sh` se negaba a arreglar (veía el "listo=items" de la aplicación anterior) | `en_curso` mira la última de las líneas "cambiando=items" y "listo=items" |
| 3 | El guion de progreso solo se enteraba de que la canción había terminado en la siguiente pregunta por reloj: hasta 4.8 s con la barra llena detenida | Pregunta enseguida cuando el reloj dice que terminó y cada segundo hasta verla (hasta 1.4 s). Cambia la huella: `1d30572f…` → `2a627758…` |
| 4 | Las vistas de estados de progreso estaban escritas a mano: "0:04" traía una celda llena que el guion no dibuja | Salen de los textos que devuelve el guion (con sus espacios finos) |
| 5 | El texto decía que se pregunta "enseguida si cambió la canción": un cambio hecho en la app de Spotify solo se ve al preguntar (hasta 5 s) | Corregido en 3.2 |
| 6 | Faltaba el costo de los Python en la cuenta de CPU (el muñequito y el guardián lanzan uno cada 5 y 10 s: 20.1 ms/s) y que la barra principal sigue corriendo con un panel abierto | Sección 6 reescrita |
| 7 | El ensayo de D se hizo con los scripts en la raíz, no donde están ahora | `ENSAYO.md` rehecho con la disposición real (raíz con la 1.1 y `revisiones/rev-2/`) |
| 8 | `sdef /Applications/Spotify.app` no corre en esta Mac: solo hay las herramientas de línea de comandos (`xcode-select: error: tool 'sdef' requires Xcode, but active developer directory '/Library/Developer/CommandLineTools' is a command line tools instance`) [NO ENCONTRADO] | Se leyó `Spotify.sdef` del paquete de la app (`/Applications/Spotify.app/Contents/Resources/Spotify.sdef`, solo lectura, sin abrir Spotify ni mandarle eventos): los nombres, tipos y números de línea de 3.1 coinciden |
| 9 | La carpeta no traía los guiones ni con qué repetir las pruebas | Se agregan `guiones/` (los 14 guiones tal como van dentro del preset) y `herramientas-rev2/` (los programas con que se comprobó; cada uno dice cómo se usa en su primera línea) |

Las plantillas de `../../herramientas/` (la raíz) no se tocaron: los cambios que les corresponden (la pregunta al terminar la canción, la raíz de `v2/` en los dos scripts y los textos de las vistas) están en `parches/herramientas.diff` (`cd herramientas && patch -p1 < ../revisiones/rev-2/parches/herramientas.diff`); sin ese parche, `armar_todo.sh` rehace la versión de D.