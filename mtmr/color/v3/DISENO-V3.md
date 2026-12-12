# Touch Bar v3: botones que cambian según la app (diseño)

Fecha: 2026-10-27. Fase 1, solo papel: no hay preset ni guiones nuevos, y no se tocó MTMR, `~/Library/Application Support/MTMR/`,
`instalador/`, el vigía, los permisos ni nada de `v2/`. Base: la v2 revisión 2 aplicada hoy a las 09:35 (`items-v2.json`
`2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b`, comprobado con `shasum`).

Marcas: **[VERIFICADO]** comprobado o medido hoy en esta Mac, en procesos aparte y sin tocar la barra; **[CÓDIGO]** lo dice el
código de MTMR 0.27 citado en los documentos previos; **[SIN PROBAR]** solo se sabe con la barra puesta; **SUPUESTO n** valor
elegido para avanzar, con el efecto de moverlo (lista en §4.1). El CPU va en ms de CPU por segundo (× 0.1 = % de un núcleo).

## 1. Resumen

1. Tres "ranuras" nuevas cambian según la app al frente. Terminal: `/clear` · `Cierre` · ir a Chrome. Chrome: `📋 Área` · `Insta` · ir a Terminal. Cualquier otra: `📋 Área` · `Chrome` · ir a Terminal.
2. Ocupan el tramo de 532 a 743 pt que hoy usan Capturas ▸ y Forzar; el resto de la barra principal no se mueve. Capturas ▸ pasa a Control ▸, Forzar a Control ▸ Más ▸, y `/effort`, `/model` y `Opus 5.5` entran al panel Claudes.
3. Cada ranura es un botón de AppleScript que cada 1 s pregunta `path to frontmost application` (0.72 ms, sin permisos ni procesos [VERIFICADO]). Al tocar, `acciones.sh` decide con la app real de ese momento.
4. Anchos fijos: la barra y los cinco paneles suman 1085 pt cada uno (cuentas en §3).
5. Contador: cada toque guarda la acción, la app, ok o fallo y el permiso que faltó (≈ 50 ms de CPU, en segundo plano); la app al frente se guarda al cambiar (≈ 65 ms).
6. CPU medido hoy con la v2 y la Mac sin usar: 3.72 % de un núcleo (MTMR 1.61 + sus Python 2.12) [VERIFICADO]. v3 estimada en ese estado: 3.33 %, o 2.44 % con P-1 (sin Python con la pantalla bloqueada). En uso: 4.1 → 3.8 % (con 60 cambios de app por hora, valor de ejemplo). Las ranuras cuestan casi lo que se ahorra en los Python.
7. Cinco botones o variantes van con SUPUESTO; el contador los pone a prueba 14 días.
8. Falta probar en vivo: separación de los paneles, varias instancias de Chrome, el perfil de `Insta`, el atraso de las etiquetas y el CPU real (§8.3).

## 2. Cómo cambia según la app al frente con MTMR 0.27

**Lo que MTMR no hace [CÓDIGO].** No tiene barras por app ni una clave por app en el JSON (`RESPUESTAS-MTMR.md:14`). Al cambiar de app solo
muestra u oculta la misma barra y no recarga el preset (`:41-42`). Queda el camino (a) de `RESPUESTAS-MTMR.md:28,43`: botones de
AppleScript que preguntan la app al frente, cambian su texto o su ícono y despachan la acción según esa app.

| Pieza | Cómo funciona | Evidencia |
|---|---|---|
| Quién pregunta | Cada ranura es un `appleScriptTitledButton` con `width` fijo y `refreshInterval` 1. MTMR compila el guion una vez, lo repite con `asyncAfter` en una cola serie que comparten todos los guiones, y las `property` guardan su valor | `DISENO-COLOR.md:28-31,38` [CÓDIGO] |
| Cómo sabe la app | `POSIX path of (path to frontmost application)` (Standard Additions). Corre dentro de MTMR, no lanza procesos y no pidió permisos. Modo `terminal` si la ruta termina en `/Terminal.app/`; `chrome` si termina en `/Google Chrome.app/` (cualquier instancia); `otra` en todo lo demás o si la pregunta falla | [VERIFICADO] en `osascript` aparte: devolvió `/System/Applications/Utilities/Terminal.app/` |
| Cuánto cuesta | El guion completo de una ranura: 0.72 ms de CPU (3 corridas de 3000: 0.727, 0.723 y 0.717 ms) más 0.06 ms en `launchservicesd` (0.18 s ÷ 3000); 1.0 ms de reloj. Preguntar sola la ruta dio 0.74 a 0.84 ms. Después, MTMR gasta 0.91 ms por refresco aunque el texto no cambie | [VERIFICADO]; `rev-2/DISENO-V2.md:184,188` |
| Cada cuánto | 1 s. La etiqueta se atrasa hasta 1 s, más lo que tarde la cola compartida (un Python del muñequito la detiene ~56 ms) | `rev-2/DISENO-V2.md:228` |
| Con una app no prevista | Muestra el contenido "otra". Nunca devuelve texto vacío: un `""` encoge el botón a 0 pt y deja negro | `RESPUESTAS-MTMR.md:58` |
| Al tocar | El preset llama `acciones.sh ranura N barra`. El script lee la app real con `lsappinfo`, que no manda eventos (como `frente_bundle`, `v2/acciones.sh:234-238`), y corre la acción de esa app aunque la etiqueta vaya atrasada | — |
| Candado de lo que escribe | `/clear` y `Cierre` solo escriben si Terminal está al frente **y** el archivo de modo dice `terminal` desde hace 1.5 s o más (SUPUESTO 8), además de las revisiones de la v2: pestaña de Claude viva y sesión que no "te necesita" (`v2/acciones.sh:254-332`). Si no, avisa "Acabas de cambiar de app: vuelve a tocar." y no escribe nada | — |
| Archivo de modo | `/tmp/touchbar-<uid>/modo`, en la carpeta 700 de la v2 (`v2/acciones.sh:29,111`). Lo escribe la ranura 3 dentro de MTMR y solo cuando cambia el modo: 0.61 ms por escritura | [VERIFICADO] (1000 escrituras) |
| App al frente para el contador | La ranura 3, cuando la misma app lleva 3 ejecuciones seguidas (≈ 3 s, SUPUESTO 9) y no es la última que registró, lanza `acciones.sh frente` en segundo plano. Ese guion lee nombre, bundle y pid con `lsappinfo`, guarda el pid si es Chrome y llama `registrar.py app`. Como mucho uno cada 3 s: la regla de la v1 para lo que lanza procesos | `DISENO-COLOR.md:36-37` |
| Íconos | Solo la ranura 3 lleva ícono (`alternativeImages`: `ir-chrome` e `ir-terminal`, PNG 48 × 48) y devuelve U+200B como texto, como los interruptores de la v2. Las ranuras 1 y 2 van solo con texto en los tres modos: no se sabe cómo quita MTMR un ícono cuando la etiqueta siguiente no lo lleva | `DISENO-COLOR.md:14`; `rev-2/DISENO-V2.md:81` [SIN PROBAR] |
| Sin moverse | Con `width` fijo, cambiar texto o ícono no mueve ningún botón | `RESPUESTAS-MTMR.md:57` [CÓDIGO] |

