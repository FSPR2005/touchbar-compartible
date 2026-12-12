# Touch Bar v3, fase 2A: preset, acciones y herramientas (2026-10-27)

Nada de esto está aplicado: MTMR, su preset instalado, `instalador/`, el vigía y `v2/` no se tocaron. Diseño y cuentas: `DISENO-V3.md`. Esta carpeta es lo que
la fase 2B pondría en la barra, ya armado, validado y ensayado en simulación (sin mandar eventos a ninguna app; `datos/` quedó con la misma huella).

**Actualizado el 2026-10-27, tarde:** botón 🎯 Goal en el panel Claudes (pega `prompts/goal.md` con ⌘V y devuelve el portapapeles tal como estaba) y "Liberar" con la copia
`ram.py` de la v3 (la lectura del guardián cada 30 s sigue con el original). Qué cambió, cómo se probó y qué falta: sección "Cambios del 2026-10-27, tarde". La bitácora de esos días quedó resumida en "Estado final", al final.

## Qué hay

| Archivo | Qué es |
|---|---|
| `items-v3.json` | el preset completo: barra principal con las 3 ranuras, Claudes (con 🎯 Goal), Control, Control ▸ Música, Control ▸ Más y Control ▸ Capturas; cada una suma 1085 pt |
| `acciones.sh` | el de la v2 más `ranura N lugar`, `frente`, `ir-chrome`, `ir-terminal`, `sitio-instagram`, `claude-effort\|model\|opus`, `claude-goal` (pega `prompts/goal.md`), el candado de 1.5 s de `/clear` y `Cierre`, el registro de toques (`uso/registrar.py`, en segundo plano) y `forzar` sin `exec`; `liberar` llama al `ram.py` de esta carpeta; sigue con `TB_SIMULAR` |
| `claude-barra.py` | copia propia de `scripts/claude-barra.py` (el original tiene candado y no se toca): si la carpeta o el ámbito de una sesión son de la empresa (filtro de `uso/uso_nucleo.py`, importado), el lugar dice "trabajo·\<terminal\>"; las demás carpetas se ven igual. La usan el muñequito, los 4 lugares y `ir-lugar` |
| `sesion-claude.py` | el de la v2, sin cambios (misma huella) |
| `pegar.applescript` | lo llama `claude-goal`: guarda todo el portapapeles, pone el texto, pega con ⌘V, manda Return y devuelve el portapapeles (no lo genera `armar_v3.py`; se edita a mano y el validador lo revisa) |
| `prompts/goal.md` | el prompt del botón 🎯 Goal (varias líneas, hasta 8 KB); se cambia sin tocar el preset ni volver a armar nada |
| `ram.py` | copia propia de la v3 de `scripts/ram.py` (`DISENO-V3.md` §10.1), escrita aparte: SOLO "Liberar" (`liberar` de `acciones.sh`) la llama; la lectura del guardián cada 30 s sigue con `scripts/ram.py`, porque la copia cuesta de 11 a 20 ms más de CPU por llamada; el validador comprueba las dos rutas y marca PENDIENTE si falta la copia |
| `guiones/` | los 17 AppleScript tal como van dentro del preset (3 ranuras nuevas; muñequito y guardián con su Python cada 10 y 30 s y P-1) |
| `iconos/` | `ir-chrome.png` (un globo) e `ir-terminal.png` (una ventana con `>_`), 48 × 48, dibujados con `herramientas/iconos_ir.py` (no son los íconos de las apps) |
| `universo-v3.json`, `modelo-v3.json` | los 60 nombres de botón para `uso/revisar-uso.py --preset`; y los anchos, textos por modo y nombres de toque que usan el validador y las vistas |
| `herramientas/` | `armar_v3.py` (la tabla única), `validar_v3.py`, `muestrear_v3.py` y las pruebas (`probar_*`, con `portapapeles_prueba_v3.js` para las de Goal y `probar_ram_v3.py` para `ram.py`); `plantillas/` |

## Cómo se rehace y se prueba

