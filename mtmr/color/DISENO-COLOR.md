# Touch Bar a color: diseño técnico

Estado al 2026-10-24, con las correcciones de una revisión independiente (el council 3; sus reportes no vienen en este repo; resumen en la sección 10): `items-color.json` escrito y validado; nada instalado y MTMR no se tocó. Complementa a `../DISENO.md` (el preset instalado hoy)
y no lo reemplaza. Las citas son del código de MTMR v0.27 (`codeload.github.com/Toxblh/MTMR/tar.gz/refs/tags/v0.27`, bajado a una carpeta
vacía y borrado al terminar). `[SIN PROBAR]` es lo que solo se comprueba con MTMR corriendo.

## 1. Opciones de estilo que tiene MTMR 0.27

| Opción | Qué hace | Dónde |
|---|---|---|
| `background` | Fondo del botón: `#RGB`, `#RRGGBB` o `#AARRGGBB` (8 dígitos = alfa primero). Con color hay siempre bisel redondeado de ese color (`bezelColor`); `bordered` se ignora | `ItemsParsing.swift:688-690`, `SupportHelpers.swift:22-38`, `TouchBarController.swift:340-342`, `CustomButtonTouchBarItem.swift:74-78,107-111` |
| `bordered` | `false` quita el bisel (estilo `.inline`); solo cuenta sin `background`. En un botón de AppleScript MTMR lo fuerza a `false` | `ItemsParsing.swift:684-686`, `CustomButtonTouchBarItem.swift:68-72,112-115`, `AppleScriptTouchBarItem.swift:23-25` |
| `image` | PNG/JPG por `base64`, `filePath` o `inline`; se reduce a 24×24 pt y va a la izquierda del texto | `ItemsParsing.swift:677-679,707-743,791-793`, `SupportHelpers.swift:42-74`, `TouchBarController.swift:346-348` |
| `alternativeImages` | Solo en `appleScriptTitledButton`: el guion devuelve `{título, etiqueta}` y MTMR cambia el ícono a esa etiqueta | `ItemsParsing.swift:345`, `AppleScriptTouchBarItem.swift:62-70,79-90` |
| Letra | Siempre blanca, 15 pt, peso normal, `baselineOffset` 1: no hay opción de tamaño, peso ni color en botones estáticos ni de AppleScript | `CustomButtonTouchBarItem.swift:334-340` |
| Color por secuencias ANSI | Solo en `shellScriptTitledButton`: texto y fondo (el del primer carácter) salen de la salida. Solo los 16 colores: rojo, verde y amarillo puros y seis pasteles; no hay 256 colores ni RGB. El `background` del JSON se borra en el primer refresco | `ShellScriptTouchBarItem.swift:33-49`, `CBridge/AMR_ANSIEscapeHelper.m:56-83`, `AMR_ANSIEscapeHelper.h:61-111`, README:190 |
| `width` | Restricción de ancho; el texto que no cabe se corta (`CustomButtonCell` usa todo el rectángulo). No sirve con un guion que puede devolver vacío (choca con el ancho 0) | `ItemsParsing.swift:673-675`, `TouchBarController.swift:343-345,490-504`, `CustomButtonTouchBarItem.swift:195-197`, `AppleScriptTouchBarItem.swift:52` |
| Grupo (`▸`) | Es un `NSPopoverTouchBarItem`: solo toma `title` (etiqueta del botón). `background`, `bordered` e `image` se ignoran porque solo se aplican a `CustomButtonTouchBarItem` | `GroupBarItem.swift:10`, `TouchBarController.swift:337,340,346,349-352` |
| Tipos predefinidos | `escape`, `close`, `exitTouchbar`, `illuminationUp/Down` aceptan `background` y `title`; `close` fija su ancho (30) y su ícono, las teclas de brillo, volumen e iluminación fijan el suyo | `ItemsParsing.swift:57-125`, `TouchBarController.swift:95-117` |

