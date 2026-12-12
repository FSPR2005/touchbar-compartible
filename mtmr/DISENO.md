# Touch Bar con MTMR 0.27: diseño del preset

Estado al 2026-10-24: `items.json` escrito, corregido con el council 2 (el panel Control ya no tiene temporizadores:
secciones 3 y 5) y validado. No se instaló nada ni se corrió MTMR; lo marcado `[SIN PROBAR]` solo se comprueba con
MTMR corriendo. Piezas propias que usa: `~/touchbar/scripts/claude-barra.py`, `ram.py` e
`iconos/*.png`.

## 1. Cómo se ve

Barra principal, 1085 pt de ancho; se gastan unos 1010 (MTMR deja 8 pt entre botones). Los números de abajo son los
anchos en pt, medidos con AppKit (NSButton, fuente de 15 pt).

```
┌─────┬──────────────┬───────────┬─────────────┬───────────┬────────────┬────┬────────┬──────────────────┬────┬───────┐
│ esc │ (m) ✻3 💤1   │ Claudes ▸ │ 🟢          │ Control ▸ │ Capturas ▸ │ 😀 │ Forzar │ ♪ Artista – Tít… │ ⏭  │ Salir │
└─────┴──────────────┴───────────┴─────────────┴───────────┴────────────┴────┴────────┴──────────────────┴────┴───────┘
  56        132           87           130           82          94        44     66           150           40     56
 └─────────────────── izquierda (747) ───────────────────────────────────────┘ └── centro (191) ──┘ └ derecha ┘
```

`(m)` es el muñequito: cambia con el estado más urgente de las sesiones (te necesita, error, trabajando, listo).
Leyenda del texto: `✻` trabajando · `✋` te necesita · `⚠️` error · `💤` listo. Con `🟢` la memoria va normal; al
correrlo hoy (2026-10-23) `ram.py` marcaba `🔴 swap 12 MB/s · Chrome ×16 1.1 GB`: el botón corta tras el ritmo de swap y el
resto sale al tocar.

Los tres `▸` abren un panel que reemplaza la barra entera. Cada panel trae `esc` y `✕`, y la `✕` es la única salida:
el panel no se cierra solo (por lectura del código: `GroupBarItem.swift:34-60` solo sabe abrirlo, y `✕` recarga el
preset, `TouchBarController.swift:105-117`).

```
Claudes ▸   [esc][✕][(m) 💤 biblioteca·0][(m) ✻ biblioteca·2][(m) 💤 biblioteca·3][(m) ✻ biblioteca·5]
            un botón por sesión viva (con salidas reales de hoy); el lugar vacío se esconde
Control ▸   [esc][✕][brillo −][brillo +][🔊][────── volumen ──────][🌓 Modo oscuro][🔕 No molestar][🔔 Avisos][🔒 Bloquear]
Capturas ▸  [esc][✕][Área → portapapeles][Área → archivo][Ventana][Pantalla][Grabar]
            (anchos de cada panel: 786 / 872 / 637 pt)
```

Gestos sobre la barra principal (vienen activos en MTMR, `AppSettings.swift:10-11`): dos dedos deslizando = volumen,
tres dedos = brillo.

## 2. Qué hace cada botón

