# Touch Bar a color: lista para aprobar (2026-10-24, con las correcciones del council 3)

Nada de esto está aplicado: la barra instalada sigue igual y MTMR no se tocó. Esta carpeta es la propuesta completa, con su
vista previa y los dos scripts para ponerla y quitarla (ponerla también instala el `ram.py` nuevo del guardián, y quitarla regresa el viejo). El diseño técnico, con la lectura del código de MTMR v0.27
(archivo:línea), las mediciones y lo que no se pudo, está en `DISENO-COLOR.md`.

Huellas de lo que se revisó (las comprueba `aplicar-color.sh`, al principio del archivo, y se niega si algo no coincide):

| Archivo | SHA-256 |
|---|---|
| `items-color.json` | `20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17` |
| `acciones.sh` | `6f8d159ebb10ab269fc06023c8022897e418a820361ed81ba73567c6cd27d32d` |
| `forzar.sh` | `31e91542987c93eae933fdbc72ba129f1d84c4e16676fe063f7eab5b89c01c4c` |
| `brillo.py` | `3fb1ace31d2b9a874abb04d1da9dca0858b87b52e65b6bcefc523e7dea78daf4` |
| `../../scripts/ram.py` (en este repo ya es el nuevo, con "liberar") | `ea3601a928c199b6fad79ac6a58905edbd57fdd7ba4378dbe05bbdf7d2c7b9ad` |

## Qué cambió y por qué

| Antes | Ahora | Por qué |
|---|---|---|
| Todo gris | Cada botón con su fondo; un color por panel (naranja Claudes, azul Control, morado Capturas, verde música, rojo Forzar) | MTMR 0.27 sí deja poner `background` a cada botón; el texto sigue blanco y todo pasa de 4.5:1 de contraste |
| Muñequito con 2 cuadros, cambiaba cada 5 s | Muñequito animado: 4 cuadros por estado; trabajando y listo cambian de cuadro cada 1 s, y te necesita y error cada 0.5 s | Un GIF no se puede (MTMR toma solo el primer cuadro); se cambia de ícono con `alternativeImages` |
| Guardián: un botón gris con 🟢 | Chip verde, ámbar o rojo (parpadea); dice "RAM OK" y, en ámbar y rojo, "Liberar" (tocarlo abre el diálogo para liberar memoria) | Era el "botón gris": ahora siempre dice algo, y el chip ya dice la gravedad |
| Música: `♪` y el título cortado; ⏭ suelto | ⏮ ⏯ ⏭ y un botón con barras de ecualizador y "canción – artista" que se desplaza; en pausa, quieto; sin Spotify dice "Spotify" | Pedido del dueño |
| Sin panel de música | Control ▸ Música ▸: anterior, pausa, siguiente, aleatorio, repetir, volumen de Spotify, abrir | Nada usa la red: todo es AppleScript local de Spotify |
| Control corto | Control con más funciones y, dentro, Más ▸ (Mission Control, Launchpad, Escritorio, Protector, Apagar pantalla, Dormir, Emoji, Salir) | Pedido del dueño |
| Capturas: 5 botones | 11: área, ventana y pantalla (a archivo y al portapapeles; el de área al portapapeles dice "📋 Área"), grabar, Touch Bar, carpeta, última, medidor de color | Pedido del dueño |
| Salir en la barra principal | Salir al final de Más (Control, Más, Salir: 3 toques) | Salía con un toque |
| 😀 en la barra principal | 😀 en Más | Hizo falta el lugar para ⏮ ⏯ ⏭ |
| Forzar: mandaba Opción+Cmd+Esc (pide Accesibilidad) | Forzar: lista de apps abiertas, confirmas, cierra con `kill` | No pide permisos |
| Varios botones mudos | Si un toque falla, sale una notificación; si es de permisos, dice cuál falta y dónde darlo | Ayer MTMR no tenía Accesibilidad |

Los tres botones `▸` de la barra principal (Claudes, Control, Capturas) siguen grises: son un `NSPopoverTouchBarItem` y MTMR no les deja
color ni ícono (`TouchBarController.swift:337-348` solo pinta botones propios). Por eso llevan un cuadro de color en el texto
(🟧 🟦 🟪) que repite el color de su panel.

## Vista previa

