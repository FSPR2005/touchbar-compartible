# Respuestas sobre MTMR 0.27 (para la v2 y la v3)

Fecha: 2026-10-24. Código leído: `codeload.github.com/Toxblh/MTMR/tar.gz/refs/tags/v0.27`, bajado a una carpeta vacía y borrado al terminar.
SHA-256 del tarball (5,121,401 bytes): `4c47ac847a1d0578ac117d26de423f3c3236c05ec9516c46ae4cda3ca7ca4354`.
Es código no confiable: solo se leyó; no se compiló ni se corrió nada de ahí. Las citas son `MTMR/<archivo>:<línea>` dentro del tarball
(carpeta `MTMR-0.27/`). Las de AppKit son de las cabeceras del SDK local (`MacOSX15.5.sdk/System/Library/Frameworks/AppKit.framework/Headers/`).

Marcas: **[CÓDIGO]** lo dice el código o la cabecera citada; **[FOTO]** medido en la foto real de la barra instalada (v1, 2026-10-24 11:35, 2170×60 px,
2 px = 1 pt); **[PROBADO]** probado aquí con la misma clase de AppKit en un programa aparte (no toca la Touch Bar); **[SIN PROBAR]** solo se comprueba con
la barra real puesta.

## Las cinco respuestas, una línea cada una

1. **¿Botones distintos por app?** No. Un solo preset y una sola barra (`TouchBarController.swift:128-161,175-190`); el JSON no tiene ninguna clave por app (`ItemsParsing.swift:660-667`).
2. **Lista negra:** guarda ids de app en `com.toxblh.mtmr.blackListedApps` (`AppSettings.swift:13-14`), se edita solo desde el menú del ícono (`AppDelegate.swift:72-84,126`) y hace una sola cosa: con esa app al frente MTMR esconde su barra y sale la de Apple (`TouchBarController.swift:167-173,244-247`).
3. **¿Refresca al cambiar de app?** Reacciona (`TouchBarController.swift:121-123,163-173`) pero solo muestra u oculta la misma barra; no recarga el preset ni recrea botones (`reloadPreset`: `:125,105-117`, `AppDelegate.swift:98-113,157-176`).
4. **¿Deslizador que corra un script?** No. Los únicos deslizadores son `volume` y `brightness`, atados a funciones fijas (`VolumeViewController.swift:25-26,48-52`, `BrightnessViewController.swift:17-18,43-47`); lo más cercano es `swipe` (`SwipeItem.swift:31-65`), que corre un script al final de un deslizamiento de 2, 3 o 4 dedos y no le pasa la distancia.
5. **Anchos:** `width` fija el ancho exacto (`ItemsParsing.swift:673-675`, `TouchBarController.swift:343-345,490-504`); no hay botón elástico; los botones a la izquierda se separan 8 pt y los del centro 1 pt (`BasicView.swift:29`, `ScrollViewItem.swift:9`); la barra empieza en x = 0 y el ancho útil no lo fija MTMR (ver 5.2); los `▸` miden lo que decide AppKit (110, 110 y 128 pt en la foto real) y su `width` sí se aplica (5.5).

## 1. ¿MTMR soporta botones distintos por app?

**No.** [CÓDIGO]

- Todo sale de una sola lista: `createAndUpdatePreset` crea un solo `NSTouchBar` (`TouchBarController.swift:128-161`), con un solo `BasicView` (`:148,157`), y la lista viene de un solo archivo por recarga (`reloadPreset`, `:186-190`). Los botones solo se reparten por `align` (`loadItemDefinitions`, `:192-210`).
- El JSON no tiene dónde decir "solo en tal app": las claves generales de un botón son `width`, `image`, `align`, `bordered`, `background` y `title` (`ItemsParsing.swift:657-698`, claves en `:660-667`) y los tipos de botón son los de `ItemTypeRaw` (`:314-336`); ninguno depende de la app.
- Lo único que mira la app al frente: la lista negra (pregunta 2) y el widget `dock`, que solo marca sus íconos como "abierta" o "al frente" (`Widgets/AppScrubberTouchBarItem.swift:19-20,32-34,52-60`).