**Qué hace cada ranura al tocarla** (las alternativas medidas y descartadas están en §8.1):

| Ranura | Terminal al frente | Chrome al frente | Otra app |
|---|---|---|---|
| 1 | `claude-clear` (con candado) | `cap-area-portapapeles` (⌃⇧⌘4) | `cap-area-portapapeles` |
| 2 | `claude-cierre` (con candado) | `sitio-instagram` | `ir-chrome` |
| 3 | `ir-chrome` | `ir-terminal` | `ir-terminal` |

- `ir-terminal`: `open -b com.apple.Terminal`, sin permisos.
- `ir-chrome`: activa la última instancia de Chrome que estuvo 3 s al frente (el pid que dejó `frente`) con System Events, permiso que la v2 ya pide para `/clear`. Si esa instancia ya no existe: `open -b com.google.Chrome` [SIN PROBAR con varias instancias abiertas].
- `sitio-instagram`: `open -na "Google Chrome" --args --profile-directory=<perfil> https://www.instagram.com/`, con el perfil personal fijado al construir. La fase 2 lo lee de `Local State` (solo `profile.info_cache`). Nunca abre en la instancia de trabajo, en la de automatizaciones ni en un perfil de trabajo. Sin perfil fijado avisa y no hace nada [SIN PROBAR].
- `claude-clear` y `claude-cierre`: los de la v2. `claude-effort`, `claude-model` y `claude-opus` escriben `/effort`, `/model` y `/model claude-opus-5-5`, y se niegan si la sesión trabaja (SUPUESTO 7).

Bocetos (la fase 2 los arma con las rutas y el uid reales, y los valida). La ranura 1 solo hace `set t to "📋 Área"`, cambia a
`"/clear"` si la ruta termina en `/Terminal.app/` (dentro de un `try`) y devuelve `t`; la ranura 2 es igual, con sus tres textos.
El de la ranura 3 compila con `osacompile` y se probó en un arnés aparte, 5 ejecuciones seguidas: ícono solo en la primera, archivo
de modo escrito, registro una sola vez a la tercera, y sin error ni archivo cuando falta la carpeta [VERIFICADO].

```applescript
-- Ranura 3: ícono de la app a la que lleva; escribe el modo al cambiar y pide registrar la app tras 3 ejecuciones (corre cada 1 s).
property puesto : ""
property escrito : ""
property ruta0 : ""
property seguidas : 0
property registrada : ""
set ruta to ""
try
	set ruta to POSIX path of (path to frontmost application)
end try
set modo to "otra"
if ruta ends with "/Terminal.app/" then set modo to "terminal"
if ruta ends with "/Google Chrome.app/" then set modo to "chrome"
if modo is not escrito then
	set f to POSIX file "/tmp/touchbar-UID/modo"
	try
		set h to open for access f with write permission
		set eof h to 0
		write modo to h as «class utf8»
		close access h
		set escrito to modo
	on error -- carpeta aún sin crear o escritura fallida: cierra el archivo y reintenta en la siguiente ejecución
		try
			close access f
		end try
	end try
end if
if ruta is ruta0 then
	set seguidas to seguidas + 1
else
	set ruta0 to ruta
	set seguidas to 1
end if
if seguidas is 3 and ruta is not registrada then
	set registrada to ruta
	try
		do shell script "/bin/sh RUTA/v3/acciones.sh frente >/dev/null 2>&1 &"
	end try
end if
set icono to "ir-terminal"
if modo is "terminal" then set icono to "ir-chrome"
if icono is puesto then return character id 8203
set puesto to icono
return {character id 8203, icono}
```

## 3. Barra principal y paneles

### 3.1 Barra principal (1085 pt)

Modelo comprobado en una foto de la barra real con la v2 (la foto no se incluye): 13 botones; bisel = `width` − 2;
8 pt entre botones a la izquierda (10 visibles); 1 pt en el centro (3 visibles); 1 pt negro en cada orilla, que es el margen del
bisel y no un hueco; ⏮ empieza en 744 y el progreso termina en 1085 [VERIFICADO].

