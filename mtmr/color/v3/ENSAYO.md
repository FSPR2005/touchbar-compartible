# Ensayo de la fase 2B de la v3 (2026-11-10)

`actualizar-a-v3.sh` y `regresar-a-v2.sh` se corrieron con `--aplicar` solo dentro de carpetas que hacen de HOME (`$TMPDIR/hf-v3-flujo`, `hf-v3-casos` y
`hf-v3-cortes`). Cada una tenía una copia de lo instalado hoy (el preset de la v2 revisión 2, el manifiesto con sus rutas traducidas y los archivos que lista,
con los mismos candados `uchg`) y la carpeta `v3/` tal como está. Los scripts toman todas sus rutas de `$HOME` y, si ese HOME no es el de la cuenta, no miran
MTMR ni el vigía: `V3_ENSAYO_MTMR=corriendo` y `V3_ENSAYO_VIGIA=cargado` los simulan. Del HOME real solo se leyó, y al terminar se borraron los tres HOME falsos.

**Resultado: 21 + 45 + 464 = 530 comprobaciones y casos, 0 fallaron.**

| Ensayo | Qué cubre | Resultado | Salida guardada |
|---|---|---|---|
| `ensayo_flujo_v3.sh` | v2 → v3, otra vez v3, v3 → v2, otra vez v2, y otra vuelta completa | 21 comprobaciones, 0 fallaron | `registro/ensayo-flujo-2026-11-10.txt` |
| `ensayo_casos_v3.py` | negativas y bordes (archivo alterado, preset distinto, MTMR abierta, vigía…) | 45 casos, 0 fallaron | `registro/ensayo-casos-2026-11-10.txt` |
| `ensayo_cortes_v3.py` | `kill -9` en cada paso de aplicar y de regresar, y la recuperación | 464 casos, 0 fallaron | `registro/ensayo-cortes-2026-11-10.txt` |

## 1. Qué cambió en los scripts

**Los seis archivos de `v3/`.** La lista sale de lo que llaman de verdad `items-v3.json` y `acciones.sh`. Se contaron las rutas con `grep` en los dos:

- `items-v3.json` lanza `v3/acciones.sh` (61 veces) y `v3/claude-barra.py` (5: `slot 1` a `slot 4` y `resumen`, nunca `--json`, así que no lee `scripts/iconos/`). Además, `scripts/ram.py` (1: el guardián).
- `acciones.sh` usa `$aqui/sesion-claude.py`, `$aqui/ram.py` ("liberar"), `$aqui/pegar.applescript` y `$aqui/prompts/goal.md` (🎯 Goal), y `$aqui/claude-barra.py`. También usa `$v1/forzar.sh`, `$v1/brillo.py` y `uso/registrar.py`.

`actualizar-a-v3.sh` revisa la huella de los seis (`acciones.sh`, `claude-barra.py`, `sesion-claude.py`, `ram.py`, `pegar.applescript` y `prompts/goal.md`), les pone
candado y los suma al manifiesto, que pasa de 13 a 19 líneas. `regresar-a-v2.sh` les quita el candado a esos seis y a ningún otro. Lo de fuera de `v3/` (`scripts/ram.py`,
`forzar.sh` y `brillo.py`) ya tenía candado y huella desde la v1 y sigue igual. `uso/registrar.py` y `uso/uso_nucleo.py` siguen siendo opcionales: si faltan, el script
avisa y sigue.

**Huellas fijas.** Cuando se escribió el script (2026-10-27, 14:13), `sha_items` (`20e9c69c…`) y `sha_acciones` (`59282e29…`) eran de antes del botón 🎯 Goal.
`acciones.sh` e `items-v3.json` se volvieron a armar a las 18:32 con Goal, y hoy sus huellas son `a0f2e09e…` y `2b8f3b75…`. Ninguna copia de los de antes existe
`[NO ENCONTRADO]`: no hay git, y se buscaron por huella todos los `.sh`, `.in` y `.json` de más de 10 KB de `touchbar/` (sin `gestos/`). Por eso la comparación
se hizo contra lo que debía traer el cambio:

