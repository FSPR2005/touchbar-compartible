# MTMR siempre en la Touch Bar

Preparado el 2026-10-24. **No está instalado ni cargado en launchd**: se probó en simulado y con comandos de
mentira (al final, qué se probó y qué no).

## Qué hace

Un vigía (`vigia-mtmr.sh`) revisa MTMR al iniciar sesión y cada 10 minutos:

1. Si existe el archivo `PAUSA` en esta carpeta, no hace nada (solo anota "pausa" en el log).
2. Si MTMR no corre, la abre con `/usr/bin/open -a /Applications/MTMR.app`. Nunca ejecuta su binario directo
   (`../AUDITORIA.md`, sección 7.2).
3. Si corre y su memoria pasa de 300 MB, la cierra de forma normal (`osascript` con `quit`; si a los 5 s sigue
   viva, `kill -TERM`) y la vuelve a abrir. Es el remedio de la fuga conocida (issue #334 de Toxblh/MTMR,
   `../AUDITORIA.md`, sección 8). Si no logra cerrarla, no la reabre y lo anota. La memoria es el `MEM` de
   `top -l 1 -pid <pid> -stats mem`, no el RSS (ver "Cómo mide la memoria").
4. Anota una línea por revisión en `~/Library/Logs/vigia-mtmr/vigia.log` (al pasar de 1 MB se rota a `vigia.log.1`).

Si hace falta abrir o reiniciar y el entorno trae `BASH_ENV`, `ENV` o `DYLD_*`, no hace nada y sale con código 3:
`open` le pasa su entorno a MTMR (`../AUDITORIA.md`, sección 7.2). Solo corre con tu sesión iniciada (es un LaunchAgent): antes de entrar,
la Touch Bar es la de Apple. No hace falta activar "Start at login" en el menú de MTMR.

| Archivo | Qué es |
|---|---|
| `vigia-mtmr.sh` | Una revisión. `VIGIA_SIMULAR=1 sh vigia-mtmr.sh` enseña qué haría, sin tocar nada |
| `local.vigia-mtmr.plist` | LaunchAgent: corre el vigía al iniciar sesión y cada 600 s, con prioridad baja |
| `instalar-siempre.sh`, `quitar-siempre.sh` | Cargan y descargan el plist. Sin argumentos solo enseñan; con `--aplicar` lo hacen |

## Cómo mide la memoria

Cambio del council 3 (MV-1 y AD-1). Antes medía el RSS (`ps -o rss=`); ahora mide con `top -l 1 -pid <pid> -stats mem`:

- `MEM` es la huella de memoria del proceso (`man top`: "Physical memory footprint of the process"). Según el council 3 cuenta lo
  comprimido `[SIN VERIFICAR por mí: man top no lo dice]`; el RSS no lo cuenta, y MTMR tiene más de la mitad de su memoria comprimida,
  así que una fuga podía tardar en pasar el umbral. Medido hoy contra la MTMR real, solo leyendo: `top` dice `MEM 18M` (con `CMPRS 10M`) y
  `ps` dice 23488 KB de RSS (22.9 MB). No son la misma medida: el umbral de 300 MB se compara con `MEM`.
- `top` tarda cerca de 1 s (1.04 s medidos). El vigía lo corre en segundo plano, con su salida en un archivo temporal que borra siempre,
  y si no termina en `VIGIA_ESPERA_TOP` s (20) lo mata: un `top` colgado no deja al vigía esperando para siempre.
- `top` imprime la fila como `836K`, `18M` o `1.5G` (a veces con `+` o `-` pegado); el vigía la convierte a MB (en décimas de MB, como antes).
- Si `top` falla (`top-fallo`), no existe (`sin-top`), se cuelga (`top-colgado`) o no trae la fila de `MEM` (`top-sin-dato`, por ejemplo
  si el pid ya no existe), el vigía usa el RSS y lo anota en el log: `mem=21.6MB medida=rss motivo=top-fallo`. Una línea normal no lleva `medida=`.

## Instalar

```sh
sh ~/touchbar/instalador/siempre/instalar-siempre.sh            # enseña lo que haría
sh ~/touchbar/instalador/siempre/instalar-siempre.sh --aplicar  # lo hace
```

Antes revisa que el plist sea válido y apunte a esta carpeta, que el vigía no tenga errores de sintaxis y que
`/Applications/MTMR.app` sea la copia auditada (Team ID y CDHash de `../instalar.sh`); si algo falla, se niega. Al
cargarse, el vigía corre una vez de inmediato: con MTMR ya abierta y poca memoria no hace nada.

## Pausar

```sh
touch ~/touchbar/instalador/siempre/PAUSA   # pausa: el vigía deja de abrir y de reiniciar
rm ~/touchbar/instalador/siempre/PAUSA      # reanuda: la reabre en 10 minutos como máximo
```

**Salida de emergencia:** ícono de MTMR en la barra de menús > Quit, y crea el archivo `PAUSA`. Sin `PAUSA`, el vigía
la reabre en 10 minutos como máximo. La barra de Apple debería regresar sola en cuanto MTMR se cierra (lo dice
`../desinstalar.sh`; `../AUDITORIA.md`, sección 10, lo deja sin verificar con la app corriendo).

