# Touch Bar a color con MTMR

> **Antes de nada:** si lo usas, lo adaptas o lo compartes, lee [RETROALIMENTACION.md](RETROALIMENTACION.md). Es lo único que pido a cambio.

Presets, scripts y guiones para que la Touch Bar de una MacBook Pro muestre, con MTMR 0.27:

- **Sesiones de Claude Code:** un muñequito animado con el estado de todas (trabajando, te necesita, error, lista) y un panel con un
  lugar por sesión que salta a su pestaña de Terminal; botones `/clear` y "Cierre" que se niegan si la sesión está trabajando o te
  está preguntando algo.
- **Guardián de memoria:** presión de memoria, ritmo de swap y qué app come RAM; al tocarlo, "Liberar" cierra apps de forma normal
  (nunca a la fuerza).
- **Control:** modo oscuro, Wi-Fi, "No te duermas", luz del teclado, silencio, candado, capturas, Mission Control, Forzar salida.
- **Música (Spotify):** anterior, pausa, siguiente, saltos de 10 y 30 s, barra de avance y título.

Ningún script usa la red por su cuenta. Cada script que MTMR lanza con su permiso de Accesibilidad queda de solo lectura, con candado (`chflags uchg`) y con
su huella sha256 en un manifiesto; los scripts de instalación revisan esas huellas antes de tocar nada y, sin `--aplicar`, solo
enseñan lo que harían.

## Versión

| Versión | Estado | Dónde |
|---|---|---|
| **v2 revisión 2** | **la vigente**: la usa el autor desde el 2026-10-27 | `mtmr/color/v2/revisiones/rev-2/` |
| v3 (botones que cambian según la app al frente) | **experimental**: lista y ensayada en simulación (530 casos, 0 fallas), nunca aplicada en vivo | `mtmr/color/v3/` |
| v1 (barra a color) y v0 (preset base) | escalones de la instalación: la v2 se pone encima de ellos | `mtmr/color/`, `mtmr/items.json` |

## Requisitos

- Una Mac con Touch Bar. **Solo se probó en una MacBook Pro 13" de 2018 (Intel) con macOS 15.8.1.** En otra Mac o en otro macOS, todo
  es "sin verificar".
- **MTMR 0.27**, la copia auditada (`instalador/AUDITORIA.md`). Es solo x86_64: en una Mac con Apple Silicon correría con Rosetta 2
  (sin probar). No viene en el repo: se baja en el paso 3.
- `/usr/bin/python3` (Command Line Tools: `xcode-select --install`). Los scripts usan solo la biblioteca estándar.
- Terminal.app (las sesiones de Claude se buscan por sus pestañas). Spotify, solo para la música.
- Permisos que macOS te va a pedir (Configuración del Sistema > Privacidad y seguridad): **Accesibilidad** para MTMR;
  **Automatización** para Terminal, System Events y Spotify; **Notificaciones** del Editor de Scripts (los avisos de la barra salen
  por ahí).
- Para las pruebas: `swiftc` (viene con las Command Line Tools) y Spotify instalado, aunque no lo uses: los validadores compilan
  los guiones de música con su diccionario (sin verificar qué pasa en una Mac sin Spotify).

## Instalación (en este orden)

Cada script, sin `--aplicar`, solo enseña lo que haría. Córrelo así primero; si dice `BLOQUEO`, detente y resuelve eso antes.

0. **Respaldo de la barra de Apple y Esc de reserva.** Guarda sus ajustes:
   `defaults export com.apple.touchbar.agent ~/touchbar-apple-agent.plist` y
   `defaults export com.apple.controlstrip ~/touchbar-apple-controlstrip.plist`.
   Pon Bloq Mayús como Escape (Configuración del Sistema > Teclado > Funciones rápidas de teclado > Teclas modificadoras).
1. **Clona el repo en cualquier carpeta menos `~/touchbar`** y arma la copia instalable:
   `/usr/bin/python3 -I herramientas/preparar.py`. Crea `~/touchbar` con las rutas de tu Mac y las huellas recalculadas (los presets
   llevan rutas absolutas y los scripts revisan huellas; por eso no se instala directo desde el clon). Si `~/touchbar` ya existe, se niega.
2. **(Opcional) Nombres que no deben salir en la barra.** Si trabajas en carpetas con el nombre de tu empresa o de un cliente, copia
   `config-local.ejemplo.json` a `~/touchbar/config-local.json` y pon esos nombres en `"empresa"`: el panel Claudes de la v3 muestra
   esas sesiones como "trabajo·N" y el contador de toques las guarda como "empresa". Ese archivo nunca se versiona.