| Archivo | Qué es |
|---|---|
| `vista-principal.png` | Barra principal (1031 de 1085 pt) |
| `vista-claudes.png`, `vista-control.png`, `vista-control-mas.png`, `vista-control-musica.png`, `vista-capturas.png` | Cada panel |
| `vista-actual.png` | La barra instalada hoy, para comparar |
| `vista-animacion.png` | Los 4 cuadros de cada estado (muñequito, guardián y música) |
| `vista-ecualizador.png`, `vista-marquesina.png` | Los cuadros del ecualizador y el botón de música con el título que se desplaza |
| `vista-animacion.gif`, `vista-animacion.html` | La barra moviéndose (el HTML se abre en el navegador y repite lo que devuelven los guiones de verdad) |

Son 2170×60 px, como la Touch Bar de 13", dibujados con AppKit a partir de `items-color.json`. El ancho de los botones `▸` no se fija desde el preset
(por lectura: `TouchBarController.swift:343-352` lo aplica antes de que exista el botón) y aquí es un estimado (texto + 34 pt); el emoji y el tipo de letra son los del Mac, no una captura de MTMR corriendo.

## Paleta

El texto de todos los botones es blanco (MTMR no deja cambiarlo en botones propios, `CustomButtonTouchBarItem.swift:334-340`). Cada fondo se
eligió para que ese blanco pase de 4.5:1.

| Papel | Fondo | Contraste | Dónde |
|---|---|---|---|
| Neutro | `#2B2D33` | 13.8 | esc y ✕ de todos los paneles |
| Coral de Claude | `#92432C` (el dibujo lleva `#D97757`) | 6.9 | muñequito y panel Claudes |
| Memoria | `#1D3A45` | 12.1 | guardián; el chip va en verde `#22C55E`, ámbar `#FBBF24` o rojo `#EF4444` |
| Control | `#1F4E9E`, `#173B78` (interruptores) | 8.0 y 10.9 | panel Control |
| Más | `#2D4A6D`; Salir `#3A3C42` | 9.1 y 11.0 | panel Más |
| Capturas | `#5B34B8`; portapapeles `#472A8F`; utilidades `#3A2578` | 8.0, 10.5 y 12.2 | panel Capturas |
| Música | `#12843C` controles; `#0C3F20` botón del ecualizador; `#0E5A2B` resto | 4.8, 12.0 y 8.4 | música |
| Peligro | `#B3262C` | 6.5 | Forzar |

El verde Spotify `#1DB954` con texto blanco da 2.6:1 y el coral `#D97757` da 3.1:1: no pasan. Por eso el fondo es más oscuro y el color de
marca va en el dibujo (las barras del ecualizador son `#1ED760`, el muñequito es `#D97757`). Todos los íconos son PNG de 48×48:
MTMR los reduce a 24 pt y la Touch Bar de 13" tiene 2 px por punto, así que se dibujan 1:1 y las celdas salen nítidas (con 44 px MTMR
los ampliaba un 9 %). Los PNG sueltos están en `iconos/` y `generar-iconos.py` los rehace; dentro de `items-color.json` van en base64, de modo que
una sola huella cubre todo. Los guiones de AppleScript, ya con sus rutas, están en `guiones/` para leerlos sin los escapes del JSON.

## Qué hace cada botón y qué permiso pide

Sin permisos: brillo, volumen y silencio, Wi-Fi, "No te duermas", apagar pantalla, Mission Control, Launchpad, protector, Dormir, Forzar, carpeta de
capturas, última captura, medidor de color, abrir Spotify. Con Automatización de Spotify: ⏮ ⏯ ⏭, aleatorio, repetir, volumen de Spotify.
Con Automatización de System Events: modo oscuro. Con Accesibilidad (mandan teclas): esc, teclado −/+, bloquear, Escritorio (F11), emoji,
y las 8 capturas por teclado. Con Archivos y carpetas (Escritorio): última captura. Con Automatización de Terminal: tocar el muñequito
o un lugar de Claudes. Sin el permiso, el botón no se queda mudo: avisa cuál falta.