```
/usr/bin/python3 -B -I herramientas/armar_v3.py             # rehace todo desde la tabla; --comprobar dice si lo que hay es lo que arma hoy
/usr/bin/python3 -B -I herramientas/validar_v3.py --detalle # 1085 pt, holguras con AppKit, guiones, acciones, universo, empresa, claude-barra, Goal (prompt y pegar.applescript) y ram.py
sh herramientas/probar_acciones_v3.sh                        # acciones.sh en simulación: v2 contra v3, ranuras en 3 modos, candado, registro, variantes, 🎯 Goal y su portapapeles (de prueba, nunca el general)
/usr/bin/python3 -B -I herramientas/probar_guiones_v3.py     # ranuras y P-1 en proceso, como MTMR (un NSAppleScript, N ejecuciones)
/usr/bin/python3 -B -I herramientas/probar_claude_barra_v3.py  # claude-barra.py con estados falsos (nunca toca /tmp/claude-estado-*)
/usr/bin/python3 -B -I herramientas/probar_validador_v3.py   # 34 defectos puestos a propósito (todos detectados), las 10 variantes de abajo que caben y el rechazo de /clear y Cierre en Claudes
/usr/bin/python3 -B -I herramientas/probar_ram_v3.py         # ram.py de la v3 (84 comprobaciones)
/usr/bin/python3 -I -S herramientas/muestrear_v3.py 4 30      # CPU de MTMR e hijos en ventanas de 30 s (solo lee)
```

## Decisiones del dueño: cada una es un parámetro de `PARAMETROS` (arriba de `armar_v3.py`)

| Decisión (§9) | Puesto | Para cambiarla |
|---|---|---|
| Refresco de las ranuras | 1 s (candado 1.5 s) | `--refresco 2` (candado 2.5 s) |
| P-1: sin Python con la pantalla bloqueada | sí | `--sin-p1` |
| `/clear` y `Cierre` en el panel Claudes | fuera (solo la ranura). Con 🎯 Goal ya no caben (lugares de 129 pt): `--clear-cierre-en-claudes` se rechaza | — |
| `va` | no | `--va claudes` (con doble toque) |
| Chrome, ranura 2 | `Insta` | `--chrome-ranura2 Gmail` |
| `registrar.py claudes` cada 10 min | apagado | `--registrar-claudes` |
| Doble toque para `/clear` y `Cierre` | no | `--doble-toque` |
| Nombre de las sesiones en Claudes | "trabajo·\<terminal\>" si es de la empresa | `--nombres-sesiones carpeta` (el original, como hoy) |
| Perfil de Chrome de `Insta` | sin fijar | `--perfil-chrome "Profile N"` |

Cada una de las 10 variantes que caben se armó, se validó y se corrió en proceso sin reescribir nada (`herramientas/probar_validador_v3.py`).

## Lo dudoso o pendiente de la 2A

1. **`Insta` sin perfil de Chrome.** El preset se arma sin perfil fijado: el botón avisa "no tiene fijado el perfil personal de Chrome" y no abre
   nada. Para fijarlo, busca la carpeta de tu perfil en `chrome://version` ("Ruta del perfil": la última parte, como `Default` o `Profile 1`) y
   vuelve a armar con `armar_v3.py --perfil-chrome "<carpeta>"`.
2. **Holgura.** Todo lo nuevo o cambiado deja 19.4 pt o más (🎯 Goal: 19.8). Dos botones heredados quedan abajo: "🟧 Claudes ▸" 18.6 pt (ancho natural medido en la foto de la v2) y "RAM OK" 13.7 pt.
3. **Sin probar en vivo** (§8.3 del diseño): separación de los paneles (parámetro `--sep-panel` del validador; cada pt de más corre el final de un panel), varias instancias de Chrome, el
   perfil de `Insta`, el atraso de las etiquetas y el CPU real. Los guiones de las ranuras gastan 0.77 a 0.79 ms de CPU por ejecución en el arnés (3 corridas de 3000, Mac con otras pruebas; el diseño midió 0.72).
4. `claude-barra.py` de la v3 carga `uso_nucleo.py` en cada llamada de un lugar: +1.8 ms de CPU (+3 %). Si no se pudiera cargar, ninguna carpeta se muestra ("sesión·\<terminal\>").