- `armar_v3.py --comprobar` dice "todo coincide con la tabla": `acciones.sh` e `items-v3.json` son exactamente lo que arma hoy la tabla, Goal incluido.
- `acciones.sh` trae lo de Goal: la acción `claude-goal` (7 menciones), `leer_goal`, `claude_pegar`, `aviso_pegado`, `tomar_candado_goal` y `claude_revisar`, compartida con Cierre. También trae `pegar.applescript` (4) y "liberar" con `"$aqui/ram.py"`.
- `items-v3.json` trae el botón "🎯 Goal" (`claude-goal`). Los lugares del panel Claudes pasan de 176 a 155 pt (sección "Cambios del 2026-10-27, tarde" del LEEME).

Las huellas nuevas (`sha_items`, `sha_acciones`, `sha_ram`, `sha_pegar`, `sha_goal`; `sha_barra` y `sha_sesion` no cambiaron) son las de los archivos de hoy. Se
comprobó así: en el paso 2 del flujo, las siete salen "ok: huella igual a la revisada". `regresar-a-v2.sh` también traía el `sha_items` viejo y ya tiene el nuevo.

**Menor:** la línea que en el manifiesto nuevo evita repetir un archivo ya registrado buscaba la ruta como pedazo de texto. Ahora compara la ruta entera, de línea a línea.

## 2. El arnés de cortes: por qué fallaba y qué se arregló

El 2026-10-27 se cayó con `os.killpg … PermissionError: Operation not permitted` al cortar a los 1360 ms. Para entonces el script ya había terminado: tarda unos
1200 ms. No era el sandbox ni que el proceso no fuera líder de su grupo: ya se lanzaba con `start_new_session=True`, y un `sleep` vivo se mata bien así. Lo que pasa
es que **macOS contesta EPERM, y no ESRCH, cuando se le manda `killpg` a un grupo cuyo proceso ya terminó o está terminando**. Se comprobó hoy:

- un proceso terminado y sin recoger (zombi): `killpg` da `PermissionError`; ya recogido, da `ProcessLookupError`;
- `sh -c 'echo a; echo b'` matado justo después de leer su última línea: EPERM en 1492 de 1500 intentos. A veces `poll()` seguía en `None` justo después, y el código 0 llegaba un instante más tarde.

El primer ensayo de hoy, con solo "si `poll()` ya dio salida, no se mata", se volvió a caer: fue en `regresar` cortado tras su línea 39, cuando ya estaba saliendo.
El arreglo, en `matar()` de `ensayo_comun_v3.py`:

1. si el proceso ya terminó, no se corta;
2. si `killpg` da EPERM, se espera hasta 2 s a que termine solo, y ese caso cuenta como "ya había terminado";
3. si en esos 2 s no termina, se mata por pid.

Con eso, la corrida completa pasó.

## 3. Cómo se corrió (comandos exactos)

```
cd ~/touchbar/mtmr/color/v3/herramientas
T=${TMPDIR%/}
nice -n 15 sh ensayo_flujo_v3.sh "$T/hf-v3-flujo"                                           > ../registro/ensayo-flujo-2026-11-10.txt 2>&1
nice -n 15 /usr/bin/python3 -I -B ensayo_casos_v3.py "$T/hf-v3-casos" "$PWD/home_falso_v3.sh"     > ../registro/ensayo-casos-2026-11-10.txt 2>&1
nice -n 15 /usr/bin/python3 -I -B -u ensayo_cortes_v3.py "$T/hf-v3-cortes" "$PWD/home_falso_v3.sh" > ../registro/ensayo-cortes-2026-11-10.txt 2>&1
```

`home_falso_v3.sh` arma cada HOME. Ahora copia también `ram.py`, `pegar.applescript` y `prompts/goal.md`, con su permiso de verdad y sin candado. Antes y después se
comprobó la barra real: `items.json` `2a627758…`, `shasum -a 256 -c instalado.sha256` con 13 líneas OK y `pgrep -x MTMR` con un pid (69146), igual antes y después.
En la carpeta real no se creó `PAUSA` ni `v3/respaldos/`.