| Botón | Al tocarlo |
|---|---|
| Muñequito | `ir`: salta a la sesión que más te necesita; si no hay otra, avisa "Ningún otro Claude te necesita ahorita." |
| Guardián | `ram.py liberar`: abre un diálogo con el swap de hoy y te deja cerrar una de las 3 apps normales que más pesan (cierre normal, que te deja guardar; nunca a la fuerza), reiniciar la Mac (con segunda confirmación) o no hacer nada. Una app con más de una copia abierta (por ejemplo dos Chrome con perfiles distintos) no se ofrece: el diálogo dice "Chrome tiene 2 copias abiertas: ciérralas tú". `aplicar-color.sh` instala ese `ram.py` |
| Forzar | Lista de apps abiertas (sin Finder, Terminal ni MTMR), pide confirmar y manda `kill -TERM`; si a los 3 s sigue viva, `kill -KILL` |
| Música (verde) y ⏯ | Pausa o reanuda; si Spotify está cerrado, lo abre (el botón dice "Spotify"; sin el permiso de Automatización dice "Dar permiso") |
| Control: brillo −/+ | Un paso de 1/16 por IOKit (no manda teclas); nunca baja de 1/16 |
| Control: volumen | ±6 con `osascript` (sin permisos); 🔇 silencia |
| Control: Oscuro, Wi-Fi, Despierto | Alternan y muestran su estado con una luz (se lee cada 3 s con el panel abierto). Apagar el Wi-Fi pide confirmar. "Despierto" es `caffeinate -i -s` con su propio pid: no toca los `caffeinate` de Claude Code |
| Más: Apagar pantalla | `pmset displaysleepnow`; no bloquea (tu Mac pide contraseña a los 300 s). Se llama así para no confundirlo con "Pantalla" de Capturas |
| Más: Dormir | Pide confirmar y luego `pmset sleepnow` |
| Más: Salir | Regresa a la Touch Bar de Apple; MTMR deja su ícono en la Control Strip para volver |
| Capturas | Los atajos del sistema (⇧⌘3, ⇧⌘4, ⇧⌘5, ⇧⌘6 y con ⌃ al portapapeles); Carpeta y Última abren la de capturas del sistema (el Escritorio si no hay otra) |

## Cuánta CPU gasta

Medido con un arnés que repite cómo MTMR corre cada guion (un `NSAppleScript`, compilado una vez, ejecutado cada 0.5 s en una cola serie): las
`property` conservan su valor entre ejecuciones y entre hilos. Python corre con la misma frecuencia de antes (muñequito cada 5 s, lugares cada 3 s,
guardián cada 10 s); lo nuevo es la animación.

| Qué | Costo | Cuentas |
|---|---|---|
| Un cuadro de animación en el guion | 13 a 240 µs de CPU, en proceso, sin lanzar nada | muñequito 125 a 240, guardián 30 a 100, música 15 a 86 (400 ejecuciones por guion) |
| Un cuadro que cambia de ícono, repintado en AppKit | 2.5 ms (medido fuera de la Touch Bar) | decodificar 0.4 + poner 0.1 + repintar 1.6 + el resto del ciclo |
| Un cuadro que solo repite el texto | 0.015 ms | por eso los guiones devuelven el ícono solo cuando cambia |
| Peor caso: muñequito "te necesita" o "error" + música sonando | 1.0 % de un núcleo | 4 cuadros por segundo (2 + 2) × 2.5 ms = 10 ms por segundo |
| Muñequito trabajando + música sonando | 0.75 % | 3 cuadros por segundo (1 + 2) × 2.5 ms = 7.5 ms por segundo |
| En reposo (sesiones listas, música en pausa) | 0.25 % | el muñequito dormido cambia de ícono cada 1 s: 1 cuadro por segundo × 2.5 ms |
| Python, como antes | 2.6 % | 80 ms cada 5 s + 100 ms cada 10 s (proceso hijo más el `fork`) |

Sin medir (necesitan MTMR corriendo): lo que gasta el servidor de la Touch Bar al pintar y la CPU del propio MTMR. Si pasa de lo esperado, se baja
la velocidad cambiando `"refreshInterval": 0.5` a `0.7` en los botones animados.

## Cómo aplicarla (cuando él diga "va")