| Botón | Al tocarlo | Cómo |
|---|---|---|
| esc | Esc (siempre a la vista, también en cada panel) | `keyPress 53`; pide Accesibilidad |
| Resumen `(m) ✻3 💤1` | salta a la sesión que más te necesita | `/bin/sh -c /usr/local/bin/ir`; el texto sale de `claude-barra.py resumen` cada 5 s; sin sesiones muestra "–" y el muñequito dormido |
| Claudes ▸ | abre el panel de sesiones | cada lugar: `claude-barra.py slot N` cada 3 s; tocar = `claude-barra.py ir N` |
| Guardián `🟢` | `ram.py detalle` (notificación con nivel, swap y las 3 apps que más pesan) | `ram.py` cada 10 s; 130 pt fijos porque en rojo el texto llega a 285 pt y se corta |
| Control ▸ | abre el panel | brillo: botones `brightnessDown` y `brightnessUp`, un toque = un paso de las teclas de brillo (`hidKey`) `[SIN PROBAR]`; volumen: el deslizador `volume` de MTMR, y `🔊` silencia (`hidKey 7`); `🌓 Modo oscuro` alterna el modo oscuro con `osascript` y System Events, con la misma orden que usa el widget nativo (`DarkModeBarItem.swift:37,49-50`) pero sin mostrar el estado; `🔒` = Ctrl+Cmd+Q; sin Night Shift. `🔕 No molestar` y `🔔 Avisos` no hacen nada mientras no existan los dos atajos de Atajos.app (sección 5) |
| Capturas ▸ | abre el panel | atajos del sistema por System Events: `Área → portapapeles` Ctrl+Mayús+Cmd+4, `Área → archivo` Mayús+Cmd+4, `Ventana` Mayús+Cmd+4 y Espacio (0.5 s después), `Pantalla` Mayús+Cmd+3, `Grabar` Mayús+Cmd+5 (la barra de captura y grabación) |
| 😀 | Emoji y símbolos | Ctrl+Cmd+Espacio |
| Forzar | ventana de "Forzar salida" | Opción+Cmd+Esc |
| ♪ Artista – Tít… | reproducir / pausar Spotify | solo habla con Spotify y solo si ya está abierto; muestra `♪` si toca, `⏸` si está en pausa; cada 5 s; recorta a 16 letras |
| ⏭ | siguiente canción de Spotify | `osascript` solo si Spotify está abierto |
| Salir | regresa a la Touch Bar de Apple | `exitTouchbar`; MTMR deja su ícono en la Control Strip para volver |

Contrato con `claude-barra.py` (el preset depende de este formato, que es el del README de `scripts/`; si cambia,
hay que tocar los 5 AppleScript del archivo): `slot N` imprime una línea que EMPIEZA con `✻`, `✋`, `⚠️` o `💤`, o
nada si no hay sesión; `resumen` imprime conteos que CONTIENEN esos signos, o nada. Si dos sesiones comparten
carpeta, el texto lleva el número de su terminal (`biblioteca·2`). El orden de los lugares es por tty (función
`orden()` de `claude-barra.py`, versión de las 23:43), el mismo para `slot N` y `ir N`: comprobado con `IR_SIMULAR=1`
(lugares 1 a 4 = ttys000, 002, 003 y 005, y cada `ir N` cae en la tty de su lugar). Si una sesión se cierra, las de
abajo se recorren un número: un toque dentro de los 3 s siguientes al cierre puede caer en la vecina.

## 3. Costo de CPU

Medido con `/usr/bin/time` (usuario + sistema), 30 corridas por comando, dos pasadas, sobre las versiones de las 23:43
(`claude-barra.py`) y 23:38 (`ram.py`) y con la caché de Python ya caliente. Mismas banderas del preset, pero con la
carpeta de caché en el scratchpad para no escribir en `~/Library`. Mac con carga 2.46 / 6.76 / 7.69; `pmset -g therm`
marcaba `CPU_Speed_Limit 100` (sin recorte) a las 23:46. Cada corrida pasa por el mismo envoltorio que usa MTMR
(`bash -c` en los botones de shell, `sh -c` en `do shell script`).