| # | Marco (pt) | Ancho | Terminal al frente | Chrome al frente | Otra app | Refresco |
|---|---|---|---|---|---|---|
| 1 | 0–48 | 48 | esc | = | = | — |
| 2 | 56–180 | 124 | muñequito; toque: ir a quien te necesita | = | = | 0.5 s; Python cada **10 s** (antes 5) |
| 3 | 188–298 | 110 | 🟧 Claudes ▸ | = | = | — |
| 4 | 306–406 | 100 | RAM OK / Liberar | = | = | 1 s; `ram.py` cada **30 s** (antes 10) |
| 5 | 414–524 | 110 | 🟦 Control ▸ | = | = | — |
| 6 | 532–608 | 76 | `/clear`: escribe /clear | `📋 Área`: captura al portapapeles | `📋 Área` | 1 s |
| 7 | 609–683 | 74 | `Cierre`: escribe "kit de cierre" | `Insta`: abre Instagram en tu perfil personal | `Chrome`: ir a Chrome | 1 s |
| 8 | 684–743 | 59 | ícono `ir-chrome` (globo): ir a Chrome | ícono `ir-terminal`: ir a Terminal | ícono `ir-terminal` | 1 s; escribe el modo y registra la app |
| 9 | 744–784 | 40 | ⏮ | = | = | — |
| 10 | 785–825 | 40 | −10 s | = | = | — |
| 11 | 826–866 | 40 | ⏯ | = | = | — |
| 12 | 867–907 | 40 | +10 s | = | = | — |
| 13 | 908–948 | 40 | ⏭ | = | = | — |
| 14 | 949–1085 | 136 | progreso "1:47 ▮▮▮▮▯▯▯▯" | = | = | 0.7 s |

**Suma.** Izquierda: 48 + 124 + 110 + 100 + 110 = 492, más 5 × 8 = 40 (4 entre botones y 1 antes del centro) = 532. Centro:
76 + 74 + 59 + 5 × 40 + 136 = 545, más 8 × 1 = 553. Total: 532 + 553 = **1085**. Los botones 1 a 5 y 9 a 14 quedan en el mismo
lugar que hoy; solo cambia el tramo 532–743, que hoy ocupan Capturas ▸ (532–660) y Forzar (668–736).

**Holgura** (`width` − contenido; mínimo 17 pt, meta 19, regla de `v2/herramientas/validar_v2.py:38`): "/clear" 76 − 37.91 = 38.1;
"📋 Área" 76 − 56.49 = 19.5; "Cierre" 74 − 41.53 = 32.5; "Insta" 74 − 33.10 = 40.9; "Chrome" 74 − 54.13 = 19.9; ícono 59 − 24 = 35.
Los anchos de texto se midieron hoy con AppKit a 15 pt, la letra de MTMR [VERIFICADO]; la misma medida da 91.36 pt para
"🟧 Claudes ▸", que cuadra con los 92 de `RESPUESTAS-MTMR.md:93`.

**Orden.** `/clear`, lo único que borra, va junto a Control ▸, con 10 pt visibles de separación. Ir a la otra app, lo que más se
tocará, va al final, junto a ⏮, y nunca junto a `/clear`. Sugerencia de color: las tres ranuras con un mismo fondo, distinto del
verde de la música y de los ▸, para que se lea "estas cambian".

### 3.2 Paneles

`esc` y `✕` van primero en todos (el `✕` mide siempre 30 pt: `rev-2/DISENO-V2.md:76`). Separación entre botones de un panel:
**s_p = 8 pt (SUPUESTO 1)**, la de la v2; hoy se está midiendo con `herramientas/grabar-cuadros.sh`. Los paneles no cambian según
la app: sus botones solo corren mientras el panel está abierto (`rev-2/DISENO-V2.md:243`).

**🟧 Claudes ▸** (9 botones)

| # | Ancho | Muestra y hace | Refresco |
|---|---|---|---|
| 3-6 | 176 c/u | lugares 1 a 4: una sesión de Claude; toque: ir a su pestaña | 0.5 s; Python cada 3 s, solo abierto |
| 7 | 76 | `/effort`: abre el selector | — |
| 8 | 78 | `/model`: abre el selector | — |
| 9 | 85 | `Opus 5.5`: escribe `/model claude-opus-5-5` | — |

Suma: 48 + 30 + 4 × 176 + 76 + 78 + 85 = 1021, más 8 × s_p = 64: **1085**. Holgura: 76 − 42.19 = 33.8; 78 − 46.66 = 31.3; 85 − 61.68 = 23.3.
Salen `/clear` y `Cierre`: pasan a la barra principal y quedan a un toque con Terminal al frente. Decisión del dueño, porque
en la v2 estaban en este panel: si los quiere en los dos lugares, los lugares bajan de 176 a 150 pt (esc y ✕ 78,
/effort 62, /model 66, Opus 5.5 81, /clear 57, Cierre 61: 1085 − 10 × 8 − 78 − 62 − 66 − 81 − 57 − 61 = 600 = 4 × 150).

**🟦 Control ▸** (12 botones; se agrega Capturas ▸)

| # | Ancho (v2) | Muestra y hace | Refresco |
|---|---|---|---|
| 3, 4 | 52 (72) | luz del teclado − y + | — |
| 5 | 52 (72) | silencio (ícono) | — |
| 6 | 115 (135) | Oscuro, con luz | 3 s, solo abierto |
| 7 | 99 (115) | Wi-Fi, con luz | 3 s |
| 8 | 130 (150) | Despierto, con luz | 3 s |
| 9 | 52 (72) | candado (ícono) | — |
| 10 | 120 | 🟩 Música ▸ | — |
| 11 | 119 | Más ▸ | — |
| 12 | 128 (nuevo) | 🟪 Capturas ▸ | — |

Suma: 48 + 30 + 3 × 52 + 115 + 99 + 130 + 52 + 120 + 119 + 128 = 997, más 11 × 8 = 88: **1085**. Holgura: íconos 52 − 24 = 28;
Oscuro 115 − 78.5 = 36.5; Wi-Fi 99 − 65.4 = 33.6; Despierto 130 − 95.7 = 34.3 (contenido = ícono 24 + 5 pt + texto; los 5 pt salen
del "RAM OK" de la v2: 100 − 14 − 24 − 57.28 = 4.7). Capturas ▸ mide 128 pt en la barra principal [VERIFICADO hoy en la foto de
la v2: bisel de 533 a 659]; dentro de un panel está [SIN PROBAR].

**🟩 Música ▸** (dentro de Control): igual que la v2: 965 + 15 × 8 = **1085** (`rev-2/DISENO-V2.md:72`).

**Más ▸** (dentro de Control; 11 botones; se agrega Forzar)