## 4. Resultados

### 4.1 Flujo (21 comprobaciones, 0 fallaron)

En cada paso se compara una "foto": huella, permiso y candado de 16 archivos, más lo que hay en las carpetas del preset y del manifiesto.

1. Sin `--aplicar`: sale 0, no cambia nada y no crea `v3/respaldos/`.
2. `--aplicar`: sale 0. Preset `2b8f3b75…` con candado, los seis archivos de `v3/` con candado y `shasum -c` en 19 OK.
3. `--aplicar` otra vez: "No hay nada que hacer", sale 0 y nada cambia.
4. `regresar-a-v2.sh` sin `--aplicar`: no cambia nada.
5. `regresar-a-v2.sh --aplicar`: queda idéntico a la foto de antes (v2, 13 OK, los seis sin candado y con su permiso de antes).
6. Regresar otra vez: se niega (sale 1, "no hay nada que regresar") y no cambia nada.
7. y 8. Otra vuelta v2 → v3 → v2: las dos fotos son idénticas a las de la primera vez.

### 4.2 Casos (45, 0 fallaron)

| Familia | Casos | Qué se exige |
|---|---|---|
| A. Archivo alterado (un espacio de más) o ausente: `items-v3.json`, `acciones.sh`, `claude-barra.py`, `sesion-claude.py`, `ram.py`, `pegar.applescript`, `prompts/goal.md` | 12 | se niega (sale 1) con y sin `--aplicar`, no cambia nada y no crea `respaldos/` |
| B. MTMR "corriendo" al aplicar y al regresar | 2 | se niega sin cambiar nada |
| C. Vigía cargado sin PAUSA (avisa y sigue), con PAUSA (no avisa) y al regresar | 3 | la v3 queda completa |
| D. Preset distinto: el de la v1, el de la revisión 1.1, el de la revisión 2 con un byte de más, vacío, cortado a 4000 bytes, ausente, enlace simbólico, sin manifiesto | 8 | se niega y no lo pisa |
| E. Falta `scripts/ram.py` o `forzar.sh` (se niega); falta `uso_nucleo.py` o `registrar.py` (avisa y sigue) | 4 | — |
| F. Una aplicación anterior sin regresar; la v3 puesta con un candado de menos | 2 | se niega; regresar y aplicar la dejan completa |
| G. Argumentos que no son | 4 | sale 2 con "Uso:" |
| H. Regresar con la copia alterada o ausente, preset ajeno, estado que apunta fuera de `respaldos/`, estado incompleto, un archivo ajeno en `bloqueado=`, `scripts/ram.py` cambiado mientras tanto | 8 | se niega o avisa, según el caso, sin tocar lo ajeno |
| I. Temporales viejos de solo lectura (de aplicar y de regresar) | 2 | se reemplazan o se borran |

### 4.3 Cortes con `kill -9` (464, 0 fallaron)

Una aplicación completa imprimió 62 líneas, y un regreso, 41. Las tres medidas de tiempo fueron 2039, 2534 y 2588 ms, con la Mac ocupada.

| Familia | Casos | Cortes de verdad | Qué se exige |
|---|---|---|---|
| 1. Aplicar, cortado después de cada línea (1 a 63) y vuelto a correr sin regresar | 63 | 62 | preset entero (v2 o v3, nunca otra cosa) y manifiesto de 13 o 19 líneas; volver a aplicar termina bien o se niega sin cambiar nada; después `regresar-a-v2.sh --aplicar` deja todo idéntico a la foto de antes y `shasum -c` en OK |
| 2. Aplicar, cortado por reloj cada 10 ms, de 0 a 2910 ms | 292 | 123 (de 0 a 1280 ms; los otros 169 llegaron cuando ya había terminado) | lo mismo, sin volver a aplicar |
| 3. Aplicar, cortado en cuanto aparece el temporal del preset (30) y el del manifiesto (30) | 60 | — (el arnés no lo distingue en esta familia) | lo mismo |
| 4. Armados a mano: preset cortado a 4000 bytes sin "listo=items", temporal del preset a medias, temporal del manifiesto a medias, manifiesto sin candado con el temporal completo | 4 | — | regresar lo deja idéntico |
| 5. Regresar, cortado después de cada línea (1 a 42) y vuelto a correr | 42 | 38 | volver a regresar deja todo idéntico y `shasum -c` en OK |
| 6. Dos cortes seguidos (aplicar tras la línea 10, 14 o 20 y regresar tras la 8, 12 o 3) | 3 | — | regresar lo deja idéntico |