3. **Baja MTMR 0.27 de la fuente oficial** (la misma que usó la auditoría) y saca la app del DMG:
   ```
   cd ~/touchbar/instalador
   curl -fsS -L --proto '=https' --proto-redir '=https' --tlsv1.2 -o MTMR-0.27.dmg 'https://mtmr.app/MTMR%200.27.dmg'
   shasum -a 256 MTMR-0.27.dmg      # debe dar cf0b1b8cb9d6758cd0b69d2c4c5f9f1a067416126a7daa76a8d94fea8189d608
   mkdir montaje && hdiutil attach -readonly -nobrowse -noautoopen -mountpoint montaje MTMR-0.27.dmg
   ditto montaje/MTMR.app MTMR.app && hdiutil detach montaje && rmdir montaje
   ```
   Ojo: el cask de Homebrew ya apunta a una versión más nueva (0.29.1 al 2026-12-12). `instalar.sh` solo acepta la 0.27 auditada.
4. **MTMR y el preset base:** `sh ~/touchbar/instalador/instalar.sh`, y si no hay `BLOQUEO`, `... --aplicar`. Ábrela con
   `open /Applications/MTMR.app` y acepta los permisos. Si la Esc no responde, cierra MTMR y vuelve a abrirla.
5. **La barra a color (v1):** cierra MTMR (ícono en la barra de menús > Quit) y corre `sh ~/touchbar/mtmr/color/aplicar-color.sh`,
   luego con `--aplicar`.
6. **La v2 revisión 2:** con MTMR cerrada, `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/actualizar-a-v2.sh`, luego con `--aplicar`.
   Abre MTMR. Comprueba: `cd ~/touchbar/instalador && shasum -a 256 -c instalado.sha256` da 13 líneas, todas `OK`.
7. **(Opcional) Que la barra se quede siempre:** `sh ~/touchbar/instalador/siempre/instalar-siempre.sh`, luego con `--aplicar`. Pone un
   vigía (LaunchAgent) que vuelve a abrir MTMR si se cierra. Antes de cada paso posterior, pausa el vigía con
   `touch ~/touchbar/instalador/siempre/PAUSA` (y bórralo al terminar). Detalle: `instalador/siempre/LEEME.md`.
8. **(Experimental) La v3:** `mtmr/color/v3/LEEME.md`, sección "Cómo aplicarla". Necesita la v2 revisión 2 puesta.

## Desinstalar o regresar

- **A una versión anterior:** `sh ~/touchbar/mtmr/color/v3/regresar-a-v2.sh`, `sh ~/touchbar/mtmr/color/v2/revisiones/rev-2/regresar-a-v1.sh`
  y `sh ~/touchbar/mtmr/color/regresar-color.sh`, en ese orden y cada uno con `--aplicar` cuando no dé `BLOQUEO`. MTMR cerrada y el
  vigía en pausa.
- **Quitar todo:** `sh ~/touchbar/instalador/siempre/quitar-siempre.sh --aplicar` (si pusiste el vigía), Quit en MTMR y
  `sh ~/touchbar/instalador/desinstalar.sh`, luego con `--aplicar`. Quita la app, sus preferencias y los candados que lista el
  manifiesto.
- **La barra de Apple como venía:** `defaults import com.apple.touchbar.agent ~/touchbar-apple-agent.plist`,
  `defaults import com.apple.controlstrip ~/touchbar-apple-controlstrip.plist`, y cierra sesión y vuelve a entrar.

## Lo que no viene y cómo suplirlo

1. **El hook de Claude Code que alimenta el panel Claudes y el muñequito.** La barra solo lee archivos; quien los escribe es un hook
   del autor que no viene en este repo. Sin él, la barra no ve ninguna sesión. Lo que tiene que dejar:
   - un archivo por sesión en `/tmp/claude-estado-<uid>/` (`<uid>` = `id -u`), con nombre `<id de la sesión>.json` (un UUID en
     minúsculas, como los de Claude Code);
   - adentro, un objeto JSON con `estado` (`trabajando`, `te-necesita`, `error` o `listo`), `pid` (el número de proceso de `claude`,
     vivo), `tty` (la terminal, como `ttys003`), y opcionales `carpeta` (el nombre que se muestra), `ambito` (por ejemplo `personal`
     o `empresa`) y `desde` (segundos desde 1970).
   Una forma: un script en los hooks de Claude Code (`settings.json`) que escriba `trabajando` al mandar un mensaje, `te-necesita`
   cuando Claude pide permiso o espera respuesta, `listo` al terminar y borre el archivo al cerrar la sesión. El `pid` y la `tty`
   salen del proceso padre del hook (`ps -o tty= -p $PPID`). El contrato exacto lo leen `scripts/claude-barra.py` y
   `mtmr/color/v2/sesion-claude.py`. **Sin verificar:** qué eventos de Claude Code usaba el hook del autor.