Consecuencia para el diseño: el estado de un botón de AppleScript no puede cambiar su fondo (es estático) ni el de un botón de shell tener un color fino
(solo los 16 de ANSI). El estado va en el ícono animado y el color del fondo identifica al panel. Los tres `▸` no se pueden pintar: llevan 🟧 🟦 🟪.

## 2. Animación

- **GIF: no.** `Data.image` hace `NSImage(data:)?.resize(...)` y `resize` toma un solo `CGImage` (`ItemsParsing.swift:791-793`, `SupportHelpers.swift:67-70`);
  además un `NSButton` no anima imágenes. Se anima con cuadros: `appleScriptTitledButton` + `alternativeImages`.
- **(a) `refreshInterval` acepta decimales:** se lee como `Double` (`ItemsParsing.swift:344`) y se programa con `asyncAfter(deadline: .now() + interval)` (`AppleScriptTouchBarItem.swift:57`).
- **(b) Se compila una vez y se vuelve a ejecutar:** un `NSAppleScript` por botón, `compileAndReturnError` una sola vez (`AppleScriptTouchBarItem.swift:15-37`) y `executeAndReturnError`
  sobre el mismo objeto (`:74`). Las `property` del guion conservan su valor: comprobado con un arnés que repite la misma forma de programarlo (cola serie, `asyncAfter`);
  las ejecuciones cayeron en 2 hilos distintos y el contador siguió sin perder cuenta.
- **(c) Costo:** corre en proceso, sin `fork`: 13 a 240 µs de CPU por ejecución (muñequito 125 a 240, guardián 30 a 100, música 15 a 86; 400 ejecuciones por guion). Lo caro es lo que MTMR hace después de cada ejecución: si el guion devuelve una
  lista, `updateIcon` decodifica una imagen nueva y el botón se repinta (2.5 ms medidos en AppKit); si devuelve solo el texto y es igual al anterior, AppKit no repinta (0.015 ms).
  Por eso cada guion devuelve el ícono solo cuando cambia (`property puesto`).
- **Mecanismo:** `property cuadro` avanza en cada ejecución y `property espera` cuenta atrás; el `do shell script` (Python) solo corre cuando `espera` llega a 0:
  muñequito cada 10 ejecuciones (5 s), lugares cada 6 (3 s), guardián cada 10 (10 s), música (Spotify) cada 7 (3.5 s). La regla del diseño anterior, "nada más rápido que cada 3 s", sigue valiendo
  para lo que lanza procesos; el validador exige que el `do shell script` cuelgue de esa cuenta atrás y que intervalo × espera sea 3 s o más.
- **Cola compartida:** todos los guiones de AppleScript comparten una sola cola serie (`AppleScriptTouchBarItem.swift:96-97`): un `do shell script` de 80 ms retrasa por ese tiempo a los demás.
  Un guion nunca debe devolver una lista vacía (`Array(1...0)` rompe MTMR, `:80`); el validador lo revisa.
- **Costo total** (medido con arneses de AppKit y de AppleScript, fuera de MTMR y de la Touch Bar): el peor caso es el muñequito en "te necesita" o "error" (0.5 s por cuadro) con música sonando:
  4 cuadros por segundo × 2.5 ms = 1.0 % de un núcleo; con el muñequito trabajando (1 s por cuadro desde el council 3) son 3 cuadros por segundo = 0.75 %; en reposo, 0.25 %. Python sigue en 2.6 % (80 ms cada 5 s + 100 ms cada 10 s). `[SIN PROBAR]` el servidor de la Touch Bar y la CPU del propio MTMR.
- **Cadencia del muñequito** (council 3, DU-2): `trabajando` y `listo` avanzan un cuadro cada 2 ejecuciones del guion (1 s); `te necesita` y `error`, en cada ejecución (0.5 s), para que lo urgente se note más que lo que solo trabaja.
- **Cuadros:** 16 del muñequito (trabajando, te necesita, listo y error, 4 de cada uno, mismo personaje coral de `scripts/iconos/`), 4 del chip de memoria, 4 del ecualizador, pausa y play,
  luces, aleatorio y repetir (verde y gris), anterior, siguiente, ⏯, volumen y soles. 40 PNG de 48×48 en `iconos/`.