Para una barra por app con MTMR 0.27 quedan tres caminos (ninguno probado): (a) un botón "ranura" cuyo guion pregunta la app al frente y cambia su ícono y título, y cuya acción despacha según esa app (todo dentro de la misma barra); (b) reescribir `items.json` desde fuera al cambiar de app, porque MTMR recarga al escribir el archivo (pregunta 3; el archivo de hoy lleva candado, y un JSON inválido tumba MTMR: `try!` en `ItemsParsing.swift:6`); (c) usar la lista negra para que en ciertas apps salga la barra de Apple. [SIN PROBAR]

## 2. Cómo funciona la lista negra

- **Dónde vive:** una preferencia del usuario, clave `com.toxblh.mtmr.blackListedApps`, lista de *bundle ids* (`AppSettings.swift:13-14`; el dominio es `Toxblh.MTMR`, el mismo de `aplicar-color.sh`). `TouchBarController` la copia a memoria una sola vez al arrancar (`:88,119`).
- **Cómo se edita:** solo desde el menú del ícono de MTMR, "Toggle current app in blacklist" (`AppDelegate.swift:126,149`). Su acción (`toggleBlackListedApp`, `:72-84`) agrega o quita el *bundle id* de la app que está al frente, guarda la preferencia (`:80`) y llama a `updateActiveApp()` (`:81`). No está en `items.json` ni se puede poner desde el preset.
- **Qué hace:** `updateActiveApp()` (`TouchBarController.swift:167-173`): si la app al frente está en la lista, `dismissTouchBar()` (`:244-247`: `minimizeSystemModal` y devuelve el ícono a la Control Strip), y macOS muestra su propia barra para esa app; si no está, `presentTouchBar()` (`:235-242`).
- **Límites:** es todo o nada, "barra de MTMR" o "barra de Apple"; no sirve para elegir entre barras de MTMR. Cambiarla desde fuera con `defaults write Toxblh.MTMR com.toxblh.mtmr.blackListedApps -array ...` no lo ve el programa en marcha, porque usa su copia en memoria (`:119`) y la vuelve a guardar al editarla desde el menú. [SIN PROBAR]

## 3. ¿Refresca al cambiar de app?

**Reacciona, pero no cambia nada de la barra.** [CÓDIGO]

- Escucha tres avisos de `NSWorkspace`: app lanzada, cerrada y activada (`TouchBarController.swift:121-123`). Los tres llaman a `activeApplicationChanged` (`:163-165`) y esta a `updateActiveApp()` (`:167-173`): solo muestra u oculta *la misma* barra (pregunta 2).
- El preset **no** se recarga por cambiar de app. `reloadPreset` se llama en cuatro lugares: al arrancar (`:125,175-184`), con el botón `close` (`:105-117`), con "Open preset" del menú (`AppDelegate.swift:98-113`) y cuando se escribe `items.json` (`AppDelegate.swift:157-176`: vigila el archivo con un `DispatchSource` de escritura sobre un descriptor abierto una sola vez).
- Los botones de AppleScript se refrescan por su propio reloj, `asyncAfter(now + refreshInterval)` (`AppleScriptTouchBarItem.swift:45-60`), sin importar la app. Un guion sí puede preguntar la app al frente en cada ejecución; ese es el camino (a) de la pregunta 1. [SIN PROBAR]

## 4. ¿Hay un deslizador que corra un script?

**No.** [CÓDIGO]