**Para salir del todo (regresar el preset o desinstalar), en este orden** (council 3, AD-2 y CA-4): 1. crear `PAUSA`; 2.
`sh quitar-siempre.sh --aplicar`; 3. Quit en el ícono de MTMR; 4. `../../mtmr/color/regresar-color.sh --aplicar` o
`../desinstalar.sh --aplicar`. Con el vigía instalado, un Quit solo dura hasta 10 minutos, así que sin los pasos 1 y 2 podría
reabrirla en medio. `desinstalar.sh` ya corre el paso 2 por su cuenta antes de cerrar MTMR.

## Quitar

```sh
sh ~/touchbar/instalador/siempre/quitar-siempre.sh --aplicar
```

Descarga el vigía de launchd y borra su plist de `~/Library/LaunchAgents`. No cierra MTMR: solo deja de vigilarla, así
que si la cierras ya no vuelve sola. No toca los registros ni `PAUSA`.

## Comprobar que sigue vivo

```sh
tail -n 3 ~/Library/Logs/vigia-mtmr/vigia.log      # la última línea debe tener menos de 10 minutos
launchctl print gui/$(id -u)/local.vigia-mtmr | grep -E 'state|runs|last exit code|run interval'
```

Una línea del log, de ejemplo: `2026-10-24 15:04:05 pid=34643 mem=18.0MB umbral=300MB accion=ninguna` (`mem` es el `MEM` de `top`;
si `top` falló, la línea trae también `medida=rss motivo=<por qué>`, y sin MTMR dice `pid=- mem=-`). La acción es
`ninguna`, `abrir`, `reiniciar`, `pausa` o `bloqueada`. Códigos de salida: 0 bien (la pausa también), 1 una acción
falló, 3 entorno sospechoso. Para cambiar el umbral, edita `UMBRAL_MB=${VIGIA_UMBRAL_MB:-300}` en `vigia-mtmr.sh`; se
aplica en la siguiente revisión.

## Lo que no está comprobado

- SUPUESTO 1: macOS dejará que el `osascript` del vigía le mande `quit` a MTMR. Puede pedir permiso de Automatización
  la primera vez. Si lo niegas o no contesta, a los 5 s entra `kill -TERM`: la barra se reinicia igual, solo que sin
  cierre normal. El `osascript` nombra la app por su ruta porque LaunchServices tiene registradas tres copias de
  `MTMR.app` (comprobado con `lsregister -dump` el 2026-10-24) y por nombre podría tomar una que no corre.
- SUPUESTO 2: macOS 15 puede avisar "elemento en segundo plano agregado" y listar el vigía en Ajustes del Sistema >
  General > Ítems de inicio y extensiones. Si lo apagas ahí, launchd deja de correrlo.
- SUPUESTO 3: el umbral de 300 MB y el ritmo de fuga del issue dan un reinicio cada 1.6 a 2.0 horas: el issue reporta
  más de 700 MB tras 4 a 5 h contra 30 MB al abrir, o sea (700 − 30) / 5 = 134 MB/h a (700 − 30) / 4 = 167.5 MB/h, y
  (300 − 30) / 167.5 = 1.61 h a (300 − 30) / 134 = 2.01 h. Cada reinicio debería dejar la barra de Apple unos segundos. Cada
  +100 MB de umbral suma 0.60 a 0.75 h entre reinicios (100 / 167.5, 100 / 134). La fuga de esta Mac está sin medir
  (`../AUDITORIA.md`, sección 8). Desde el council 3 el umbral se compara con el `MEM` de `top`, no con el RSS; el issue no dice con
  qué medida tomó sus cifras `[SIN VERIFICAR]`, así que el ritmo de arriba es solo una guía.
- SUPUESTO 4: al reabrir, `open -a` no te quita el foco del teclado (MTMR no tiene ventanas ni Dock). Si lo hace,
  cambia a `/usr/bin/open -g -a` en `abrir_mtmr` de `vigia-mtmr.sh` (`-g` no la trae al frente).
- [VERIFICADO en `man launchd.plist`] Si la Mac duerme cuando toca el intervalo, ese intervalo se pierde: tras
  despertar, la primera revisión llega 10 minutos después como máximo.
- [SIN VERIFICAR] Nada corrió contra launchd ni contra MTMR de verdad. El vigía se probó en simulado contra la MTMR
  real (sin tocarla) y, para la ruta real (abrir, `osascript`, `kill -TERM`, rotación del log), con comandos y un
  proceso de mentira. Los instaladores se ensayaron con `--aplicar` en una carpeta de mentira y un `launchctl` falso.
- [VERIFICADO el 2026-10-24, council 3] La medición con `top` (conversión de K, M y G, el umbral, el respaldo con el RSS y el `top`
  colgado) se probó en simulado, con `sh` y con `dash`, contra la MTMR real (solo lectura: `pgrep`, `top` y `ps`) y con `top` de
  mentira para los casos de falla: 43 comprobaciones en cada intérprete. Las pruebas de la ruta real de arriba (abrir, cerrar, log) son
  de antes de este cambio y no se repitieron: ese cambio solo toca la medición y el texto de la línea del log.
- [SIN VERIFICAR] Qué pasa si `top` cambia el formato de su fila en otra versión de macOS: el vigía lo toma como `top-sin-dato` y usa el RSS.