| Pieza | Cuándo corre | Corridas por minuto | CPU por corrida | CPU por minuto |
|---|---|---|---|---|
| resumen | siempre | 12 (cada 5 s) | 0.064 a 0.067 s | 0.79 s |
| ram.py | siempre | 6 (cada 10 s) | 0.08 s (verde, o aviso y rojo con la lista de apps en caché); la corrida que vuelve a pedir `ps` (1 de cada 3: la lista dura 30 s) ronda 0.15 s (estimado: `ram.py top`, que solo hace el `ps`, mide 0.135 s) | 0.48 s en verde; 0.62 s en aviso o rojo |
| Música (AppleScript dentro de MTMR) | siempre | 12 (cada 5 s) | no se mide con `/usr/bin/time`: no lanza proceso. Cota: 0.050 s (un `osascript` completo) | hasta 0.60 s; SUPUESTO: unos 0.1 s |
| **Barra principal sola** | | | | **1.4 a 2.0 s = 2.3 % a 3.4 % de un núcleo** |
| Panel Claudes abierto | mientras esté abierto | 80 (4 lugares cada 3 s) | 0.063 a 0.069 s | +5.3 s = +8.8 % de un núcleo |
| Panel Control abierto | mientras esté abierto | ninguna: ya no hay temporizadores (todo son botones; el volumen escucha cambios del sistema, no consulta) | no aplica | 0 por lectura del código de v0.27; no medido |
| Panel Capturas abierto | | ninguna | | 0 |
| Referencia: el diseño anterior (4 muñequitos a 1 s + ram a 5 s) | siempre | 240 + 12 | 0.066 y 0.08 s | 16.8 s = 28 % de un núcleo |

Cuentas: 12 × 0.066 = 0.79 · 6 × 0.08 = 0.48 · 6 × (0.08 + 0.08 + 0.15) / 3 = 0.62 · 12 × 0.050 = 0.60 ·
suma baja 0.79 + 0.48 + 0.12 = 1.39 s (2.3 %) · suma alta 0.79 + 0.62 + 0.60 = 2.01 s (3.4 %) · panel 80 × 0.066 = 5.3 s (8.8 %)
· antes 240 × 0.066 + 12 × 0.08 = 16.8 s (28 %). Los porcentajes son segundos por minuto entre 60. No incluye el
CPU del propio MTMR (`[SIN PROBAR]`). Para repetir una medida: `/usr/bin/time -p /bin/sh -c 'i=0; while [ $i -lt 30 ]; do <comando> >/dev/null 2>&1; i=$((i+1)); done'`
y dividir usuario + sistema entre 30.

Cambio del 2026-10-24 (council 2, hallazgos MV-1 y AD-1). El panel Control tenía tres widgets cuyo temporizador MTMR 0.27
nunca detiene: `nightShift` cada 1 s (`NightShiftBarItem.swift:36`), `darkMode` cada 3 s (`DarkModeBarItem.swift:16`) y el
deslizador `brightness` cada 3 s (`BrightnessViewController.swift:25-26`). En todo el código de v0.27 no hay un solo
`invalidate()` para ellos, y cada apertura del panel crea objetos nuevos (`GroupBarItem.swift:34-42`): se acumulaban hasta
cerrar MTMR. El council los midió con el diseño anterior: 0.14 a 0.22 ms de CPU por segundo por cada apertura, o sea 100
aperturas × 0.14 = 14 ms/s = 1.4 % de un núcleo y 100 × 0.22 = 22 ms/s = 2.2 %, sin bajar hasta cerrar MTMR (medición del
council, no repetida aquí). Ahora el panel no tiene ningún widget con temporizador (sección 4, punto 2).

## 4. Los ajustes del consejo, uno por uno

1. Python: toda llamada es `/usr/bin/python3 -I -S -X pycache_prefix=~/Library/Caches/com.apple.python <ruta absoluta>`. El validador de la sesión lo revisa en cada comando y acción.
2. Nada va más rápido que cada 3 s: resumen 5, guardián 10, música 5, lugares 3. Ya no hay excepción: el council 2 marcó los temporizadores que MTMR 0.27 deja vivos en el panel Control (MV-1 y AD-1), y se quitaron `nightShift` (1 s fijo, `NightShiftBarItem.swift:36`), `darkMode` (3 s fijo, `DarkModeBarItem.swift:16`) y el deslizador `brightness` (3 s, `BrightnessViewController.swift:25-26`). Night Shift quedó fuera de la barra; el brillo son dos botones y el modo oscuro, un botón de `osascript` (sección 5).
3. Un solo botón de resumen en la barra principal y los 4 lugares dentro del panel Claudes: los 4 scripts de lugar solo existen mientras el panel está abierto (`GroupBarItem.swift:34-42` crea los botones al abrir; `✕` recarga el preset y los suelta, `TouchBarController.swift:105-117`; que dejen de correr al cerrar es SUPUESTO por lectura: sus bucles usan `[weak self]`, `ShellScriptTouchBarItem.swift:53`, `AppleScriptTouchBarItem.swift:57`).
4. Ningún botón usa `top`.
5. Salto por lugar con orden estable por tty: ver arriba. El toque del resumen no usa número: `ir` elige la que más te necesita.