| Botón | Ancho (v2) | Holgura |
|---|---|---|
| Mission Control | 127 (136) | 127 − 106.35 = 20.7 |
| 🚀 Launchpad | 122 (131) | 21.0 |
| 🖥 Escritorio | 110 (119) | 20.3 |
| 🌌 Protector | 110 (119) | 20.9 |
| 🌑 Apagar pantalla | 153 (162) | 20.9 |
| 😴 Dormir | 92 (101) | 20.3 |
| 😀 Emoji | 82 (91) | 19.9 |
| Forzar (nuevo) | 64 | 64 − 43.83 = 20.2 |
| ⏏ Salir (sigue al final) | 67 (76) | 19.4 |

Suma: 48 + 30 + 127 + 122 + 110 + 110 + 153 + 92 + 82 + 64 + 67 = 1005, más 10 × 8 = 80: **1085**. Cada texto cede 9 pt
(8 × 9 = 72 = Forzar 64 + una separación de 8).

**🟪 Capturas ▸** (ahora dentro de Control): igual que la v2: 989 + 12 × 8 = **1085** (`rev-2/DISENO-V2.md:74`).

**Si s_p no es 8.** Cada pt de más corre el final de un panel n − 1 pt (Claudes 8, Control 11, Más 10, Capturas 12, Música 15) y,
si se pasa, el sistema esconde botones enteros (`RESPUESTAS-MTMR.md:84`). Lo absorben los botones con más holgura: lugares en
Claudes; Oscuro, Wi-Fi, Despierto e íconos en Control (83 pt sobre 19, alcanza hasta s_p = 15). Más ▸ es el más justo: con el
mínimo de 17 aguanta hasta s_p = 11; si sale mayor, Forzar regresa a Control ▸.

## 4. De dónde salió la elección de botones

La elección y el orden de los botones salieron de un análisis del uso de la Mac del autor (apps, sitios y comandos de Claude
Code) que no se incluye en este repo, porque son datos personales. Lo que sí viene es el mecanismo para que cada quien decida con
sus propios datos: el contador de toques (§5) y el reporte de `uso/revisar-uso.py`, que a los 14 días propone quitar lo que no se
toca y arreglar lo que falla. Los botones que dependen de un supuesto están en §4.1.

### 4.1 SUPUESTOS y el efecto de moverlos

| # | Qué se supuso | Si se quita o se mueve |
|---|---|---|
| 1 | Separación de 8 pt en los paneles (la de la v2; se mide hoy) | cada pt de más corre el final n − 1 pt y puede esconder botones (§3.2) |
| 2 | Control ▸ se usa, aunque no tiene dato propio | sus 9 botones y 3 paneles se quedan sin lugar: no se quita |
| 3 | La mayoría de las imágenes que se pegan en Claude salen de capturas al portapapeles | R1 en Chrome muestra otro sitio (por ejemplo `Gmail`) |
| 4 | Abrir un sitio fijo desde la barra (Instagram, en el preset armado) se usa lo bastante para tener ranura | R2 en Chrome muestra otro sitio (`--chrome-ranura2 Gmail`) |
| 5 | Desde otras apps también vas a Chrome | R2 en otras apps repite `📋 Área` |
| 6 | Forzar hace falta en una emergencia | queda ⌘⌥Esc del sistema |
| 7 | `/effort`, `/model` y `Opus 5.5` se niegan si Claude trabaja (un comando en cola podría llegar como texto) | si se permiten, quedan en cola |
| 8 | Candado de 1.5 s = refresco de 1 s + 0.5 s | menos: puede escribir con una etiqueta vieja; más: más "vuelve a tocar" |
| 9 | La app se registra tras 3 s al frente | las rachas de menos de 3 s no cuentan y cada racha empieza ≈ 3 s tarde |
| 10 | Guardar un toque en SQLite cuesta ≈ 3 ms (se midió sin base: 40–41 ms) | ± 3 ms por toque |
| 11 | El factor 2.12 de hoy (MTMR real ÷ modelo) vale para el refresco de las ranuras | con factor 1, las ranuras cuestan 0.5 % y no 0.8 % |

## 5. Contador de toques (`uso/registrar.py`)

**Cómo llama cada botón.** Todos los botones que pasan por `acciones.sh` llevan como último argumento su lugar (`barra`, `claudes`,
`control`, `musica`, `mas` o `capturas`). Al terminar la acción, `acciones.sh` corre en segundo plano (como en `datos/LEEME.md:50`,
pero con el nombre de la app en vez de `-`):

`/usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python ~/touchbar/uso/registrar.py toque "<botón>" "<app>" ok|fallo [permiso] >/dev/null 2>&1 &`

- `<botón>` = acción ya resuelta + argumento + lugar: `claude-clear.barra`, `sitio-instagram.barra`, `musica-saltar:-10.musica`,
  `ir-lugar:2.claudes`. El toque del progreso se registra como `musica-progreso.barra`, para no mezclarlo con ⏯. Caben letras,
  números y `. _ : + -`, hasta 40 caracteres (`uso_nucleo.py:192-198`).
- `<app>` = nombre de la app al frente que da `lsappinfo` (el mismo que usa `acciones.sh` para despachar).
- `ok|fallo` y `permiso`: el aviso de `acciones.sh` ya distingue Automatización (-1743) y Accesibilidad (-1719, 1002); los demás
  fallos (candado, "te necesita", pestaña que no es de Claude) quedan como fallo sin permiso.
- Cambios de app: los registra `acciones.sh frente` con `registrar.py app "<nombre>"` (§2). `datos/LEEME.md:41` pensaba ponerlo en
  el muñequito; va en la ranura 3 porque ya sabe la app al frente y el muñequito tendría que preguntarla cada 0.5 s.
- Sin "sigo aquí" cada 60 s: cada racha cuenta hasta la siguiente con tope de 30 min (`uso_nucleo.py:553`).
- No se cuentan, porque no pasan por `acciones.sh`: esc, ✕, los ▸, la luz del teclado y ⏏ Salir.

