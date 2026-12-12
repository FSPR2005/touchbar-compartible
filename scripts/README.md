# Touch Bar: scripts

Todo se corre así. En esta Mac es la única forma que baja de ~150 ms (salvo `ram.py detalle` y `top`, que corren `ps` y rondan los 150 ms, pero solo al tocar): sin el `-X`, Python recompila `json` y `re` en cada corrida y gasta más del doble de CPU.

    /usr/bin/python3 -I -S -X pycache_prefix=~/Library/Caches/com.apple.python <script> <argumentos>

Abajo, `PY` es esa línea. Refresca los botones cada 3 s o más (el de RAM, cada 10 s o más).

## claude-barra.py — sesiones de Claude Code (solo lee `/tmp/claude-estado-<uid>/`)
- Título del botón: `PY claude-barra.py slot N` (una línea, `✋ carpeta`; vacío si no hay sesión) y `PY claude-barra.py resumen` (`✻2 ✋1 ⚠️1 💤1`; vacío si no hay sesiones).
- Al tocar: `PY claude-barra.py ir N` salta a la pestaña de Terminal del lugar N (`IR_SIMULAR=1` solo dice a cuál); `--json` en `slot` y `resumen` es para BetterTouchTool.

## ram.py — guardián de memoria (solo informa: no cierra ni mata nada)
- Título del botón: `PY ram.py` (`🟢`; `🟡 Claude ×4 1.7 GB`; `🔴 swap 12 MB/s · Chrome ×30 2.1 GB`); `--json` es para BetterTouchTool.
- Al tocar: `PY ram.py detalle` lo imprime y lo muestra como notificación de macOS; `PY ram.py top` solo da las 3 apps. Para ver cada caso: `RAM_SIMULAR_NIVEL=1|2|4`, `RAM_SIMULAR_RITMO=<MB/s>`, `RAM_SIMULAR_NOTIFICACION=1`.

## generar-iconos.py — los PNG de `iconos/`
- `/usr/bin/python3 -I -S generar-iconos.py` rehace los 15 PNG (44×44, fondo transparente) con Python puro.
- `<estado>.png` es el muñequito solo; `<estado>-empresa.png` y `<estado>-personal.png` llevan una barrita azul o morada abajo. El preset de MTMR (`../mtmr/items.json`) usa los de muñequito solo: un `appleScriptTitledButton` devuelve dos textos, el título y el nombre del estado, y `alternativeImages` cambia el ícono con ese nombre. Las variantes con barrita solo las usa `--json`.

## Notas
- Orden de los lugares: por número de tty (`ttys2` va antes que `ttys10`). `ir N` recalcula las sesiones en el momento del toque con ese mismo orden y valida la tty con `^ttys[0-9]+$`. Solo cuentan archivos con nombre de UUID y con el proceso vivo.
- `ir` maneja Terminal.app. La primera vez macOS puede pedir permiso de Automatización; el salto espera hasta 120 s a que lo aceptes. [SIN PROBAR EN VIVO: la selección de la pestaña no se ejecutó, porque movería ventanas; el 2026-10-24 solo se corrió la búsqueda por tty, en solo lectura]
- El ámbito (empresa o personal) solo se ve con `--json`, en la barrita del muñequito. El preset de MTMR sí cambia el ícono según el estado, pero con los muñequitos sin barrita (el texto de `slot N` no dice el ámbito) y sin pintar el fondo.
- `--json`, claves de docs.folivora.ai: `text` (página "Script Widgets"); `BTTTouchBarButtonColor`, `BTTTouchBarFontColor` y `BTTIconData` (página "Trigger JSON Definitions"). [NO ENCONTRADO] un ejemplo oficial de un widget de Touch Bar que devuelva color o ícono; no se probó en BetterTouchTool.
- `ram.py` mide el ritmo de swap entre muestras de al menos 10 s (las escrituras vienen a ráfagas); la primera corrida sale `—`. Guarda la muestra y la lista de apps (30 s) en `/tmp/ram-guardian-<uid>/`, carpeta 0700 y archivos 0600. La RAM por app es RSS y puede diferir del Monitor de Actividad. El vigía de MTMR (`../instalador/siempre/LEEME.md`) no mide con RSS: usa `top -l 1 -pid <pid> -stats mem` (la huella de memoria del proceso, `man top`) y solo cae al RSS (`ps -o rss=`) si `top` falla.
- Solo para pruebas: `CLAUDE_ESTADO_DIR` y `RAM_ESTADO_DIR` mueven esas carpetas.