## 5. Lo que no se pudo con MTMR 0.27, y qué se hizo

- **No molestar.** El widget `dnd` escribe `doNotDisturb` en `com.apple.notificationcenterui` y reinicia el Centro de notificaciones (`DnDBarItem.swift:40-77`); desde macOS 12 eso ya no controla Concentración [SIN PROBAR en esta Mac]. Alternativa: dos botones que corren `/usr/bin/shortcuts run "No molestar"` y `/usr/bin/shortcuts run "Avisos"`. **Falta que él cree esos dos atajos** en Atajos.app, cada uno con la acción "Set Focus" (la de Concentración): uno que active No molestar hasta que se apague y otro que lo desactive. Un solo botón alternante exigiría lógica dentro del atajo y no encontré confirmación de que "Obtener concentración actual" exista en la versión de Mac. Sin esos dos atajos, los botones "No molestar" y "Avisos" no hacen nada: el comando falla sin tumbar MTMR. Hoy es así: `shortcuts list` devuelve 0 atajos (comprobado el 2026-10-24). Los dos botones siguen en el panel Control hasta que el dueño decida si crea los atajos o los quita (decisión suya, pendiente).
- **Brillo, modo oscuro y Night Shift (cambio del 2026-10-24).** Los widgets nativos `brightness`, `darkMode` y `nightShift` crean temporizadores que MTMR 0.27 nunca detiene (sección 3), así que el panel Control ya no los usa. Brillo: `brightnessDown` y `brightnessUp` (`ItemsParsing.swift:77-101`) son un `staticButton` sin título, con su ícono y una acción `hidKey` de la tecla de brillo; no tienen temporizador, MTMR los trae en su propio preset (`defaultPreset.json:12-13`) y piden Accesibilidad como las demás teclas del sistema (README de MTMR, línea 34). Se pierde el deslizador: cada toque mueve un paso; el rótulo `🔆`, que solo acompañaba al deslizador, se quitó porque los dos botones ya traen su ícono. Modo oscuro: un `staticButton` ("🌓 Modo oscuro") que corre `osascript` con `tell application "System Events" to tell appearance preferences to set dark mode to not dark mode`; no muestra el estado actual. Night Shift: se quitó, no hay botón.
- **Música con el widget nativo.** Por lo que dice el código sí funciona con Spotify [SIN PROBAR], pero no se usó: si Music.app está abierta le gana a Spotify, si Spotify está cerrado recorre todas las pestañas de Chrome y Safari por Apple Events (`MusicBarItem.swift:222-274`), lo hace en el hilo principal (`MusicBarItem.swift:209-216`) y mueve el texto cada 0.25 s salvo que `disableMarquee` sea true (`MusicBarItem.swift:286-291`). Se sustituyó por un botón propio que solo habla con Spotify.
- **Teclas con modificadores.** `keyPress` manda una sola tecla sin Cmd/Opción/Ctrl (`KeyPress.swift:16-30`, `ItemsParsing.swift:505-507`). Por eso emoji, forzar salida, bloquear y las capturas van por `osascript` y System Events.
- **Capturas con `screencapture`.** Se descartó: lo normal es que pida a MTMR el permiso de Grabación de pantalla [SIN PROBAR]. Con los atajos del sistema basta la Accesibilidad que MTMR ya necesita. `man screencapture` ofrece `-c` portapapeles, `-i` interactivo, `-W` ventana, `-U` barra de herramientas, `-J video` si más adelante se prefiere.
- **Muñequito animado a 1 s.** El consejo lo prohíbe. MTMR solo cambia el ícono desde un botón de AppleScript (`alternativeImages`, `AppleScriptTouchBarItem.swift:62-90`), así que el muñequito cambia de ícono cada 5 s (en el panel, cada 3 s) y en "trabajando" alterna sus dos cuadros. El preset sí cambia el ícono según el estado: un `appleScriptTitledButton` devuelve dos textos, el título y el nombre del estado, y `alternativeImages` cambia el ícono con ese nombre. Usa los muñequitos sin barrita (`<estado>.png`); las variantes `-empresa` y `-personal`, con la barrita azul o morada, solo las usa el modo `--json` de `claude-barra.py`, porque el texto de `slot N` no dice el ámbito. Es lo que dice el README de `scripts/`. Lo que el preset no hace es pintar el fondo (punto siguiente).
- **Fondo de color por estado.** `claude-barra.py` dice que MTMR no puede pintar el fondo; sí puede en un botón de shell con secuencias ANSI (`ShellScriptTouchBarItem.swift:33-49`), pero un botón de AppleScript, el único que cambia de ícono, no. Si se prefiere un botón rojo cuando alguien te necesita en lugar del ícono, bastaría un modo `--ansi` en `claude-barra.py`.
- **Mantener presionado.** No se usa en ningún botón: al soltar, `MultiClickGestureRecognizer` ejecuta además el toque simple (`CustomButtonTouchBarItem.swift:247-257`) y no pude probar si el largo lo cancela. Si algún día se quiere, se prueba con un botón de prueba.
- **Actualizaciones de MTMR.** El preset no las puede apagar: la app consulta `https://mtmr.app/appcast.xml` al abrir (`AppDelegate.swift:21-23`, `Info.plist:61-62`). Las apaga `instalar.sh` desde las preferencias de MTMR (`SUFeedURL` apuntando a la propia Mac; AUDITORIA.md, sección 5.1). La copia de MTMR.app no se edita: cambiarla rompería la firma que `instalar.sh` verifica por CDHash.