**Qué guarda y qué nunca.** `toques`: hora, botón, app, ok y permiso. `app_al_frente`: hora, app y "hasta" (`datos/LEEME.md:21-22`).
Nunca títulos de ventanas, direcciones, texto escrito, pestañas ni sesiones: `lsappinfo` da el nombre de la app, no el de la
ventana, e `Insta` se guarda como `sitio-instagram`, sin URL. Un nombre con un término de la empresa se guarda como `empresa` y uno
que parezca ruta, como `otra` (`uso_nucleo.py:184-212`). Si se borra `datos/`, el registro se apaga y la barra sigue igual
(`datos/LEEME.md:76-79`).

**Cuánto cuesta [VERIFICADO, sin escribir nada: `TB_USO_DATOS` apuntando a una carpeta que no existe].** `registrar.py toque` sin
base: 41 y 40 ms de CPU (2 × 20 corridas); `sh -c`: 5.5 ms; un par de lecturas de `lsappinfo`: 15.5 ms. Un toque: 5.5 + 41 + ≈ 3
de SQLite (SUPUESTO 10) ≈ **50 ms**, después de la acción y sin retrasarla. Un cambio de app: 5.5 + 15.5 + 44 ≈ **65 ms**.

**Cómo se revisa.** `/usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python ~/touchbar/uso/revisar-uso.py --preset ~/touchbar/mtmr/color/v3/universo-v3.json --dias 14`

- `--preset` es obligatorio: sin él revisa la v1 (`revisar-uso.py:354`), y el preset de la v3 solo diría `ranura`. `universo-v3.json`
  lista cada nombre resuelto como `["…/acciones.sh", "<botón>"]`, el formato que lee `revisar-uso.py:74-97`; la fase 2 lo genera
  de la misma tabla que el preset.
- A los 14 días propone quitar lo que tenga 0 toques (menos las emergencias como Forzar) y arreglar lo que falle 25 % o más con 3
  toques o más (`revisar-uso.py:25-27,119-170`).
- Tres preguntas que contesta en dos semanas (`sqlite3 -readonly`, `datos/LEEME.md:69-70`): ¿uso las ranuras? (toques por botón);
  ¿cuántos de mis cambios de app hago con la ranura 3? (toques `ir-*` contra filas de `app_al_frente`); ¿me estorba el candado?
  (fallos de `claude-clear` y `claude-cierre`).
- Opcional, decisión del dueño: `registrar.py claudes` cada 10 min desde el muñequito (`datos/LEEME.md:42`; +0.08 ms/s). Guarda
  cuántas sesiones hay por ámbito y estado, contando las de trabajo solo como número bajo `empresa`. Por eso va apagado.

## 6. CPU

### 6.1 Medido hoy con la v2

Método nuevo, solo lectura: `proc_pid_rusage` de MTMR (`rusage_info_v2`: `ri_user_time`, `ri_system_time`, `ri_child_user_time`,
`ri_child_system_time`; en este Intel, 1 tic = 1 ns) en ventanas de 30 s. Da MTMR y, aparte, los procesos que MTMR esperó: los Python
del muñequito y del guardián, y los `sh` y `osascript` de los toques. Hoy, entre las 11:00 y las 11:15, con la v2 rev-2, la pantalla
bloqueada (`loginwindow` al frente, 1,317 s sin teclado ni trackpad), en batería, con `caffeinate` activo y Spotify cerrado [VERIFICADO]:

| Ventana de 30 s | MTMR | Hijos | Suma |
|---|---|---|---|
| 1 | 1.65 % | 1.66 % | 3.31 % |
| 2 | 1.56 % | 2.29 % | 3.84 % |
| 3 | 1.61 % | 2.40 % | 4.01 % |
| Promedio | 1.61 % | 2.12 % | **3.72 %** |

Contra el modelo de la v2 para ese estado (7.6 ms/s en MTMR y 20.1 de Python): MTMR real = 16.1 ÷ 7.6 = 2.12 veces el modelo (la v2
ya decía "cercano a 2", `rev-2/DISENO-V2.md:183`); hijos = 21.2 ÷ 20.1 = 1.05. Con nadie usando la Mac, la barra gasta casi lo
mismo que en uso (3.7 contra ≈ 4.1 %, §6.4): de ahí sale P-1.

### 6.2 Piezas (ms de CPU por segundo, método de `rev-2/DISENO-V2.md` §6)

| Pieza | v2 | v3 | Cuentas |
|---|---|---|---|
| Python del muñequito | 11.2 | 5.6 | 56.1 ms por corrida (`rev-2/DISENO-V2.md:228`) ÷ 5 s y ÷ 10 s |
| Python del guardián | 8.9 | 3.0 | 88.5 ms por corrida (`:229`) ÷ 10 s y ÷ 30 s = 2.95 |
| Python, total | 20.1 | 8.6 | 11.22 + 8.85 = 20.07; 5.61 + 2.95 = 8.56 (−11.5) |
| 3 ranuras cada 1 s, en MTMR | — | 4.9 | 3 × (0.72 + 0.91) |
| 3 ranuras, en `launchservicesd` | — | 0.2 | 3 × 0.06 |
| Etiquetas que cambian (60 cambios/h, valor de ejemplo) | — | 0.1 | 3 × (2.6 − 0.91) × 60 ÷ 3600 = 0.085; archivo de modo 0.61 × 60 ÷ 3600 = 0.010 |
| Registro de la app (cambiando de app) | — | 1.1 | 65 × 60 ÷ 3600 = 1.08 (cota alta: las rachas de menos de 3 s no se registran) |
| Toques | — | 0.06 | 50 ms × 100 toques al día ÷ 86,400 |

Muñequito (3.8 listo o trabajando, 5.4 urgente), guardián (1.0 en ok, 2.6 en rojo) y música (4.6 sonando, 2.8 en pausa o cerrada)
quedan igual en MTMR (`rev-2/DISENO-V2.md:200-207`). Lo que cuestan tus dos cambios: el chip tarda hasta 30 s en cambiar de color y
el muñequito hasta 10 s en ver un cambio de sesión (`rev-2/DISENO-V2.md:255-256`).

### 6.3 Antes y después (modelo)