## 3. Música

Lo que dice `/Applications/Spotify.app/Contents/Resources/Spotify.sdef` (leído, sin abrir Spotify): comandos `next track`, `previous track`, `playpause`, `pause`, `play`, `play track`;
propiedades `player state` (stopped, playing, paused), `current track` (`artist`, `name`, `duration`...), `sound volume` (0 a 100, se puede escribir), `shuffling` y `repeating` (se pueden escribir).
`shuffling enabled` y `repeating enabled` comparten el mismo código de cuatro letras (`pReE`): no se usan. Nada pide la red. Los guiones preguntan con `with timeout of 2 seconds` (una app trabada
congelaría la cola) y solo si `application id "com.spotify.client" is running` (esa pregunta no manda eventos y no arranca Spotify). El título es "canción – artista" (council 3, DU-5; antes "artista – canción" y, quieto o en pausa, el texto se corta a 12 letras y solo se veía el artista) y corre un carácter por ejecución, con 4 ejecuciones quietas al empezar
cada canción y 5 espacios entre vueltas; ventana de 13 caracteres.

## 4. Permisos

Con la regla "si se puede, sin permisos", cada acción usa el camino que menos pide:

- Sin permisos: `open -a`, `pmset displaysleepnow` y `sleepnow` (MTMR mismo las usa en sus tipos `displaySleep` y `sleep`, `ItemsParsing.swift:207-225`), `networksetup -getairportpower en0` (se comprobó que no pide `sudo`),
  `pgrep`, `kill`, `caffeinate`, `lsappinfo`, `osascript` con `set volume` (no manda eventos a otra app) y `choose from list` o `display dialog` (diálogos del propio osascript).
  El brillo usa IOKit (`IODisplayGetFloatParameter` y `IODisplaySetFloatParameter` sobre `IODisplayConnect`): se leyó el brillo y se escribió el mismo valor, sin cambiar nada y sin permisos.
- Automatización (`-1743`): System Events (modo oscuro), Spotify, Terminal (`ir`).
- Accesibilidad (`-1719` o `1002`): `esc` y las teclas del sistema (`keyPress` publica con `CGEvent`, `KeyPress.swift:16-30`; brillo e iluminación de teclado, `IOHIDPostEvent`,
  `CBridge/TouchBarSupport.m:45,52`; README:34), y todo lo que usa `key code` por System Events: bloquear, emoji, Escritorio y las 8 capturas. MTMR la pide al arrancar (`AppDelegate.swift:25`).
- Archivos y carpetas: leer el Escritorio para abrir la última captura (`ls`); `open` de la carpeta no lo pide.

Por qué no `screencapture`: pide Grabación de pantalla. Por qué no el widget `dnd`, `darkMode`, `nightShift` ni `brightness`: sus temporizadores nunca se detienen (ver `../DISENO.md`, sección 3).

## 5. Un toque nunca queda mudo

Todas las acciones son `shellScript` de `/bin/sh acciones.sh <acción>`. Ese archivo corre el comando, y si falla avisa con
`osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Touch Bar"' -e 'end run' "$texto"` (el texto va como argumento, nunca dentro del guion).
Traduce `-1743` a "Falta el permiso de Automatización para MTMR…", `-1719` y `(1002)` a "…de Accesibilidad…" y "Operation not permitted" a "…de archivos…",
con la ruta Configuración del Sistema → Privacidad y seguridad. El muñequito, además, muestra "Ningún otro Claude te necesita ahorita." cuando `ir` responde eso.
Lo que MTMR ejecuta por su cuenta (`esc`, brillo y iluminación de teclado: `keyPress` y `hidKey`) no se puede envolver; con Accesibilidad faltante esos botones sí quedan mudos
(por eso el brillo de pantalla y el volumen se hicieron sin teclas). Para probar sin tocar nada: `TB_SIMULAR=1 sh acciones.sh <acción>` y `TB_FALLA='texto'`.