## Qué falta (fase 2B)

Al 2026-11-10 los dos scripts ya conocen y protegen los seis archivos de `v3/` (`acciones.sh`, `claude-barra.py`, `sesion-claude.py`, `ram.py`, `pegar.applescript` y
`prompts/goal.md`) con las huellas de hoy, y el ensayo completo en un HOME falso pasó (`ENSAYO.md`). Falta: el council, las fotos con la barra puesta y el "va" del dueño.
Nada se aplica sin él.

## Cómo aplicarla (solo con el "va" del dueño)

Todo desde Terminal, con tu cuenta (sin `sudo`). Cada paso dice qué tiene que salir; si sale otra cosa, detente y regresa (abajo).

1. Comprueba de dónde partes (la v2 revisión 2):
   `shasum -a 256 "$HOME/Library/Application Support/MTMR/items.json"` empieza con `2a627758`, y
   `cd ~/touchbar/instalador && shasum -a 256 -c instalado.sha256` da 13 líneas, todas `OK`.
2. Pausa el vigía (si no, vuelve a abrir MTMR cuando la cierres): `touch ~/touchbar/instalador/siempre/PAUSA`
3. Cierra MTMR: ícono en la barra de menús > Quit. `pgrep -x MTMR` ya no imprime nada.
4. Ensaya sin cambiar nada: `sh ~/touchbar/mtmr/color/v3/actualizar-a-v3.sh`. Tiene que decir `ok` en las seis huellas de `v3/` y en
   "el preset instalado es el de la v2 revisión 2", y ningún `BLOQUEO`.
5. Aplica: `sh ~/touchbar/mtmr/color/v3/actualizar-a-v3.sh --aplicar`. Termina con "shasum -c instalado.sha256: 19 archivos en OK" y
   "Listo. El preset de la v3 quedó instalado y NO abrí MTMR."
6. Abre MTMR con la ruta completa (hay varias copias registradas): `open /Applications/MTMR.app`
7. Quita la pausa: `rm ~/touchbar/instalador/siempre/PAUSA`
8. Comprueba: `shasum -a 256 "$HOME/Library/Application Support/MTMR/items.json"` empieza con `2b8f3b75`;
   `cd ~/touchbar/instalador && shasum -a 256 -c instalado.sha256` da 19 líneas, todas `OK`; y a los 60 s `pgrep -x MTMR` imprime un pid.
   Antes de probar /clear, Cierre, 🎯 Goal o ir a Chrome, acepta en Configuración del Sistema > Privacidad y seguridad > Automatización: Terminal, System Events y Spotify.

Si `--aplicar` se corta a la mitad (se cuelga, se cierra la ventana, apagón) o sale con `FALLÓ`, no lo vuelvas a correr encima: regresa con el paso de abajo, que deshace
lo que haya quedado (ensayado con cortes `kill -9` en cada línea, por reloj y a la mitad de cada temporal: `ENSAYO.md`).

### Cómo regresar a la v2 revisión 2

1. `touch ~/touchbar/instalador/siempre/PAUSA` y cierra MTMR (ícono > Quit).
2. `sh ~/touchbar/mtmr/color/v3/regresar-a-v2.sh` (enseña lo que haría; sin `BLOQUEO`) y después
   `sh ~/touchbar/mtmr/color/v3/regresar-a-v2.sh --aplicar`: vuelven el preset y el manifiesto de antes y se quita el candado a los seis archivos
   de `v3/` (no se borran).
3. `open /Applications/MTMR.app` y `rm ~/touchbar/instalador/siempre/PAUSA`.
4. Comprueba: el preset empieza con `2a627758` y `shasum -a 256 -c instalado.sha256` da 13 líneas `OK`.

Para ir más atrás, a la v1, después de regresar a la v2: `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/regresar-a-v1.sh --aplicar`.

### Cambiar el prompt de 🎯 Goal con la v3 puesta