| Estado de la barra principal | v2 | v3 | Cuentas de la v3 |
|---|---|---|---|
| Reposo (listo, memoria ok, música en pausa o cerrada) | 27.7 = 2.8 % | **21.3 = 2.1 %** | 3.8 + 1.0 + 2.8 + 4.9 + 0.2 + 8.6 |
| Trabajando, música sonando, cambiando de app | 29.5 = 3.0 % | **24.3 = 2.4 %** | 3.8 + 1.0 + 4.6 + 4.9 + 0.2 + 0.1 + 8.6 + 1.1 |
| Te necesita o error, sonando, cambiando | 31.1 = 3.1 % | **25.9 = 2.6 %** | 5.4 + 1.0 + 4.6 + 5.2 + 8.6 + 1.1 |
| Todo a la vez (memoria en rojo) | 32.7 = 3.3 % | **27.5 = 2.75 %** | 5.4 + 2.6 + 4.6 + 5.2 + 8.6 + 1.1 |

Los valores de la v2 son los de `rev-2/DISENO-V2.md:238-241`. Ahorro: 6.4 ms/s en reposo y 5.2 en los demás.

### 6.4 Con las cifras reales de hoy

| Pantalla bloqueada, Spotify cerrado | MTMR | Hijos y otros | Suma |
|---|---|---|---|
| v2, medida | 1.61 % | 2.12 % | 3.72 % |
| v3, ranuras cada 1 s | 1.61 + 0.80 = 2.41 % | 0.90 + 0.02 = 0.92 % | **3.33 %** |
| v3 con P-1 | 2.41 % | 0.03 % | **2.44 %** |
| v3, ranuras cada 2 s | 1.61 + 0.40 = 2.01 % | 0.90 + 0.01 = 0.91 % | 2.92 % |
| v3 cada 2 s y P-1 | 2.01 % | 0.02 % | 2.03 % |

Cuentas: ranuras reales 3 × (0.72 + 0.91 × 2.12) = 3 × 2.649 = 7.95 ms/s = 0.80 %, y la mitad cada 2 s. Hijos 2.12 % × 8.56 ÷ 20.07 =
0.90 %. `launchservicesd` 0.02 % (0.01 cada 2 s). **P-1** (propuesta, no la pediste): el muñequito y el guardián revisan
`path to frontmost application` antes de lanzar su Python y no lo lanzan si al frente está `loginwindow` o el protector de pantalla;
cuesta 0.78 ms cada 10 s y cada 30 s = 0.10 ms/s. Al desbloquear, el muñequito se pone al día en 10 s como mucho. La alarma de swap
por hora es aparte y no cambia.

**En uso** (trabajando, música, cambiando de app): v2 ≈ 9.4 × 2.12 + 20.07 × 1.05 = 19.9 + 21.1 = 41.0 ms/s = **4.1 %**; v3 ≈ 19.9 +
7.95 + 0.24 + 9.0 + 0.18 + 1.08 = 38.35 ≈ 38.4 = **3.8 %**; con ranuras cada 2 s, 38.4 − 4.0 − 0.1 = 34.3 = **3.4 %**. P-1 no ayuda en uso. Decisión del dueño:
ranuras cada 1 s (cambian casi al instante) o cada 2 s (hasta 2 s de atraso y candado de 2.5 s, −0.4 puntos).

### 6.5 Cómo medirlo en vivo

1. `sh ~/touchbar/mtmr/color/v2/herramientas/muestrear_mtmr.sh`: solo MTMR, con `ps`, 4 ventanas de 30 s.
2. `v3/herramientas/muestrear_v3.py` (lo escribe la fase 2; unas 30 líneas, solo lectura): el método de 6.1, MTMR e hijos.
3. Lo que corre en segundo plano (registro de la app y toques) no sale en los hijos: se cuenta con la base (filas de la hora en
   `app_al_frente` y `toques`) × 65 y × 50 ms.
4. Comparar en el mismo estado que hoy (bloqueada y Spotify cerrado: 3.72 %) y en una hora en uso. Regla de la v2: si queda más de
   0.3 puntos arriba de lo estimado, ranuras a 2 s o regresar (`rev-2/LEEME.md:57`).

## 7. Variante con la zona de un dedo (O1)

Experimento aparte que no se incluye en este repo (necesita una MTMR propia, recompilada con un parche). La v3 no depende de él; sin
O1 todo queda como en §3. Si se hiciera: la zona toma el lugar del progreso (posición 14), con `align: right` para quedar fuera del
centro que se desplaza, y `width` 129: 1085 − 532 (izquierda) − 416 (centro sin progreso: 76 + 74 + 59 + 5 × 40 + 7 × 1) − 8
(separación antes de la derecha) = **129**. Usa el mismo guion de progreso y el mismo intervalo (mismo CPU), y llama
`acciones.sh musica-deslizar <s> barra`, con nombre propio para que el contador la separe de `musica-saltar:-10.barra`.

## 8. Descartado, riesgos y pruebas en vivo

### 8.1 Descartado

| Idea | Dato | Por qué no |
|---|---|---|
| Reescribir `items.json` al cambiar de app (camino b) | decenas de cambios de app por hora | serían decenas de recargas por hora; un JSON a medias tumba MTMR (`RESPUESTAS-MTMR.md:28`); el preset tiene candado y huellas (`rev-2/LEEME.md:55`); cada recarga cierra el panel abierto |
| Lista negra (camino c) | — | es todo o nada: sale la barra de Apple (`RESPUESTAS-MTMR.md:15`); la barra se queda siempre (`instalador/siempre/`) |
| Barra de Spotify | Spotify casi siempre suena en segundo plano | sus controles ya están en todas las apps |
| Preguntar la app con `do shell script` y `lsappinfo` | 15.5 ms por lectura [VERIFICADO] | 20 veces más caro y detiene la cola compartida (`DISENO-COLOR.md:38`) |
| AppleScriptObjC (`NSWorkspace`) | 0.69 a 0.91 ms [VERIFICADO] | no es más barato y corre en la cola de fondo de MTMR |
| System Events | — | un evento de Apple cada segundo, más permiso |
| `va` en la barra | — | un toque aprobaría lo que la sesión esté preguntando (por ejemplo, un push); ahorra 3 teclas. Si se quiere: panel Claudes con doble toque |
| Pegar, pegar imagen, nueva línea, ventana siguiente | — | ya son atajos de 2 teclas: el botón no ahorra pasos |
| `/compact`, Shift+Tab y otros comandos | — | se usaban poco |
| Otros sitios (correo, asistentes, redes, un buscador) | — | no caben en las ranuras; un buscador ya lo hace la barra de direcciones |
| Abrir sitios con AppleScript a Chrome | con varias instancias de Chrome abiertas | el evento puede ir a la instancia equivocada y pide permiso de Chrome; se usa `--profile-directory` |
| Barra por hora | — | cambia por app, no por hora |
| Íconos que van y vienen en una misma ranura | — | no se sabe cómo quita MTMR un ícono [SIN PROBAR]; R1 y R2 van solo con texto |