## 6. Gestos y toque largo (lo que podría sacar de la barra o cambiarla sin querer)

- Nada sale de la barra por gesto. Lo único que sale es el botón `exitTouchbar` (`TouchBarController.swift:95-103,244-247`), y ahora está en Control, Más, Salir.
- Dos dedos sobre la barra principal suben o bajan el volumen (más de 10 pt) y tres, el brillo (más de 15 pt): `BasicView.swift:33-41,59-82`, activos de fábrica (`AppSettings.swift:10-11`, `TouchBarController.swift:158`).
  No están en el preset sino en una preferencia de MTMR; `aplicar-color.sh --aplicar --sin-gestos` la apaga con `defaults write Toxblh.MTMR com.toxblh.mtmr.settings.multitouchGestures -bool false` y `regresar-color.sh` la restaura.
- Cuatro dedos solo avisan a los items `swipe` (`BasicView.swift:83-87`, `SwipeItem.swift:31-38`); el preset no trae ninguno.
- El toque largo solo existe si el botón tiene una acción `longTap` (`CustomButtonTouchBarItem.swift:29,285-332`); ninguno la tiene. Mantener presionado equivale a un toque al soltar.

## 7. Anchos y grupos anidados

Medidas con AppKit (texto a 15 pt): los botones con `width` valen exactamente eso; los `▸` se estiman con texto + 34 pt (un `NSButton` redondeado; `../DISENO.md` usaba texto + 20, que da unos 40 pt menos en total).
Barra principal 1031 pt, Control 1001, Más 1031, Música 692, Capturas 1032, Claudes 746 (de 1085; margen mínimo 53 pt; el validador exige 40). MTMR separa los botones 8 pt y los del centro 1 pt (`BasicView.swift:28-31`, `ScrollViewItem.swift:9`).
Control ▸ Más ▸ y Control ▸ Música ▸ son grupos dentro de un grupo: `GroupBarItem` crea sus botones con `TouchBarController.createItem`, que para `group` crea otro `GroupBarItem` (`GroupBarItem.swift:95-99`,
`TouchBarController.swift:307-308`), y `showPopover` vuelve a apuntar la misma barra a su propia lista (`GroupBarItem.swift:34-60`). Por lectura funciona igual que el primer nivel; `[SIN PROBAR]`.
La ✕ de un panel anidado recarga el preset y vuelve a la barra principal (`TouchBarController.swift:105-117`). Si no abrieran, se promueven a la barra principal o se usa el ícono de MTMR, Quit.

## 8. Lo que no se pudo con MTMR 0.27

- Animar con un GIF (se anima por cuadros).
- Pintar los tres `▸`; cambiar color, tamaño o peso de la letra; cambiar el fondo de un botón según su estado con colores finos.
- Un deslizador sin temporizadores: el brillo y el volumen son botones de paso (los widgets nativos dejan temporizadores vivos).
- Fijar el ancho de los `▸`.
- Envolver con avisos las acciones nativas de teclas (`esc`, iluminación del teclado).
- Apagar los gestos desde el preset (es una preferencia de la app).

## 9. Validación hecha (2026-10-24)

- `python3 -I -m json.tool items-color.json`: válido. Validador (`validar_color.py`: las reglas de `validar-mtmr.py` más las del color): 0 errores y 0 avisos; probado con 33 variantes rotas a propósito (también contra el preset corregido por el council 3) y las 33 se rechazan.
- 12 guiones de AppleScript distintos del JSON compilados con `osacompile` sin correrlos, y 38 guiones de `osascript` de `acciones.sh` y `forzar.sh` (22 por la simulación y 16 leídos del texto).
- Cada una de las 45 acciones corrió con `TB_SIMULAR=1`; los avisos de error probados con `-1743`, `-1719`, `1002`, "Operation not permitted" y un texto cualquiera.
  `caffeinate` se probó de verdad (enciende, apaga, no toca los `caffeinate -i -t 300` de Claude Code).