Con la v3 puesta, `prompts/goal.md` tiene candado y está en `instalado.sha256`, como los otros cinco archivos: editarlo a mano rompe el `shasum -c`. El camino es
regresar a la v2, editar `prompts/goal.md`, correr `validar_v3.py`, poner su huella nueva en `sha_goal` de `actualizar-a-v3.sh` y aplicar otra vez. (Si el dueño
prefiere cambiar el prompt sin todo eso, es una decisión suya: sacar `prompts/goal.md` de la lista `archivos_v3` de los dos scripts, y el prompt queda sin candado ni huella.)

## Huellas SHA-256

| Archivo | SHA-256 |
|---|---|
| `items-v3.json` | `2b8f3b7520ade852bab8ff18c14eff341e63273be14e212100335d8623ca9309` |
| `acciones.sh` | `a0f2e09e6e5eeb6f1b7c04ff987d607f7c957427b0dcd70a18852674477050e4` |
| `pegar.applescript` | `a1b982ead718c89f3d9967e4c47ebaae6318b820a4b41b13f91470711c1c07c0` |
| `prompts/goal.md` (el prompt del dueño; no se toca desde aquí) | `f9a44c3ea45ec69bc0e011f54824561b6366c76d5b753450a24fbdb30c4af54b` |
| `ram.py` (v3) | `e4ad51151d42803a8d559f761b745d3a558fc1e4c0f4d613409f6c2c0b42af2f` |
| `scripts/ram.py` (el original, sin cambios; lo sigue llamando el guardián) | `ea3601a928c199b6fad79ac6a58905edbd57fdd7ba4378dbe05bbdf7d2c7b9ad` |
| `herramientas/probar_ram_v3.py` | `8f023008312c498ad500590f23fee52aab0ee8b5216e6b4fed40f0f663ef14b1` |
| `actualizar-a-v3.sh` (2026-11-10, ensayado) | `dc9a7efba1558ad80b08af0f3df492b940b047ad35ab2250333974e4e9bfae92` |
| `regresar-a-v2.sh` (2026-11-10, ensayado) | `1fc01b98e4d0af01e014bec65d8c316342832fc1cbc3b029da13f7f9b5452252` |
| `claude-barra.py` (copia de la v3, sin cambios) | `0797b74d86104ee8a80cbf40d7c836a03ceafd6dafb7336d6250ebd8136872b8` |
| `scripts/claude-barra.py` (el original que se copió) | `05966f35776d0f5d720f1392403818680b5c3cb1e306976df9d3a4c9e09fca7f` |
| `iconos/ir-chrome.png` | `e3198562d8f0b6060b7d6b80c66633446df3a0c54eb93a251d3e9aebc1e54a2d` |
| `iconos/ir-terminal.png` | `62c345b64814eb7989059eddacdc9b3a43f4aa3c3893b4137918aa021b2e9e4e` |
| `sesion-claude.py` (igual al de la v2) | `18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197` |
| `universo-v3.json` | `69edc1c17ccac0830596ab945a14db78e3a9639ff46487f3f46d2315475ca541` |
| `modelo-v3.json` | `8d543a4e70defd618b9b49e4804d14134a24746976e9902bf5b7bd73bfb71f6c` |

## Cambios del 2026-10-27, tarde: botón 🎯 Goal y la copia de `ram.py`

Pedidos del dueño (`DISENO-V3.md` §10.1 y §10.2) con un cambio posterior: el prompt de Goal es largo y de varias líneas, vive en `prompts/goal.md` y se pega con el portapapeles
(`prompts/goal.txt`, la primera versión de una sola línea, quedó obsoleto y ya no existe). Nada de esto está aplicado a la barra ni a MTMR.