### 8.2 Riesgos

1. **Etiqueta atrasada hasta 1 s.** Lo que escribe lleva candado de 1.5 s; lo demás actúa sobre la app real.
2. **Toque equivocado.** `Cierre` queda a 3 pt de ir a Chrome. Opción: doble toque para `/clear` y `Cierre` (MTMR tiene `doubleTap`, sin probar en esta barra).
3. **Varias instancias de Chrome.** El modo "chrome" vale para todas; ir a Chrome va a la última que estuvo 3 s al frente [SIN PROBAR].
4. **`Insta` cambia de ventana.** Abre siempre en el perfil personal de la instancia normal, aunque al frente esté la de trabajo o la de automatizaciones: nunca mezcla, pero salta a otra ventana.
5. **Separación de los paneles.** Si s_p sale mayor que 8, los paneles se pasan y el sistema esconde botones enteros (§3.2).
6. **CPU.** Las ranuras cuestan 0.5 a 0.8 %; en uso la v3 queda casi igual que la v2 (§6.4).
7. **P-1** supone que con la pantalla bloqueada queda `loginwindow` al frente: hoy sí (`lsappinfo`) [VERIFICADO], dentro de MTMR [SIN PROBAR].
8. **Paneles que siguen vivos tras el ✕.** Si MTMR no suelta sus botones, el CPU sube cada vez que se abre un panel [SIN PROBAR].

### 8.3 Lo que falta probar en vivo (fase 2, con el dueño)

1. Fotos con Terminal, Chrome y Finder al frente (`screencapture -x -b` + `herramientas/medir_barra.py`): 14 botones, 1 pt negro en cada orilla, ranuras en 532–743 con 3 pt entre biseles, ningún texto cortado.
2. Atraso: `herramientas/grabar-cuadros.sh` mientras cambias 10 veces de app; las tres ranuras cambian en 1 s o menos.
3. `/clear` y `Cierre` antes de 1.5 s de llegar a Terminal: se niegan y avisan; después, escriben.
4. Ir a Chrome con la instancia normal y la de automatizaciones abiertas: llega a la última que usaste.
5. `Insta`: abre en el perfil personal y no toca otras instancias.
6. Paneles Claudes, Control y Más: fotos con `herramientas/foto-paneles.py` y la s_p que se está midiendo hoy.
7. Contador: un toque de cada ranura en los tres modos; `sqlite3 -readonly` muestra el nombre resuelto y la app, sin títulos.
8. CPU en el estado de hoy (3.72 %) y en una hora en uso; con P-1, los hijos caen a casi 0 con la pantalla bloqueada.
9. Abrir y cerrar un panel 20 veces y medir: el CPU vuelve a lo de antes.

## 9. Para la fase 2 y decisiones del dueño

- El script de acciones se llama `v3/acciones.sh`, no `acciones-v3.sh`: `revisar-uso.py:87` solo reconoce rutas que terminan en `/acciones.sh`.
- Archivos: `items-v3.json`, `acciones.sh` (el de la v2 más `ranura`, `frente`, `ir-*`, `sitio-instagram`, `claude-effort|model|opus` y el registro; `forzar` sin `exec`, para que el registro corra), `guiones/`, `iconos/ir-chrome.png` e `ir-terminal.png`, `universo-v3.json`, `herramientas/muestrear_v3.py`, y scripts de actualizar y regresar con huellas, candado y `PAUSA` del vigía, como la rev-2.
- Validar: 1085 pt por barra y panel; ningún guion devuelve `""`; holgura de 19 pt o más; `do shell script` solo detrás de su cuenta de 3 s; guiones compilados con `osacompile`; vistas de los tres modos. Nada se aplica sin el "va" del dueño.

| Decisión del dueño | Opciones | Recomendación |
|---|---|---|
| Refresco de las ranuras | 1 s o 2 s | 1 s; 2 s si el CPU medido pasa de lo estimado |
| P-1, sin Python con la pantalla bloqueada | sí o no | sí: −0.9 puntos con la Mac sin usar |
| `/clear` y `Cierre` en el panel Claudes | fuera o en los dos lugares | fuera |
| `va` | no, o panel Claudes con doble toque | no |
| Chrome, ranura 2 | `Insta` o `Gmail` | `Insta` (la elección del autor); se revisa a los 14 días con el contador |
| `registrar.py claudes` cada 10 min | apagado o encendido | apagado |
| Doble toque para `/clear` y `Cierre` | sí o no | no por ahora; sí si el contador muestra toques por error |
| Nombre de las sesiones en el panel Claudes | la carpeta, como hoy, o "trabajo·<terminal>" cuando la carpeta es de la empresa | "trabajo·<terminal>" (abajo) |

**Hallazgo de la sesión principal (2026-10-27), para la fase 2 y el council.** El panel Claudes muestra en cada lugar la carpeta
de la sesión, recortada a 12 letras (`scripts/claude-barra.py:8-9,153-166`). Las sesiones que corren en la carpeta del repo de la
empresa (también las de modo separado, como la de hoy) muestran ese nombre en la barra [VERIFICADO: los 4 archivos de
`/tmp/claude-estado-<uid>/` dicen esa carpeta]. Regla del dueño en el encargo de la v3: "nada de la empresa entra a la barra".
Propuesta: en la v3, una copia propia de `claude-barra.py` (sin tocar la de `scripts/`, que tiene candado y huella) muestra
"trabajo·<número de terminal>" cuando la carpeta o el ámbito son de la empresa, con el filtro de `uso/uso_nucleo.py`; las demás
carpetas se ven igual que hoy.