- Los únicos deslizadores son los tipos integrados `volume` y `brightness` (`README.md:131-134`; `ItemsParsing.swift:265-266,371-376`). Su acción está fija a funciones de Swift: `setInputGain` (`VolumeViewController.swift:25-26,48-52`) y `setBrightness` (`BrightnessViewController.swift:17-18,43-47`). No son `CustomButtonTouchBarItem`, así que nunca reciben `actions` (`TouchBarController.swift:325-336`).
- Lo más cercano es `swipe` (`README.md:112-129`; `ItemsParsing.swift:426-432`; `SwipeItem.swift:31-65`): corre un script de AppleScript o de bash cuando termina un deslizamiento de 2, 3 o 4 dedos hacia la izquierda o la derecha y pasa de `minOffset` (`BasicView.swift:83-87`). El script **no recibe la distancia**: es un gesto discreto, no un deslizador continuo. Solo funciona sobre la barra principal (el `BasicView` es el que lleva los gestos, `BasicView.swift:33-46`; los paneles no lo usan, `GroupBarItem.swift:51-59`). Con 2 y 3 dedos choca con los gestos de volumen y brillo (`BasicView.swift:59-82`), que ya vienen activos (`AppSettings.swift:10-11`); 4 dedos está libre. [SIN PROBAR en la barra]
- Un toque tampoco dice dónde cayó: `ItemAction` guarda un cierre sin argumentos (`CustomButtonTouchBarItem.swift:11-21,145-147`). Por eso una barra de progreso de un solo botón no puede ser un control para saltar; para saltar hacen falta botones.

## 5. Cómo maneja MTMR el ancho

### 5.1 Qué controla MTMR

- **`width` por botón:** se lee como número (`ItemsParsing.swift:673-675`) y se aplica como una restricción obligatoria `widthAnchor == valor` (`TouchBarController.swift:343-345`, `CanSetWidth` en `:490-504`). Con `width`, el botón nunca cambia de tamaño cuando cambia su título o su ícono. Sin `width`, mide lo que mide su `NSButton` (la altura se fuerza a 30 pt: `CustomButtonTouchBarItem.swift:168-174`).
- El texto que no cabe se corta: la celda usa todo el rectángulo (`CustomButtonTouchBarItem.swift:195-197`). Excepciones: `close` mide siempre 30 pt y lleva su propio ícono (`TouchBarController.swift:105-117`, y esos valores pisan al JSON: `ItemsParsing.swift:39`); un botón de AppleScript o de shell se encoge a ancho 0 si su guion devuelve texto vacío (`AppleScriptTouchBarItem.swift:13,52`; `ShellScriptTouchBarItem.swift:13,20,49`), lo que choca con un `width` fijo: un botón con ancho fijo nunca debe devolver `""`.
- **`align`:** `left`, `center` o `right` (`ItemsParsing.swift:796-800`, lectura en `:681-682`, valor por omisión `center` en `:681` y `TouchBarController.swift:506-512`). La barra principal es `izquierda + [zona central] + derecha` (`TouchBarController.swift:140-157`). `escape` siempre queda a la izquierda (`ItemsParsing.swift:64`).
- **Separación:** la barra principal es un `NSStackView` horizontal con `spacing = 8` (`BasicView.swift:28-31`); la zona central es un `NSScrollView` cuyo contenido va con `spacing = 1` (`ScrollViewItem.swift:8-13`).
- **No hay botón elástico ni espacio flexible:** MTMR no usa `flexibleSpace` ni `fixedSpace` (búsqueda sin resultados en todo el código) y no tiene un tipo "relleno". Para llenar la barra hay que dar a mano el `width` de cada botón.

### 5.2 Cuánto ancho real da la barra con la Control Strip oculta