1. Cierra MTMR (ícono en la barra de menús, Quit). MTMR recarga `items.json` cada vez que se escribe y un guardado a medias lo tumba, así que `--aplicar` se niega con MTMR abierto. Si ya instalaste el vigía que mantiene MTMR abierto (`instalador/siempre`), crea antes el archivo `PAUSA` de esa carpeta (`touch ~/touchbar/instalador/siempre/PAUSA`) y bórralo al terminar; si no, puede volver a abrirlo. Los dos scripts te lo avisan.
2. `sh ~/touchbar/mtmr/color/aplicar-color.sh` enseña lo que haría, con las huellas ya comprobadas.
3. `sh ~/touchbar/mtmr/color/aplicar-color.sh --aplicar` (con `--sin-gestos` si quieres apagar el volumen con 2 dedos y el brillo con 3 dedos sobre la barra: no sacan de la barra, pero cambian el volumen y el brillo sin querer). Guarda una copia del preset, del manifiesto y del `ram.py` viejo en `respaldos/` y apunta ya el estado para regresar (`ULTIMO-APLICADO.txt`, que completa antes de cada candado y en el que marca con `cambiando=` y `listo=` el reemplazo del preset y el del `ram.py`: si se detiene a la mitad, incluso a medio copiar un archivo, `regresar-color.sh` puede deshacerlo; mientras haya una aplicación sin regresar, `aplicar-color.sh` se niega a empezar otra); pone el preset nuevo con solo lectura y candado; reemplaza `scripts/ram.py` por el nuevo (quita el candado, copia, solo lectura y candado); le pone candado a `acciones.sh`, `forzar.sh` y `brillo.py`; y actualiza `instalado.sha256` con el mismo formato que `instalar.sh` (con la huella del `ram.py` nuevo) y comprueba que `shasum -c` dé OK.
4. `open -a MTMR`. Configuración del Sistema, Privacidad y seguridad: Accesibilidad para MTMR; acepta Automatización (System Events, Spotify, Terminal); permite las notificaciones del Editor de Scripts. Después de dar Accesibilidad, cierra y vuelve a abrir MTMR.
5. Revisa lo que no se pudo probar sin MTMR (siguiente sección).

Para regresar: cierra MTMR y `sh .../color/regresar-color.sh --aplicar`. Vuelven el items.json, el `ram.py` y el manifiesto de antes (con la huella de cada archivo recalculada, y al final comprueba que `shasum -c instalado.sha256` dé OK), quita los candados nuevos y
restaura los gestos. Sin `--aplicar`, los dos scripts solo enseñan lo que harían. (Si pasas este preset por `instalar.sh --preset`, su revisión marcará tres "rutas" que en realidad son trozos de los íconos en base64, y que `acciones.sh` queda fuera de `scripts/`: es ruido; `aplicar-color.sh` ya le pone candado.) El respaldo de la Touch Bar de Apple sigue en `respaldo-original-2026-10-23/`.

Con el vigía instalado, para salir de MTMR del todo, en este orden: crear `PAUSA`; `sh ../../instalador/siempre/quitar-siempre.sh --aplicar`; Quit en el ícono de MTMR; y entonces `regresar-color.sh --aplicar` o `../../instalador/desinstalar.sh --aplicar` (que ya corre el segundo paso por su cuenta). Con el vigía instalado, un Quit solo dura hasta 10 minutos.

## Rehacer las vistas y los íconos

- Vistas: `vista.swift` lee `items-color.json` y `escenario-vista.json` (qué título e ícono se pinta en los botones que cambian solos) y dibuja con AppKit.
  En esta Mac `swiftc` necesita decirle dónde está el SDK:
  `nice -n 15 swiftc -sdk /Library/Developer/CommandLineTools/SDKs/MacOSX15.5.sdk -swift-version 5 -O -o /tmp/vista vista.swift`, y luego
  `/tmp/vista barras items-color.json escenario-vista.json . vista` (la barra principal y cada panel, de 2170×60 px). El mismo programa mide textos (`textos`)
  y hace el GIF (`gif`), las tiras de un botón (`chips`) y la hoja de cuadros (`hoja`).
- Íconos: `/usr/bin/python3 -I -S generar-iconos.py iconos` rehace los 40 PNG. Los de `items-color.json` van en base64: si cambias uno hay que volver a armar el preset.

## Qué revisar cuando MTMR esté corriendo (no se pudo probar antes)

- Que Control ▸ Más ▸ y Control ▸ Música ▸ abran su panel (grupos dentro de grupos: por lectura del código deberían, `GroupBarItem.swift:34-73`). Si no abrieran, Salir se alcanza desde el ícono de MTMR, Quit.
- Que el bisel salga de color en los botones de AppleScript y en `esc`, `✕` y Salir; y cómo se ven los emoji en los botones `▸`.
- Que lleguen las notificaciones (el primer aviso puede pedir permiso al Editor de Scripts).
- Escritorio (F11) y Wi-Fi (`networksetup -setairportpower`; solo se comprobó que `-getairportpower` no pide `sudo`).
- La CPU de MTMR a la hora y a las 4 horas (AUDITORIA.md, sección 8), y la memoria con `top -l 1 -pid <pid> -stats mem` al abrir y 30 minutos después (el vigía usa esa misma medida).
- El primer toque real del guardián (`ram.py liberar`): hasta ahora solo se probó en simulado, con dobles de diálogo, cierre y reinicio.