## 10. Pedidos del dueño del 2026-10-27 (tarde)

Escrito por la sesión principal. El dueño dio el "va" para seguir ("continúa en donde te hayas quedado… que este touchbar quede
listo con lo que te he dicho"). Los dos se integran a la v3 y pasan por el mismo council; nada se aplica sin su OK.

### 10.1 "Liberar" también cierra procesos que no se usan

Pedido: "modificar el botón de la RAM para que pueda cerrar sub procesos basura pero que cheque que no se están usando".
Hoy `ram.py liberar` abre un diálogo con el swap del día y deja cerrar una de las 3 apps que más pesan, de forma normal y nunca
a la fuerza (`scripts/ram.py:2,13-18,673`). La v3 usa una copia propia, `v3/ram.py` (la de `scripts/` tiene candado y huella).

**Qué se puede recuperar.** En la medición de referencia, lo que más memoria ocupaba eran sesiones de Claude que ya no se
usaban (cientos de MB cada una), no procesos sueltos.

**Qué cuenta como candidato** (solo procesos del usuario; nunca de root, de `/System`, `/usr/libexec`, `/usr/sbin` ni apps de
`/Applications`, que ya cubre la opción de cerrar apps):
1. *Huérfano*: su padre ya murió (PPID 1), no tiene terminal, y es de una familia de trabajo: `node`, `python*`, `ffmpeg`,
   `sh`/`bash`/`zsh` no interactivos, `osascript`, `sleep`, `tail`, `npm`, `npx`, `uv`, `bun`, `deno` o un `claude` sin terminal.
2. *Sesión de Claude sin uso*: un `claude` con terminal cuyo archivo de estado (`/tmp/claude-estado-<uid>/`) dice "listo" y no
   cambia desde hace 12 h o más (parámetro), que no es la pestaña al frente. Cerrarla no borra nada: su conversación queda
   guardada y se retoma con `claude --resume`.

**Nunca son candidatos:** `caffeinate` (alguien lo puso a propósito), MTMR y lo que lanza, el vigía y la alarma de swap, los
hijos de una sesión de Claude viva (son de esa sesión), cualquier proceso con terminal que no sea `claude`, y lo que use CPU.

**Revisión de "no se usa"**, justo antes de enseñar la lista y otra vez justo antes de cerrar: tiempo de CPU sin cambio en una
muestra de 5 s; sin conexiones TCP establecidas (`lsof -a -p <pid> -i TCP -s TCP:ESTABLISHED`); vivo desde hace 10 min o más;
y, para sesiones de Claude, estado y hora del archivo de estado como arriba. Si algo cambió entre la lista y el cierre, ese
proceso se salta y se avisa.

**Cómo se ve.** En el diálogo de "Liberar" aparece una opción más: "Cerrar procesos que no se usan (N, X MB)". Abre una lista
para elegir varios, con la razón de cada uno ("huérfano sin uso hace 3 h", "sesión de Claude lista desde hace 2 días"). Los
huérfanos vienen marcados; las sesiones de Claude, no (las eliges tú). Se cierran con `SIGTERM` (cierre normal), se espera hasta
5 s y se comprueba; lo que no se cierre se reporta y **nunca** se fuerza con `SIGKILL`. Al final, una notificación con lo que se
liberó. Además, `ram.py basura` lo enseña en la terminal sin cerrar nada, y cada uso queda en el contador (`ram-limpiar`).

### 10.2 Botón 🎯 Goal en el panel Claudes

Pedido: un botón con "un prompt pre guardado" para que Claude "identifique el goal" de la sesión, "me ayude a poder generar un
prompt para dar el goal y mande a un subagente con ese goal".

- **El prompt** vive en `v3/prompts/goal.txt` (una sola línea, 493 bytes, para que el Return lo mande una vez). Se puede cambiar
  sin tocar el preset. Dice: identifica en una frase el objetivo de la sesión y cómo sabremos que se cumplió (máximo 2
  preguntas si no está claro); arma un prompt completo para un subagente (contexto y rutas, decisiones tomadas, reglas del perfil,
  qué no tocar, entregable y criterio de terminado); enséñamelo en pocas líneas; y con mi "va", lánzalo con el modelo que
  corresponda y avísame qué hizo.
- **El botón** (`claude-goal`) escribe ese texto en la pestaña de Terminal que está al frente, con las mismas revisiones que
  `Cierre`: solo si es una sesión de Claude viva y no "te necesita"; si está trabajando, el texto queda en la cola de Claude.
  No usa el portapapeles (no te borra una imagen copiada) ni pide que la sesión lea un archivo (así funciona igual en los dos
  perfiles).
- **Dónde:** panel Claudes, después de `Opus 5.5`. Para que el panel siga en 1085 pt, los 4 lugares de sesión pasan de 176 a
  156 pt (−80 en total = ancho del botón + una separación de 8). La fase 2 lo ajusta con la holgura medida.
- **Decisión que queda en el prompt:** que espere tu "va" antes de lanzar el subagente (recomendado: un subagente gasta límite
  de uso y puede cambiar cosas, y la regla del perfil pide avisar antes de repartir). Si lo prefieres directo, se cambia una
  frase de `goal.txt`.

**Cambio del dueño, 2026-10-27 (tarde):** el prompt de Goal tiene que ser "muy detallado para que no haya problema y se
alucine lo menos posible", y "no hay máximo de preguntas": las preguntas sirven para que Claude no adivine. Ahora vive en
`v3/prompts/goal.md` (varias líneas, ≈ 3 KB; `goal.txt` se borró). Como ya no cabe en una línea tecleada, `claude-goal` lo **pega**
con el portapapeles, guardando antes todo lo que haya en él (también imágenes) y restaurándolo después, con las mismas
revisiones que `Cierre` antes de pegar y antes del Return.