- **MTMR no fija el ancho de la barra.** La barra es un `NSTouchBar` con un solo elemento, el `BasicView` (`TouchBarController.swift:148,157`), sin restricciones de ancho (`BasicView.swift:24-47`). Con la Control Strip oculta (preferencia `showControlStripState`, `false` de fábrica: `AppSettings.swift:4-5`, `AppDelegate.swift:66-70,129-130`) se presenta con `placement: 1` (`TouchBarController.swift:235-242`) y sin el botón de cierre del sistema (`DFRSystemModalShowsCloseBoxWhenFrontMost(false)`, `:224`). Cuánto mide eso lo decide AppKit, no el código.
- **Lo medido [FOTO]** (`medir_barra.py` sobre la foto de la barra principal): los botones empiezan en x = 0 (el bisel de `esc`, de 1.0 a 47.0 pt, es un marco de 0 a 48), el último marco termina en 999 pt y quedan **87.0 pt negros** a la derecha (1085 − 998, medido desde el bisel). El centro de la barra no se centra: los botones `center` van justo detrás del último de la izquierda (8 pt después).
- **Hasta dónde llega el ancho útil:** en las capturas de otros Mac que trae el repositorio de MTMR (`Resources/luongvo209.png`, `aadi_vs_anand1.png`, 2170×60 px) los botones alineados a la derecha llegan a 3.0 y 7.5 pt del borde derecho; es decir, la barra se estira hasta casi 1085 pt y los de la derecha quedan pegados al borde. Es evidencia de que el ancho útil es ≈ 1085 pt, pero **no está medido en esta Mac** más allá de los 999 pt de la foto. [SIN PROBAR]
- El valor de 1085 pt (2170 px / 2) es el tamaño físico de la barra; es el que usan `validar-mtmr.py:42` y `validar_color.py:29`.

### 5.3 ¿Pueden los paneles (grupos) llenar todo el ancho?

**Sí, con el mismo método (`width` fijo en cada botón), pero la separación entre botones es otra.** [CÓDIGO]

- `GroupBarItem.showPopover` reutiliza el mismo `NSTouchBar` y le pone como elementos de primer nivel `izquierdos + [zona central] + derechos` (`Widgets/GroupBarItem.swift:51-59`). Los botones de un panel son elementos del `NSTouchBar` del sistema, **sin** el `BasicView` de 8 pt: la separación entre botones alineados a la izquierda la pone el sistema, no MTMR, y no está medida (en la barra principal sí: 8 pt). [SIN PROBAR]
- La zona central de un panel sí es de MTMR: un `NSScrollView` con 1 pt entre botones (`ScrollViewItem.swift:8-13`), igual que en la barra principal. Por eso, para un panel que debe sumar exacto, conviene poner casi todo en `center` (solo `esc` y `✕` a la izquierda): la incertidumbre de la separación del sistema pasa de (n − 1) separaciones a 2. La v2 lo hace así en el panel Música.
- Los botones del centro de un panel son el uso que documenta el README: el ejemplo de grupo (`README.md:222-245`) no pone `align` en sus elementos, y sin `align` son `center` (`ItemsParsing.swift:681`). Aun así, en la barra real nadie ha visto un panel con zona central en esta Mac [SIN PROBAR].

### 5.4 Complemento (a): ¿qué pasa si la suma de anchos pasa del ancho disponible?

**No está definido en el código de MTMR; lo que dicen AppKit y MTMR por separado:**