- Los guiones de AppleScript se repitieron con el arnés (títulos e íconos de cada estado; las `property` persisten); Python y `ram.py` se midieron de verdad.
- `aplicar-color.sh` y `regresar-color.sh`: en simulado contra la Mac real (revisan huellas y enseñan los pasos) y, el 2026-10-24 y con autorización, **con `--aplicar` en un HOME falso**: copias de los scripts con la comprobación de MTMR, `launchctl` y `defaults` neutralizados, sobre una carpeta que replicaba lo instalado con los mismos candados (`uchg`). `aplicar --aplicar` dejó el preset de color y el `ram.py` nuevo con su candado, el `ram.py` viejo respaldado y el manifiesto de 11 huellas pasó `shasum -c`; `regresar --aplicar` dejó huellas, permisos y candados idénticos a los de antes y `shasum -c` dio OK en las 8 líneas. Con un corte brusco (`kill -9`) en cada uno de 14 puntos del proceso, incluido a mitad del `cp` del preset y del `ram.py`, y en 180 cortes al azar, `regresar --aplicar` dejó todo como estaba. El ensayo encontró un defecto (un corte a mitad de una copia dejaba el archivo truncado y `regresar` se negaba a pisarlo) y se corrigió con las marcas `cambiando=` y `listo=`. Nada de esto tocó la Mac real.
- Sin comprobar: todo lo que solo se ve con MTMR corriendo (secciones 2, 5 y 7), el permiso de escritura de `networksetup -setairportpower`, F11 como Mostrar escritorio, y `ram.py liberar` de verdad (su diálogo, el cierre de una app y el reinicio solo se probaron en simulado y con dobles).

## 10. Correcciones del council 3 (2026-10-24)

Los reportes no vienen en este repo. Lo que cambió en esta carpeta:

- CA-2, CA-3, AD-2: `aplicar-color.sh` también instala el `ram.py` nuevo (en este repo `../../scripts/ram.py` ya es el nuevo y no se copia nada; con su huella fijada): guarda el viejo en `respaldos/`, quita el candado, copia, solo lectura y candado,
  y lo registra en `instalado.sha256`. El estado para regresar (`respaldos/ULTIMO-APLICADO.txt`) se escribe justo después de las copias y se completa antes de cada candado, de modo que `regresar-color.sh`
  puede deshacer aunque `aplicar-color.sh` se detenga a la mitad. El reemplazo del preset y el del `ram.py` se marcan con `cambiando=` antes y `listo=` después: un corte a medio copiar
  (lo encontró el ensayo con `--aplicar` en un HOME falso) deja un archivo truncado, y con esas marcas `regresar-color.sh` sabe que no es obra del dueño y lo repone desde su copia. Mientras haya
  una aplicación sin regresar, `aplicar-color.sh` se niega a empezar otra (la copia "de antes" sería la de un preset a medio poner). `regresar-color.sh` regresa también el `ram.py` viejo, recalcula las huellas y comprueba `shasum -c`.
- DU-1: el guardián dice "Liberar" en ámbar y en rojo (el chip ya dice la gravedad). DU-2: el muñequito trabajando cambia de cuadro cada 1 s. DU-3: en Más, "Apagar pantalla"; para que el panel quepa
  (con ese nombre y 28 pt de relleno medía 1079 pt, margen 6) el relleno de sus botones baja a 22 pt y mide 1031 pt. DU-4: "📋 Área" en Capturas. DU-5: la música dice "canción – artista".
- Los otros hallazgos del council (CA-1, CA-4, MV-1, AD-1) viven fuera de esta carpeta: `scripts/ram.py`, `instalador/desinstalar.sh` e `instalador/siempre/`.