## 6. Quedó fuera

- Spotlight (`🔍`, 44 pt): cabría (quedarían 23 pt de margen), pero ⌘Espacio ya está en el teclado (el atajo 64 del sistema está activo con ⌘Espacio) y el margen de la barra importa más. Para agregarlo: un `staticButton` con `"title": "🔍"`, `"width": 44` y la acción `osascript -e 'tell application "System Events" to key code 49 using {command down}'`.
- Clima, divisas y Yandex piden datos por la red (`WeatherBarItem.swift:78-80`, `CurrencyBarItem.swift:105-107`, `YandexWeatherBarItem.swift:22`); clima y Yandex además usan la ubicación (`CLLocationManager`, `WeatherBarItem.swift:66-69`, `YandexWeatherBarItem.swift:49-52`). `upnext` no usa la red, pero lee el Calendario (`UpNextScrubberTouchBarItem.swift:217-226`, pide permiso) y no se pidió.
- Reloj, batería, dock, red, pomodoro, teclado iluminado: no los pidió.

## 7. Evidencia del código de MTMR v0.27 (archivo:línea)

- Un JSON roto o un tipo mal puesto en los parámetros generales tumba a MTMR: `ItemsParsing.swift:6` (`try!`), `:33` y `:35` (`try`). El README se equivoca con `"bordered": "false"` (`README.md:450`); el código pide un booleano (`ItemsParsing.swift:684`).
- Un campo mal puesto dentro del tipo del botón lo convierte en "unknown" sin avisar: `ItemsParsing.swift:37-43`.
- Comentarios: `SupportHelpers.swift:17-20` borra ` //...` y `/*...*/`; el archivo no contiene ninguno (el validador lo comprueba).
- Imágenes: se reducen a 24×24 pt (`ItemsParsing.swift:791-793`, `SupportHelpers.swift:42-74`).
- Acciones: `shellScript` lanza `Process` sin shell y con la ruta tal cual (`TouchBarController.swift:379-385`); si el ejecutable faltara, `launch()` lanza una excepción y MTMR se cae, por eso `ir` va por `/bin/sh -c`. Las de AppleScript corren en una cola en serie compartida (`TouchBarController.swift:371`, `AppleScriptTouchBarItem.swift:57`).
- Botones de shell: `/bin/bash -c` y se matan a los `refreshInterval` segundos (`ShellScriptTouchBarItem.swift:60,67-68`); salida vacía los esconde (`:49`).
- Botones de AppleScript: siempre sin borde (`AppleScriptTouchBarItem.swift:24`); lista de dos textos = título e ícono (`:79-90`); salida vacía los esconde (`:52`), por eso los lugares, que pueden quedar vacíos, no llevan `width`; el resumen sí, porque nunca queda vacío.
- Botones de brillo y modo oscuro (v0.27). `brightnessDown` y `brightnessUp` son un `staticButton` sin título, con el ícono del propio tipo (que pisa cualquier `image` del JSON) y una acción `hidKey` (`NX_KEYTYPE_BRIGHTNESS_DOWN` y `_UP`, `ItemsParsing.swift:77-101`); aceptan los parámetros generales `width`, `align` y `bordered` (`ItemsParsing.swift:657-698`) y MTMR los usa así en su preset (`defaultPreset.json:12-13`). `staticButton` pide `title` (`ItemsParsing.swift:353-355`) y acepta `actions`; la acción `shellScript` pide `executablePath` y acepta `shellArguments` (`ItemsParsing.swift:513-516`). Un `width` del JSON es una restricción de ancho de la vista (`TouchBarController.swift:490-498`): sirve en los botones que no fijan el suyo, como estos (de ahí 34 pt, igual que `🔊`, y 136 pt en `🌓 Modo oscuro`, que AppKit mide en 135.0).
- Temporizadores y oyentes del panel Control. Los de `nightShift` (1 s), `darkMode` (3 s) y `brightness` (3 s aquí, 0.5 s por omisión: `ItemsParsing.swift:374-376`) nunca se invalidan: en todo el código solo hay `invalidate()` en el toque largo, en las actividades de clima y divisas y en la música. `Timer.scheduledTimer` con `target` retiene su objeto, y cada apertura del panel crea uno nuevo (`GroupBarItem.swift:34-42`; `✕` recarga el preset, `TouchBarController.swift:105-117`, pero no los suelta). Por eso se quitaron. Volumen: sin temporizador, pero `VolumeViewController.swift:18` registra un oyente de CoreAudio que ningún código quita (v0.27 no tiene `AudioObjectRemovePropertyListener`): queda un oyente vivo por cada apertura del panel, y al cambiar el volumen cada uno lo vuelve a leer en el hilo principal. Es pequeño y no corre con el volumen quieto `[SIN MEDIR]`. Si el dueño no lo quiere, `volumeDown` y `volumeUp` (`ItemsParsing.swift:129-153`) son botones sin oyente: decisión suya, pendiente.
- Distribución: izquierda + zona central que se desplaza + derecha (`TouchBarController.swift:128-161`), separación de 8 pt (`BasicView.swift:29`) y de 1 pt en el centro (`ScrollViewItem.swift:9`).
- Primer arranque: si no existe `items.json`, MTMR copia su preset (`TouchBarController.swift:177-181`), que trae el clima con una llave de API ajena (`MTMR/defaultPreset.json:71-77`).
- El archivo se vigila y se recarga al guardar (`AppDelegate.swift:157-176`): un guardado a medias o roto puede tumbarlo.