- **Dentro del `BasicView` (barra principal)**, el `NSStackView` queda con sus valores de fábrica, porque MTMR no toca ninguno (búsqueda sin resultados de `visibilityPriority`, `clippingResistance`, `huggingPriority`, `distribution` en todo el código): reparto `gravityAreas` (`NSStackView.h:52`), resistencia a recortar `required` (`NSStackView.h:186-187`) y prioridad de visibilidad `MustHold`, es decir, nunca suelta un botón (`NSStackView.h:177`). **Ni esconde botones ni los recorre: su ancho es la suma** (más 8 pt entre botones). Lo que pase si esa suma no cabe lo decide el sistema que aloja el elemento; no hay nada en MTMR que lo maneje. [SIN PROBAR]
- **La zona central** es un `NSScrollView` (`ScrollViewItem.swift:11-13`): si el sistema le da menos ancho que su contenido, lo razonable es que se recorra con el dedo (así se usa en `dock` y en `upnext`: `AppScrubberTouchBarItem.swift:11,30,62-70`, `README.md:363`). Los botones de la izquierda y la derecha no se recorren. [SIN PROBAR]
- **Elementos de primer nivel** (todos los botones de un panel, y el `BasicView` de la barra principal): según AppKit, "si hay más elementos en el NSTouchBar de los que se pueden mostrar, algunos se **esconden**; los de prioridad de visibilidad alta se esconden después de los de prioridad baja" (`NSTouchBarItem.h:48-51`). MTMR nunca pone esa prioridad (todos quedan en el valor normal, 0: `NSTouchBarItem.h:22`), y el orden en que se esconden los de igual prioridad no está documentado. En un panel, entonces, pasarse **esconde botones enteros**, no los corta. En la barra principal, con un solo elemento de primer nivel, no hay botón suelto que esconder: el resultado (cortar la cola o esconder todo) es del sistema. [SIN PROBAR]
- **Consecuencia para el diseño:** pasarse es mucho peor que quedarse corto. Un hueco de unos puntos es cosmético; pasarse puede esconder botones. Por eso la v2 deja la suma en el valor medido y trae `herramientas/comparar-foto.py`, que compara una foto de la barra con lo esperado y dice si algo se pasó o se cortó.

### 5.5 Complemento (b): cómo se calcula el ancho de un botón "▸" (`NSPopoverTouchBarItem`)

**El código de MTMR no pone relleno ni ícono: solo el texto.** [CÓDIGO]

- `GroupBarItem` es un `NSPopoverTouchBarItem` sin más (`Widgets/GroupBarItem.swift:10`). MTMR solo le pone `collapsedRepresentationLabel = title` (`TouchBarController.swift:349-352`); nunca pone `collapsedRepresentationImage`, ni `collapsedRepresentation`, ni `showsCloseButton` (búsqueda sin resultados). El `image`, `background` y `bordered` del preset no se aplican a los grupos (`TouchBarController.swift:337-342,346-348`: solo a `CustomButtonTouchBarItem`); `width` sí llega (`:343-345`, `:500-504`).
- Según AppKit, la vista del grupo es, por omisión, "un `NSButton` cuyo objetivo es este elemento, cuya acción es `showPopover:` y cuyo título e imagen están ligados a `collapsedRepresentationLabel` y `collapsedRepresentationImage`" (`NSPopoverTouchBarItem.h:29-32`). Su ancho es el del `NSButton` por omisión de AppKit: texto + el relleno del estilo de botón de la Touch Bar. **Ese relleno no está en el código de MTMR ni en la cabecera.**
- **Lo medido [FOTO]:** "🟧 Claudes ▸" 110 pt, "🟦 Control ▸" 110 pt, "🟪 Capturas ▸" 128 pt (biseles de 108, 108 y 126). El texto a 15 pt mide 92, 87 y 99 pt (AppKit). La estimación de la v1 (texto + 34 pt = 126, 121 y 133) se pasaba por 16, 11 y 5 pt: justo los 32 pt de diferencia entre los 1031 pt de `DISENO-COLOR.md` y los 999 pt de la foto. Los tres biseles resultan 6 × 18, 6 × 18 y 7 × 18 pt: una coincidencia de dos valores (¿el botón sube a múltiplos de 18 pt?); no sirve para predecir otros títulos.
- **Lo probado [PROBADO]** (`herramientas/arnes-flecha.swift`: misma clase y misma secuencia de llamadas que MTMR, en un programa aparte): en un proceso normal el botón mide 86, 81 y 92 pt, no 110, 110 y 128 (otra fuente y otro estilo que dentro de la Touch Bar). Por eso un programa aparte **no sirve para predecir** el ancho natural de un `▸`; solo se mide en la barra real.
- **`width` en un `▸` sí se aplica [PROBADO].** `DISENO-COLOR.md` decía que no, "por lectura" (que se aplicaba antes de que existiera el botón). El programa de prueba lo desmiente: `item.view` ya existe al crear el `NSPopoverTouchBarItem` (clase privada `NSPopoverTouchBarItemButton`, antes de poner el título), y `view?.widthAnchor.constraint(equalToConstant: 200)` con el orden de MTMR (ancho primero, título después) deja el botón en exactamente 200 pt, igual que con el orden contrario. En la barra real [SIN PROBAR]. La v2 pone `width` 110, 110 y 128 en los tres `▸` de la barra principal: son los valores medidos, así que si MTMR lo aplica queda igual de ancho y si no, el botón mide lo mismo por sí solo.
- Para la v3: con `width` explícito en cada `▸` ya no hace falta estimar nada; el único dato que hay que medir en la foto es el ancho **natural mínimo** de cada título nuevo (no bajar de él, porque el texto se cortaría).