| Qué | Cómo quedó |
|---|---|
| Panel Claudes | 10 botones: esc 48 · ✕ 30 · 4 lugares de **155** (antes 176) · `/effort` 76 · `/model` 78 · `Opus 5.5` 85 · **🎯 Goal 76**. Suma: 48 + 30 + 4 × 155 + 76 + 78 + 85 + 76 + 9 × 8 = **1085**. "🎯 Goal" mide 56.18 pt (AppKit, 15 pt): con los 72 pt que traía el diseño la holgura sería 15.8, menos de 17; con 76 es **19.8**. Lugares: 36.9, 49.6, 39.9 y 96.4 (el ejemplo más largo, "✻ touchbar·2", ocupa 118.1 pt de 155 contando el ícono); `/effort` 33.8, `/model` 31.3, `Opus 5.5` 23.3. Con `--va claudes`, lugares de 143. |
| `/clear` y `Cierre` en Claudes | ya no caben junto a Goal: los lugares quedarían de 129 pt y "✻ touchbar·2" con 10.9 pt de holgura (mínimo 17), y ningún otro botón del panel tiene ancho de sobra. `armar_v3.py --clear-cierre-en-claudes` se rechaza con ese motivo; los dos siguen en las ranuras de la barra principal (la decisión del §9 que se recomendaba). |
| `claude-goal` (`acciones.sh`) | lee `prompts/goal.md` (se niega con aviso si no existe o no se puede leer, está vacío o pasa de 8 KB = 8,192 bytes), hace las mismas revisiones que `claude-cierre` (ahora en `claude_revisar`, que comparten; las pruebas de la v2 contra la v3 siguen iguales) y llama a `pegar.applescript`. Si la sesión trabaja, el texto queda en la cola de Claude. Un solo pegado a la vez (carpeta `goal.candado` en `/tmp/touchbar-<uid>/`; el segundo toque avisa "ya está pegando" y no se registra). Se registra como `claude-goal.claudes`. |
| `pegar.applescript` | un solo `osascript` (AppleScriptObjC sobre `NSPasteboard`): guarda **todo** el portapapeles (cada elemento con todos sus tipos, imágenes incluidas); revisa que Terminal siga al frente y en la misma pestaña; pone el texto (con la marca `org.nspasteboard.TransientType`, para que los gestores de historial no lo guarden); pega con ⌘V; espera 0.5 s; vuelve a revisar la pestaña, la app y que la sesión de Claude siga viva y sin "te necesita" (con el mismo `sesion-claude.py` que usó `acciones.sh`); manda Return; espera 0.3 s más y **devuelve el portapapeles tal como estaba**, también si algo falló después de cambiarlo (repite el error ya con el portapapeles devuelto). Cada llamada a System Events o a Terminal tiene 5 s de tope. Si un tipo de datos no vuelve (por ejemplo, datos "prometidos" que nadie entrega) avisa cuántos. Si no puede guardar el portapapeles, no toca nada y no pega. |
| `liberar` y guardián | SOLO `liberar` (`acciones.sh`, como `$aqui/ram.py`) usa `v3/ram.py`; la lectura del guardián cada 30 s (el título del botón: `items-v3.json` y su guion) sigue con `scripts/ram.py`, porque la copia cuesta de 11 a 20 ms más de CPU por llamada (+0.4 a +0.7 ms/s; medido por quien la escribió). `modelo-v3.json` lo deja escrito en su bloque `ram`; `universo-v3.json` solo lleva nombres de botón y no cambia (`liberar.barra`). El validador comprueba las dos rutas, que ningún otro guion llame a `ram.py` y que el modelo diga lo mismo; marca PENDIENTE (aviso, no error) si `v3/ram.py` no existe y, si existe, que compile. |
| `validar_v3.py` | además: `prompts/goal.md` existe, no está vacío, no pasa de 8,192 bytes, es UTF-8 y no menciona la empresa; `pegar.applescript` compila, solo manda ⌘V y Return (`key code 36`), tiene sus topes de 5 s, revisa la sesión antes del Return y se niega a tocar el portapapeles general en simulación; `claude-goal` pega (no teclea), pasa el comando del estado de la sesión y toma el candado; las dos rutas de `ram.py`. 16 defectos nuevos puestos a propósito (34 en total), todos detectados. |

**`ram.py` de la v3** (diseño en `DISENO-V3.md` §10.1): "Liberar" también cierra procesos que no se usan (`DISENO-V3.md` §10.1): lista para elegir con la razón de cada uno,
revisión de "no se usa" antes de enseñarla y antes de cerrar, SIGTERM con espera de 5 s (nunca SIGKILL), aviso de lo que cerró y se saltó, y `ram.py basura` para verlo sin cerrar nada. 84 comprobaciones, 0 con error (`herramientas/probar_ram_v3.py`).
Con las reglas del diseño, las sesiones de Claude casi nunca se ofrecen (aun "listas" gastan de 0.09 a 0.21 s de CPU cada 5 s y tienen 3 o 4 conexiones TCP): si el dueño quiere que se ofrezcan, hay que decidir un umbral (`CPU_MAX_PCT_SESION`, `TCP_SESION`).
Sin probar en vivo: la lista de verdad (`choose from list` con selección múltiple), el SIGTERM a procesos reales y la pregunta a Terminal por la pestaña al frente.