## 8. Validación

Hecho:
- `python3 -I -m json.tool items.json`: válido (vuelto a correr el 2026-10-24 con el preset corregido).
- Validador propio que repite las reglas de `ItemsParsing.swift` (vive en el scratchpad de la sesión; no se entrega): con el preset del 2026-10-24, 0 errores y 0 avisos, barra principal 1010 pt y paneles 786 / 872 / 637 pt; el validador se probó antes con 17 versiones rotas a propósito y las 17 se rechazan.
- 17 AppleScript compilados con `osacompile` sin correrlos (incluye el de Spotify, el del modo oscuro y todos los de teclas). El del modo oscuro se compiló además por separado, con un control negativo: el mismo texto con una palabra rota sí falla.
- Los AppleScript de resumen y de lugar, corridos con salidas simuladas: 9 casos del resumen, 6 del lugar y el caso de falla; prioridad te necesita > error > trabajando > listo. `contains` no encuentra `⚠` si lo sigue el selector de color U+FE0F: se buscan las dos formas.
- `slot N` contra `ir N` con `IR_SIMULAR=1`, y `ir` sin número también simulado.
- Los atajos de captura no tienen cambios en esta Mac: las claves 28-31 y 184 no aparecen en `com.apple.symbolichotkeys`, que es lo que pasa con los valores de fábrica [SUPUESTO]; el 64 (Spotlight) está activo con ⌘Espacio.