### 5.6 El modelo de la barra principal, medido en la foto real

| Concepto | Valor | Fuente |
|---|---|---|
| Inicio del primer botón | x = 0 pt | [FOTO] |
| Bisel visible de un botón | `width` − 2 pt (1 pt de margen por lado) | [FOTO] |
| Entre botones a la izquierda | 8 pt de separación = 10 pt visibles | `BasicView.swift:29` + [FOTO] |
| Entre botones del centro | 1 pt de separación = 3 pt visibles | `ScrollViewItem.swift:9` + [FOTO] |
| Dónde empieza el centro | 8 pt después del último botón de la izquierda; no se centra | [FOTO] |
| Fin de la v1 | último marco en 999 pt; 87 pt negros | [FOTO] |
| Suma de la v1 con los `▸` reales | 48+124+110+100+110+128+68 = 688; + 7 × 8 = 744; centro 40+40+40+132 + 3 × 1 = 255; total 999 | cuenta |

La cuenta cuadra con la foto al punto (999), así que el modelo sirve para sumar; lo que sigue sin medirse es la separación entre botones de un panel.

## 6. Hallazgo extra: un botón con solo un emoji sale vacío (causa y arreglo)

Visto en la foto del dueño del panel Capturas: los botones de 40 pt con solo un emoji (`📋`, `📋`, `🎨`) salían vacíos, y `vista.swift` los pintaba bien. **Causa [CÓDIGO + PROBADO]:** `defaultTouchbarAttributedString` (`CustomButtonTouchBarItem.swift:334-340`) fija la alineación con `NSRange(location: 0, length: count)` (`:337`). `count` cuenta caracteres (un emoji = 1), pero el `NSString` mide en unidades UTF-16 (un emoji = 2): el rango parte el par sustituto por la mitad y el emoji se dibuja como el glifo de "carácter faltante" (el programa de prueba, `herramientas/prueba-emoji.swift`, saca los mismos 398 píxeles para `📋`, `🔒`, `🎨`, `😀` y `😴`, que es un glifo único, y los de cada emoji de verdad con el rango corregido). Afecta a todo título que **sea** o **termine en** un emoji fuera del plano básico (`📋`, `🔒`, `🎨`, `😴`; no a `✋` ni `⚠`). Un título que empieza con el emoji y sigue con texto (`📋 Área`) sale bien.

Arreglos: (1) un ícono PNG de 48×48, que es lo que usa la v2 en esos cuatro botones (`🔒` de Control; `📋`, `📋` y `🎨` de Capturas); (2) añadir un espacio de ancho cero tras el emoji (`"📋​"`): [PROBADO] con el mismo programa (da los píxeles del emoji real) y [SIN PROBAR] en la barra, por eso no se usó en la v2.

## 7. Qué no se pudo probar

- Cualquier cosa que solo se vea con la barra real: el ancho útil exacto, qué pasa al pasarse, la separación entre botones de un panel, el `width` de los `▸`, el recorrido con el dedo de la zona central.
- No se mandó ningún evento a Spotify ni se abrió: las unidades de `duration of current track` no se pudieron comprobar (ver `DISENO-V2.md`).