2. **`/usr/local/bin/ir`.** El toque del muñequito lo llama para saltar a la sesión que te necesita. En la Mac original es un script
   personal. Sin él, ese toque avisa con un error y lo demás funciona. Para suplirlo: un ejecutable ahí que lleve a la pestaña de la
   sesión que te necesita (por ejemplo, con `claude-barra.py ir N`) o que imprima "Ningún otro Claude te necesita ahorita." y salga con 0.
3. **MTMR**, que se baja en el paso 3.
4. **`config-local.json`**, opcional (paso 2).
5. **La frase del botón "Cierre".** Escribe `kit de cierre` en la sesión de Claude: en la Mac del autor eso dispara una skill propia
   de cierre de sesión. Si quieres otra frase, cámbiala en tu `~/touchbar` después del paso 1 y antes de instalar
   (`mtmr/color/v2/acciones.sh` y, para la v3, `mtmr/color/v3/herramientas/plantillas/acciones.sh.in` con `armar_v3.py`), y pon la
   huella nueva donde estaba la vieja: `grep -rl <huella vieja> ~/touchbar` dice en qué scripts está (`shasum -a 256 <archivo>` la da).

## Ensayar sin tocar tu Mac

Con un HOME falso todo pasa dentro de una carpeta de prueba (el primer comando, desde la carpeta del clon):

```
mkdir -p /tmp/hf-touchbar && HOME=/tmp/hf-touchbar /usr/bin/python3 -I herramientas/preparar.py
cd /tmp/hf-touchbar/touchbar
HOME=/tmp/hf-touchbar /usr/bin/python3 -I herramientas/validar-mtmr.py mtmr/items.json
HOME=/tmp/hf-touchbar /usr/bin/python3 -B -I mtmr/color/v3/herramientas/armar_v3.py --comprobar
HOME=/tmp/hf-touchbar /usr/bin/python3 -B -I mtmr/color/v3/herramientas/validar_v3.py --detalle
HOME=/tmp/hf-touchbar sh mtmr/color/v3/herramientas/probar_acciones_v3.sh
HOME=/tmp/hf-touchbar /usr/bin/python3 -I -B uso/pruebas.py
```

Más pruebas: `mtmr/color/v3/LEEME.md` ("Cómo se rehace y se prueba") y `mtmr/color/v2/revisiones/rev-2/LEEME.md`.
**Nunca corras un paso con `--aplicar` usando un HOME falso:** esos pasos también usan `defaults`, `launchctl` y `/Applications`,
que no se mudan con `HOME`.

## Privacidad

- La v3 trae un contador local de toques (`uso/`): guarda en `~/touchbar/datos/` qué botón se tocó, en qué app y si funcionó; nunca
  texto, direcciones, títulos ni carpetas. No sale de la Mac. `rm -rf ~/touchbar/datos` lo borra y lo apaga.
- Ningún script manda datos a la red por su cuenta. Lo único que abre algo de internet es el botón "Insta" de la v3, y solo cuando
  lo tocas (abre el sitio en Chrome).

## Qué hay en el repo

| Carpeta | Qué es |
|---|---|
| `herramientas/` | `preparar.py` (arma `~/touchbar`), el validador del preset base y una medida de fotos de la barra |
| `instalador/` | instalar y desinstalar MTMR, la auditoría de MTMR 0.27 y el vigía (`siempre/`) |
| `scripts/` | `claude-barra.py` (sesiones de Claude), `ram.py` (guardián de memoria) y sus íconos |
| `mtmr/` | el preset base, el diseño y `color/`: la v1, la v2 (`v2/`, con la revisión 2 en `revisiones/rev-2/`) y la v3 (`v3/`) |
| `uso/` | el contador local de toques que usa la v3 |

Los documentos de diseño de cada versión (`DISENO*.md`, `ENSAYO.md`, `RESPUESTAS-MTMR.md`) cuentan por qué está hecho así, con lo
medido y lo que falta probar en vivo. Se escribieron para la Mac original: las rutas aparecen como `~/touchbar` y alguna nota
habla de archivos que no vienen en este repo.

## Licencia

MIT (`LICENSE`). MTMR y las marcas que se mencionan: `TERCEROS.md`.