**Cambiar el prompt.** Se edita `prompts/goal.md` (hasta 8,192 bytes, varias líneas) y se corre `validar_v3.py`; no hay que volver a armar nada. Los saltos de línea del final se ignoran.

**Cómo se prueba sin tocar tu portapapeles.** `TB_SIMULAR=1` a secas solo imprime lo que haría (bytes, líneas y huella del texto). Con `TB_PORTAPAPELES=<nombre>`, `pegar.applescript` corre de verdad (guarda, cambia, comprueba que el
texto está, devuelve) pero en un portapapeles de prueba con nombre; en modo simulado se niega a tocar el general y nunca manda ⌘V ni Return. `probar_acciones_v3.sh` (secciones 3c y 3d, con `portapapeles_prueba_v3.js`) siembra ese
portapapeles con una imagen de verdad (PNG de 531 KB y TIFF de 3.8 MB, dibujados con AppKit), texto con formato, archivos copiados (varios elementos), 3 MB de imagen más tipos raros, tipos de la API antigua, un tipo prometido y un
portapapeles vacío. Después de "pegar" compara elemento por elemento, tipo por tipo y byte por byte: los volcados quedan idénticos, también tras un fallo de permisos al pegar, un cambio de pestaña antes de pegar o antes del Return, si justo
antes del Return la sesión te pide algo o deja de existir, con una sesión trabajando y con una que te necesita; el tipo prometido es lo único que no vuelve (y avisa). El estado de la sesión antes del Return también se prueba leyendo
`sesion-claude.py` de verdad con cinco pestañas (lista, trabajando, que te necesita, con el proceso muerto y una que nunca fue de Claude). Un segundo toque mientras corre el primero se niega, y un candado viejo se ignora. Antes y después
de todo mira el contador de cambios del portapapeles general, sin leer su contenido: no se movió (y se comprobó por separado que sembrar, volcar, pegar en simulación y liberar los portapapeles de prueba no lo mueven).

**Sin probar en vivo** (no se puede sin mandar teclas a Terminal): ⌘V y Return reales; que Terminal lea el pegado dentro de los 0.5 s (si fuera lento, el portapapeles ya devuelto se pegaría en su lugar: el colchón de 0.3 s es un parche);
el portapapeles general real (lo probado es el mismo código sobre uno con nombre); que Claude Code reciba las ~36 líneas pegadas como un solo mensaje; el 5 s de tope de las llamadas a otras apps. Cada toque cuesta unos 0.6 s de CPU (arranque de AppKit) y tarda
unos 2 s en total. Los tiempos del arnés de los guiones de las ranuras salieron más altos esta tanda (0.84 a 1.0 ms por ejecución contra 0.76 de la anterior) con la Mac ocupada
(carga de 4 a 5, otras sesiones y Spotlight): esos guiones no cambiaron.

## Estado final (2026-11-10)

- La fase 2B quedó terminada y **sin aplicar en vivo**: `actualizar-a-v3.sh` y `regresar-a-v2.sh` protegen los seis archivos de `v3/` (manifiesto de
  19 líneas). Ensayo completo en un HOME falso en la Mac original: flujo 21/0, casos 45/0 y cortes `kill -9` 464/0 (`ENSAYO.md`).
- La separación entre botones de un panel se midió con una foto real del panel Claudes de la v2: 8 pt, como supone el diseño (SUPUESTO 1).
- En este repo no vienen `registro/` (las salidas guardadas de las pruebas) ni `vistas/` (las imágenes de la barra): se rehacen con los
  comandos de "Cómo se rehace y se prueba" y con `herramientas/hacer_vistas_v3.sh`.