Así quedó lo instalado en el momento de cada corte, antes de regresar. Lo importante: **nunca un preset distinto del de la v2 o el de la v3 (0 cortes)** y nunca un
manifiesto cortado.

| Preset | Manifiesto | Estado | Temporal | Cortes |
|---|---|---|---|---|
| v3 | 19 líneas | con estado | sin temporal | 198 |
| v3 | 13 líneas | con estado | sin temporal | 88 |
| v2 | 13 líneas | sin estado | sin temporal | 78 |
| v2 | 13 líneas | con estado | con temporal | 41 |
| v3 | 13 líneas | con estado | con temporal | 31 |
| v2 | 13 líneas | con estado | sin temporal | 18 |
| v2 | 19 líneas | con estado | sin temporal | 3 |
| v3 | 19 líneas | con estado | con temporal | 3 |

## 5. Lo que no se pudo probar

- **Con el HOME real, nada.** No se cerró, abrió ni reinició MTMR. No se probaron de verdad el vigía, `PAUSA`, `open /Applications/MTMR.app`, que MTMR lea bien el preset nuevo, los permisos de Automatización ni las fotos con la barra puesta. La sección "Cómo aplicarla" del LEEME dice cómo comprobarlo al aplicar.
- **Un temporal del preset a medio escribir, por corte de verdad:** no salió. En los 30 intentos de la familia 3, el corte cayó con el temporal en 0 bytes (el preset mide 141,179). Ese caso queda cubierto solo por el armado a mano 4.2 (4000 bytes), que pasó. Del manifiesto sí se vieron temporales de 0, 351 y 897 bytes.
- **Apagón real:** `kill -9` no prueba lo que el disco haya dejado sin escribir si se va la luz. `[SIN VERIFICAR]` que `mv` sea atómico en APFS ante un apagón; los scripts lo suponen, como los de la v2.
- **`prompts/goal.md` queda con candado y en el manifiesto.** Cambiar el prompt con la v3 puesta ya no es solo editarlo. El LEEME ("Cambiar el prompt de 🎯 Goal con la v3 puesta") dice los dos caminos, y cuál se usa es decisión del dueño.

## 6. Archivos de esta tanda (SHA-256, 16 primeros)

| Archivo | Huella |
|---|---|
| `actualizar-a-v3.sh` (357 líneas) | `dc9a7efba1558ad8` |
| `regresar-a-v2.sh` (290 líneas) | `1fc01b98e4d0af01` |
| `herramientas/home_falso_v3.sh` | `2f03f2f3dc2ece47` |
| `herramientas/ensayo_comun_v3.py` | `b7465332c41103eb` |
| `herramientas/ensayo_cortes_v3.py` | `af9f29ad318d54d8` |
| `herramientas/ensayo_casos_v3.py` | `deee754647f66014` |
| `herramientas/ensayo_flujo_v3.sh` | `5dd7bae3ee8f9af0` |
| `registro/ensayo-flujo-2026-11-10.txt` | `89f56c76a4a49b75` |
| `registro/ensayo-casos-2026-11-10.txt` | `f938c63c1e35852a` |
| `registro/ensayo-cortes-2026-11-10.txt` | `c25b4fc6a5a893c4` |

Sin cambios, con las huellas que revisan los scripts: `items-v3.json` `2b8f3b7520ade852`, `acciones.sh` `a0f2e09e6e5eeb6f`, `claude-barra.py` `0797b74d86104ee8`,
`sesion-claude.py` `18148f807064e9e3`, `ram.py` `e4ad51151d42803a`, `pegar.applescript` `a1b982ead718c89f` y `prompts/goal.md` `f9a44c3ea45ec69b`.