Sin comprobar:
- Todo lo que solo se ve con MTMR corriendo: anchos y cortes de texto reales, qué permisos pide y a nombre de quién, el cierre de los paneles, el CPU del propio MTMR. Una búsqueda del 2026-10-23 no encontró reportes de MTMR 0.27 en macOS 15 ni a favor ni en contra.
- Las teclas por System Events, el botón de Spotify y el del modo oscuro solo se compilaron: correrlos habría pulsado teclas, hablado con su Spotify y cambiado la apariencia de su Mac.
- Brillo (botones `hidKey`), volumen y modo oscuro (`osascript`) en 15.8.1: salen de leer el código.
- `ram.py detalle` muestra una notificación con `display notification`: si las notificaciones del Editor de Scripts no están permitidas, el aviso puede no verse (hallazgo MV-4 del council 2; por eso el paso 3 de la sección 9 pide permitirlas). No se probó.

## 9. Para instalar (cuando él diga "va")

Este es el único guion de instalación; lo demás de este archivo es diseño. Es lo mismo que hace `instalar.sh`: copia la
app a /Applications y la revisa por firma, Team ID y CDHash, apaga las búsquedas de actualizaciones, deja el preset en su
lugar antes del primer arranque (si no existiera `items.json`, MTMR copiaría su preset, el del clima), pone candado al
preset y a los archivos de `scripts/` que usa, y guarda las huellas. No abre MTMR. La copia de MTMR.app no se edita
nunca: la firma que `instalar.sh` verifica por CDHash se rompería.

0. Poner Bloq Mayús como Escape: Configuración del Sistema → Teclado → Funciones rápidas de teclado… → Teclas
   modificadoras. Es el respaldo si la Esc de MTMR no responde (esta Mac no tiene Esc física).
1. `sh ~/touchbar/instalador/instalar.sh --aplicar` (sin `--aplicar` solo simula).
2. Abrir MTMR solo desde el Finder o Spotlight, o con `open -a MTMR` (desde una terminal, solo si
   `env | grep -E '^(DYLD_|BASH_ENV=|ENV=)'` no imprime nada; nunca el binario directo), y darle Accesibilidad. Si la
   Esc no responde, cerrar y reabrir MTMR.
3. Aceptar los avisos de Automatización para Terminal, System Events y Spotify, y permitir las notificaciones del Editor
   de Scripts (las usa el guardián de memoria).
4. Nota: la ✕ es la única salida de un panel; si la barra se congela: ícono de MTMR → Quit.

Después: la revisión con la app corriendo está en AUDITORIA.md, sección 8 (incluye medir la memoria de MTMR a la 1 h y a
las 4 h). El respaldo de los ajustes de la Touch Bar de Apple se hace antes de instalar (LEEME.md de la raíz). Si
la barra se congela seguido, se puede apagar "Volume/Brightness gestures" en el menú de MTMR (hay reportes viejos de que
esos gestos la bloquean).
