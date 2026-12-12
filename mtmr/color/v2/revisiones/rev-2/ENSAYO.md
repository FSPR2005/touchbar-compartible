# Ensayo de la revisión 2 de la Touch Bar v2 (2026-10-24, D2)

Todo con `--aplicar`, pero dentro de una carpeta que hace de HOME (`hf-…`): una copia de lo instalado hoy (el preset de la v1, el manifiesto con sus rutas traducidas y los archivos que lista, con los mismos candados `uchg` que tienen de verdad) y la carpeta `v2/` **tal como está de verdad**: la raíz con la revisión 1.1 (`items-v2.json` `3a72686a…`, `acciones.sh`, `sesion-claude.py`, `actualizar-a-v2.sh` y `regresar-a-v1.sh`) y `revisiones/rev-2/` con la revisión 2. Los scripts toman todas sus rutas de `$HOME` y, si ese HOME no es el de la cuenta, no miran MTMR ni el vigía. Del HOME real solo se leyó. **Nada real se tocó** (sección 12). Tampoco se tecleó nada en ninguna app ni se mandó un solo evento a Spotify (Spotify estaba abierto mientras tanto).

| Archivo | SHA-256 |
|---|---|
| `revisiones/rev-2/items-v2.json` | `2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b` |
| `revisiones/rev-2/actualizar-a-v2.sh` | `89d5df5f66785dddbb594556ed15474112eeb0a66ab4a7e2456cac4199ba6a41` |
| `revisiones/rev-2/regresar-a-v1.sh` | `4e002b9d16e7ba9eadcd1fa5b4129bb98930bf92fb336c4445f73439b455e241` |
| `acciones.sh` (raíz, igual en las dos revisiones) | `70b66bbcf1e927ab4ba2e1beee04e7f08f8c872f0faa38ca7d3f4c18ed8d10fa` |
| `sesion-claude.py` (raíz, igual en las dos revisiones) | `18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197` |
| `items-v2.json` de la 1.1 (raíz; es el "anterior" que acepta el script) | `3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658` |
| `parches/herramientas.diff` | `04a79df341e6e2f6d6f2cedc105f4dc9bd87958e821cfc192f245fccded06f31` |

Los dos scripts traen fijadas esas huellas (`sha_items`, `sha_acciones`, `sha_sesion`, `anteriores`) y se niegan si algo no coincide; la de `sha_v1` (`20de87e1…`) es la del preset que está instalado hoy.

## 1. Con qué se rehace

Los programas están en `herramientas-rev2/` (cada uno dice cómo se usa en su primera línea). Los de Swift (`vista-v2`, `medir-glifos`) se compilan con los `.swift` de `../../herramientas/` (`armar_todo.sh` compila `vista-v2`).

| Qué | Programa |
|---|---|
| HOME falso con la carpeta `v2/` como está | `home_falso_rev2.sh <hf-…>` (solo lee lo real; se niega si la carpeta no se llama `hf-…` o `home-falso…`) |
| Aplicar, repetir, regresar, actualizar de la 1.1 a la 2, volver a la 1.1 | `ensayo_rev2.sh <directo\|desde-1.1\|volver-a-1.1> <hf-…>` |
| Cortes con `kill -9` | `ensayo_cortes_rev2.py <directo\|desde-1.1> <hf-…> home_falso_rev2.sh` |
| El guion de progreso con reloj y Spotify de mentira (39 pruebas) | `probar_progreso.py <guion> <carpeta>`; ayudantes `fin_de_cancion.py`, `estados_reales.py`, `anchos_etiquetas.py` |
| El validador contra fallas hechas a propósito en la música | `probar_validador_musica.py` (con `VISTA_V2=`) |
| Suma de anchos de cada barra y panel | `sumas_anchos.py <items-v2.json>` |
| CPU de los Python del muñequito y del guardián | `medir_python.py` |

## 2. Lo que se encontró y se corrigió

### 2.1 Los scripts de `revisiones/rev-2/` no podían aplicarse donde están

Como los dejó D buscaban `acciones.sh`, `sesion-claude.py` y `respaldos/` en su propia carpeta (`revisiones/rev-2/`), pero esos archivos viven en la raíz de `v2/`, que es la carpeta que llama el preset con su ruta absoluta. Desde la v1 se negaban con dos bloqueos; como actualización de la 1.1 (la que aplica la raíz y deja su estado en `v2/respaldos/`) se negaban con tres, porque tampoco encontraban `ULTIMO-APLICADO.txt`:

```
$ HOME=<HOME falso> sh .../v2/revisiones/rev-2/actualizar-a-v2.sh   (los scripts como los dejó D, en revisiones/rev-2/)
== Comprobaciones (no cambian nada) ==
  ok: huella igual a la revisada: items-v2.json (1d30572f4fbb43b58b3b3367a0d920fc81d4da973bcdcb12b17cfbbac6ef59cb)
  BLOQUEO: no existe …/touchbar/mtmr/color/v2/revisiones/rev-2/acciones.sh
  BLOQUEO: no existe …/touchbar/mtmr/color/v2/revisiones/rev-2/sesion-claude.py
  ok: existe claude-barra.py (lo usa el preset)
  ok: existe ram.py (lo usa el preset)
  ok: existe forzar.sh (lo usa el preset)
  ok: existe brillo.py (lo usa el preset)
  ok: el preset instalado es el de la v1 (el que se respalda y al que regresar-a-v1.sh vuelve)

BLOQUEADO: 2 problema(s) arriba. Así no se aplica.
(Simulación: abajo, lo que haría si no hubiera bloqueos.)

== Pasos ==
```

Y la actualización de la 1.1 (ya aplicada) a la 2 con el script de D, dentro de `revisiones/rev-2/`:

```
== Comprobaciones (no cambian nada) ==
  ok: huella igual a la revisada: items-v2.json (1d30572f4fbb43b58b3b3367a0d920fc81d4da973bcdcb12b17cfbbac6ef59cb)
  BLOQUEO: no existe …/touchbar/mtmr/color/v2/revisiones/rev-2/acciones.sh
  BLOQUEO: no existe …/touchbar/mtmr/color/v2/revisiones/rev-2/sesion-claude.py
  ok: existe claude-barra.py (lo usa el preset)
  ok: existe ram.py (lo usa el preset)
  ok: existe forzar.sh (lo usa el preset)
  ok: existe brillo.py (lo usa el preset)
  ok: el preset instalado es una revisión anterior de la v2 (3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658): se actualiza; las copias de la v1 se conservan
  BLOQUEO: el preset instalado es de una revisión anterior de la v2 pero no hay …/touchbar/mtmr/color/v2/revisiones/rev-2/respaldos/ULTIMO-APLICADO.txt: sin él no sé a qué copia de l

BLOQUEADO: 3 problema(s) arriba. Así no se aplica.
```

Corrección: los dos scripts usan siempre `raiz="$touchbar/mtmr/color/v2"` (la carpeta que llama el preset) para `acciones.sh`, `sesion-claude.py` y `respaldos/`, y `$aqui` solo para el `items-v2.json` que tienen al lado. Funcionan igual desde la raíz que desde `revisiones/rev-N/`, y avisan si el script no está en ninguna de las dos. Los flujos de abajo se hicieron con esa corrección.

### 2.2 Un corte a mitad de la copia del preset en una actualización dejaba el preset truncado

Con la corrección anterior, los cortes entre líneas pasaron todos; el corte **a mitad de la copia del preset** en la actualización de la 1.1 a la 2 no: `regresar-a-v1.sh` veía el "listo=items" que dejó la aplicación de la 1.1 y no reconocía que la actualización se había cortado, así que se negaba a pisar un `items.json` truncado (MTMR no podría leerlo):

```
[desde-1.1] actualizar-a-v2.sh --aplicar (revisión 2) imprime 40 líneas; se corta después de cada una
[desde-1.1] cortes entre líneas: 41 casos, 0 fallaron
[desde-1.1] corte a mitad de la copia del preset: FALLÓ
[desde-1.1] corte a mitad de la copia del preset (4000 de 115970 bytes)
regresar salió con 1
igual=False manifiesto_ok=False
  diferencia: ('/Library/Application Support/MTMR/items.json', '-r--r--r--', True, '20de87e14a3d') -> ('/Library/Application Support/MTMR/items.json', '-rw-r--r--', False, '5b8389c09cb4')
  diferencia: ('/touchbar/instalador/instalado.sha256', '-r--r--r--', True, 'c89ead400fe6') -> ('/touchbar/instalador/instalado.sha256', '-r--r--r--', True, 'b3070d798016')
  diferencia: ('/touchbar/mtmr/color/v2/acciones.sh', '-rw-r--r--', False, '70b66bbcf1e9') -> ('/touchbar/mtmr/color/v2/acciones.sh', '-r--r--r--', True, '70b66bbcf1e9')
  diferencia: ('/touchbar/mtmr/color/v2/sesion-claude.py', '-rw-r--r--', False, '18148f807064') -> ('/touchbar/mtmr/color/v2/sesion-claude.py', '-r--r--r--', True, '18148f807064')
== Comprobaciones (no cambian nada) ==
  BLOQUEO: el items.json instalado no es el de la v2 ni el de la v1 (huella 5b8389c09cb49a0396cbce794001d8ca0508f59c706d31925f9ced0d83a03011): no lo piso

BLOQUEADO: 1 problema(s) arriba. Así no se regresa.
```

Corrección (`regresar-a-v1.sh`): `en_curso` mira la **última** de las líneas "cambiando=items" y "listo=items" del estado. Resultado en la sección 4.

### 2.3 El contador tardaba hasta 4.8 s en ver la canción siguiente

El guion de D preguntaba a Spotify cada 5 s y tras cada botón, pero no al terminar la canción: con el doble de Spotify (la canción acaba a los 10.4, 11.2, 12.0, 13.5 y 14.4 s de reloj, con dos fases del reloj de 1 s), la barra llena se quedaba detenida hasta la pregunta siguiente. Ahora pregunta enseguida cuando el reloj dice que la canción terminó y cada segundo hasta verla.

| Guion | Peor caso hasta ver la canción nueva | Promedio de las 10 corridas |
|---|---|---|
| el de D (`1d30572f…`) | 4.8 s | 2.5 s |
| el nuevo (`2a627758…`) | 1.4 s | 0.7 s |

(`herramientas-rev2/fin_de_cancion.py`; 5 momentos de fin de canción por 2 fases del reloj = 10 corridas por guion.) Cambia la huella del preset de `1d30572f…` a `2a627758…`.

### 2.4 Las vistas de estados llevaban un texto escrito a mano

En `vistas/vista-v2-progreso-estados-*.png` el estado "0:04" traía una celda llena que el guion no dibuja (a los 4 s de una canción de 215 s, `round(4 ÷ 215 × 8)` es 0). Ahora los seis textos salen del guion (`herramientas-rev2/estados_reales.py`): `0:04 ▯▯▯▯▯▯▯▯`, `1:47 ▮▮▮▮▯▯▯▯`, `1:47‖▮▮▮▮▯▯▯▯`, `3:31 ▮▮▮▮▮▮▮▮`, `Spotify`, `Dar permiso` (con sus espacios finos).

## 3. Flujos completos con `--aplicar`

En cada uno, "IDÉNTICO" es que huella, permisos y candado de los 9 archivos que importan (`items.json`, `instalado.sha256`, `ram.py`, `claude-barra.py`, `acciones.sh`, `forzar.sh` y `brillo.py` de la v1, y `acciones.sh` y `sesion-claude.py` de la v2) son iguales a los de la foto de referencia, y `shasum -c instalado.sha256` da OK en todas las líneas.

### 3.1 De la v1 a la 2 (`revisiones/rev-2/actualizar-a-v2.sh`) y de regreso a la v1

Sin `--aplicar` solo enseña y no cambia nada; con `--aplicar` guarda las copias de la v1 en `v2/respaldos/` (la raíz), apunta el estado, pone el preset nuevo con solo lectura y candado, les pone candado a `acciones.sh` y `sesion-claude.py` y deja 13 huellas en el manifiesto; una segunda vez dice "No hay nada que hacer"; `regresar-a-v1.sh --aplicar` deja todo como estaba.

```
== Comprobaciones (no cambian nada) ==
  ok: huella igual a la revisada: items-v2.json (2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b)
  ok: huella igual a la revisada: acciones.sh (70b66bbcf1e927ab4ba2e1beee04e7f08f8c872f0faa38ca7d3f4c18ed8d10fa)
  ok: huella igual a la revisada: sesion-claude.py (18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197)
  ok: existe claude-barra.py (lo usa el preset)
  ok: existe ram.py (lo usa el preset)
  ok: existe forzar.sh (lo usa el preset)
  ok: existe brillo.py (lo usa el preset)
  ok: el preset instalado es el de la v1 (el que se respalda y al que regresar-a-v1.sh vuelve)
```

```
>> IDÉNTICO a la v1 (sin --aplicar no cambia nada): huellas, permisos y candados
  ok: shasum -c instalado.sha256: 13 archivos en OK, ninguno distinto
shasum -c: 13 archivos en OK
No hay nada que hacer.
  ok: shasum -c: 11 archivos en OK, ninguno distinto
>> IDÉNTICO a lo de antes (la v1): huellas, permisos y candados
```

Estado después de aplicar y estado para regresar (en la raíz de `v2/`):

```
== estado después de aplicar
-r--r--r-- uchg  2a6277585b97  Library/Application Support/MTMR/items.json
-r--r--r-- uchg  6262376f7a12  touchbar/instalador/instalado.sha256
-r--r--r-- uchg  ea3601a928c1  touchbar/scripts/ram.py
-r--r--r-- uchg  05966f35776d  touchbar/scripts/claude-barra.py
-r--r--r-- uchg  6f8d159ebb10  touchbar/mtmr/color/acciones.sh
-r--r--r-- uchg  31e91542987c  touchbar/mtmr/color/forzar.sh
-r--r--r-- uchg  3fb1ace31d2b  touchbar/mtmr/color/brillo.py
-r--r--r-- uchg  70b66bbcf1e9  touchbar/mtmr/color/v2/acciones.sh
-r--r--r-- uchg  18148f807064  touchbar/mtmr/color/v2/sesion-claude.py
shasum -c: 13 archivos en OK
== respaldos/ (en la raíz de v2/)
instalado-antes-v2-AAAAMMDD-HHMMSS.sha256
items-antes-v2-AAAAMMDD-HHMMSS.json
ULTIMO-APLICADO.txt
== estado para regresar
fecha=AAAAMMDD-HHMMSS
items_respaldo=…/touchbar/mtmr/color/v2/respaldos/items-antes-v2-AAAAMMDD-HHMMSS.json
manifiesto_respaldo=…/touchbar/mtmr/color/v2/respaldos/instalado-antes-v2-AAAAMMDD-HHMMSS.sha256
cambiando=items
listo=items
bloqueado=…/touchbar/mtmr/color/v2/acciones.sh
bloqueado=…/touchbar/mtmr/color/v2/sesion-claude.py
```

### 3.2 De la v1 a la 1.1 (script de la raíz), de la 1.1 a la 2 sin pasar por la v1, y de regreso a la v1

La 1.1 se aplica con el script de la raíz. La 2 se aplica después con el de `revisiones/rev-2/`, que reconoce la huella de la 1.1 como "anterior", conserva las copias de la v1 y solo agrega una línea al estado. El `regresar-a-v1.sh` de la raíz (el de la 1.1) **se niega** con la 2 puesta y no cambia nada: hay que usar el de `revisiones/rev-2/`.

```
################ 2) revisión 2 como actualización de la 1.1: revisiones/rev-2/actualizar-a-v2.sh SIN --aplicar
Barra v2 de MTMR (modo: simular)
ENSAYO: HOME falso (…): no se toca nada real y no se mira MTMR ni el vigía.

== Comprobaciones (no cambian nada) ==
  ok: huella igual a la revisada: items-v2.json (2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b)
  ok: huella igual a la revisada: acciones.sh (70b66bbcf1e927ab4ba2e1beee04e7f08f8c872f0faa38ca7d3f4c18ed8d10fa)
  ok: huella igual a la revisada: sesion-claude.py (18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197)
  ok: existe claude-barra.py (lo usa el preset)
  ok: existe ram.py (lo usa el preset)
  ok: existe forzar.sh (lo usa el preset)
  ok: existe brillo.py (lo usa el preset)
  ok: el preset instalado es una revisión anterior de la v2 (3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658): se actualiza; las copias de la v1 se conservan
  ok: ya tiene candado: acciones.sh
  ok: ya tiene candado: sesion-claude.py
```

```
== estado con la 2 puesta
-r--r--r-- uchg  2a6277585b97  Library/Application Support/MTMR/items.json
-r--r--r-- uchg  14087ef2568a  touchbar/instalador/instalado.sha256
-r--r--r-- uchg  ea3601a928c1  touchbar/scripts/ram.py
-r--r--r-- uchg  05966f35776d  touchbar/scripts/claude-barra.py
-r--r--r-- uchg  6f8d159ebb10  touchbar/mtmr/color/acciones.sh
-r--r--r-- uchg  31e91542987c  touchbar/mtmr/color/forzar.sh
-r--r--r-- uchg  3fb1ace31d2b  touchbar/mtmr/color/brillo.py
-r--r--r-- uchg  70b66bbcf1e9  touchbar/mtmr/color/v2/acciones.sh
-r--r--r-- uchg  18148f807064  touchbar/mtmr/color/v2/sesion-claude.py
shasum -c: 13 archivos en OK
== estado para regresar (conserva las copias de la v1 y anota la actualización)
fecha=AAAAMMDD-HHMMSS
items_respaldo=…/touchbar/mtmr/color/v2/respaldos/items-antes-v2-AAAAMMDD-HHMMSS.json
manifiesto_respaldo=…/touchbar/mtmr/color/v2/respaldos/instalado-antes-v2-AAAAMMDD-HHMMSS.sha256
cambiando=items
listo=items
bloqueado=…/touchbar/mtmr/color/v2/acciones.sh
bloqueado=…/touchbar/mtmr/color/v2/sesion-claude.py
actualizacion=AAAAMMDD-HHMMSS desde=3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658
cambiando=items
listo=items

################ 4) otra vez --aplicar
  ok: ya tiene candado: sesion-claude.py

No hay nada que hacer.
```

```
################ 5) el regresar-a-v1.sh de la RAÍZ (1.1) con la 2 puesta: se niega y no toca nada
== Comprobaciones (no cambian nada) ==
  ok: copia del preset de la v1: …/touchbar/mtmr/color/v2/respaldos/items-antes-v2-AAAAMMDD-HHMMSS.json
  ok: copia del manifiesto de la v1: …/touchbar/mtmr/color/v2/respaldos/instalado-antes-v2-AAAAMMDD-HHMMSS.sha256
  BLOQUEO: el items.json instalado no es el de la v2 ni el de la v1 (huella 2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b): no lo piso

BLOQUEADO: 1 problema(s) arriba. Así no se regresa.
>> IDÉNTICO a la 2 (el regresar de la 1.1 no cambió nada): huellas, permisos y candados
```

```
== estado después de regresar
-r--r--r-- uchg  20de87e14a3d  Library/Application Support/MTMR/items.json
-r--r--r-- uchg  6d7f5da2dd9f  touchbar/instalador/instalado.sha256
-r--r--r-- uchg  ea3601a928c1  touchbar/scripts/ram.py
-r--r--r-- uchg  05966f35776d  touchbar/scripts/claude-barra.py
-r--r--r-- uchg  6f8d159ebb10  touchbar/mtmr/color/acciones.sh
-r--r--r-- uchg  31e91542987c  touchbar/mtmr/color/forzar.sh
-r--r--r-- uchg  3fb1ace31d2b  touchbar/mtmr/color/brillo.py
-rw-r--r-- -  70b66bbcf1e9  touchbar/mtmr/color/v2/acciones.sh
-rw-r--r-- -  18148f807064  touchbar/mtmr/color/v2/sesion-claude.py
  …/Library/Application Support/MTMR/items.json: OK
  …/touchbar/scripts/claude-barra.py: OK
  …/touchbar/scripts/iconos/error.png: OK
  …/touchbar/scripts/iconos/listo.png: OK
  …/touchbar/scripts/iconos/te-necesita.png: OK
  …/touchbar/scripts/iconos/trabajando-1.png: OK
  …/touchbar/scripts/iconos/trabajando-2.png: OK
  …/touchbar/scripts/ram.py: OK
  …/touchbar/mtmr/color/acciones.sh: OK
  …/touchbar/mtmr/color/forzar.sh: OK
  …/touchbar/mtmr/color/brillo.py: OK
>> IDÉNTICO a lo de antes de aplicar nada (la v1): huellas, permisos y candados
```

### 3.3 Volver a la 1.1 (después de la 2)

Para quedarse con lo de la 1.1 sin la música nueva: `revisiones/rev-2/regresar-a-v1.sh --aplicar` (queda la v1) y luego el `actualizar-a-v2.sh --aplicar` de la raíz. Queda **idéntica a la 1.1 de la primera vez**, y el `regresar-a-v1.sh` de la raíz la deja otra vez en la v1:

```
################ 8) volver a la 1.1: el actualizar-a-v2.sh de la raíz --aplicar (después de regresar a la v1)
  ok: shasum -c instalado.sha256: 13 archivos en OK, ninguno distinto
>> IDÉNTICO a la 1.1 de la primera vez: huellas, permisos y candados
shasum -c: 13 archivos en OK
################ 9) y otra vez a la v1 con el regresar-a-v1.sh de la raíz (1.1)
  ok: shasum -c: 11 archivos en OK, ninguno distinto
>> IDÉNTICO a lo de antes de aplicar nada (la v1): huellas, permisos y candados
```

En `respaldos/` quedan las copias de las dos aplicaciones de la 1.1 (la primera y la de este paso) y los estados archivados (`ULTIMO-APLICADO-regresado-…`); no estorban: `actualizar-a-v2.sh` solo se niega si hay un `ULTIMO-APLICADO.txt` sin regresar.

## 4. Cortes bruscos (`kill -9`)

`revisiones/rev-2/actualizar-a-v2.sh --aplicar` se mata con `kill -9` después de cada una de sus líneas de salida y a mitad de la copia del preset (armada a mano: 4000 bytes, sin candado y sin el "listo=items" de esa aplicación). Después de cada corte, `revisiones/rev-2/regresar-a-v1.sh --aplicar` tiene que dejar todo **como estaba antes de aplicar nada** (la v1): huellas, permisos y candados idénticos y `shasum -c` en OK. Dos caminos: directo (v1 a 2) y desde la 1.1 (la 1.1 se aplica completa y se corta la actualización).

```
[directo] actualizar-a-v2.sh --aplicar (revisión 2) imprime 45 líneas; se corta después de cada una
[directo] cortes entre líneas: 46 casos, 0 fallaron
[directo] corte a mitad de la copia del preset: regresó todo como estaba
FIN codigo=0
[desde-1.1] actualizar-a-v2.sh --aplicar (revisión 2) imprime 40 líneas; se corta después de cada una
[desde-1.1] cortes entre líneas: 41 casos, 0 fallaron
[desde-1.1] corte a mitad de la copia del preset: regresó todo como estaba
FIN codigo=0
```

## 5. El guion de progreso (reloj y Spotify de mentira)

El guion de producción se compila una vez y se ejecuta muchas veces (`load script` y `run`: las `property` se conservan, como hace MTMR con su `NSAppleScript`, `AppleScriptTouchBarItem.swift:15-37,72-92`). Solo cambian tres pedazos, que están marcados en el guion: la hora (`-- [RELOJ]`, la da el conductor, con la parte entera como la daría `current date`), lo que se le pregunta a Spotify (`-- [SPOTIFY-INICIO]` a `-- [SPOTIFY-FIN]`: un doble con el mismo `try` y `on error`, sin ningún `tell application`) y nada más; el archivo de marca se lee de verdad. **El bloque que habla con Spotify solo se compiló, no se corrió** (no se manda ningún evento a Spotify).

Principal (las mismas 39 pruebas con el guion del panel dan 39 de 39; con el guion de D, las 35 que ya existían pasan y fallan las 4 de la sección 5.4):

```
OK     suena 60 s, fase 0.00, duración en s                           saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.00, duración en ms                          saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.25, duración en s                           saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.25, duración en ms                          saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.50, duración en s                           saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.50, duración en ms                          saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.75, duración en s                           saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     suena 60 s, fase 0.75, duración en ms                          saltos=0 retrocesos=0 diferencia máxima con la real=1 s consultas a Spotify=12 (en 60 s: 1 + 60/5 = 13)
OK     duración 215000 (ms) se toma como 215 s                        primer texto: "1:23 ▮▮▮▯▯▯▯▯"
OK     pausa hecha en Spotify (fase 0.0)                              se vio como pausa a los 3.0 s (tope 5 s + 0.7 s); contador quieto en 101
OK     pausa hecha en Spotify (fase 0.3)                              se vio como pausa a los 3.3 s (tope 5 s + 0.7 s); contador quieto en 101
OK     pausa hecha en Spotify (fase 0.6)                              se vio como pausa a los 2.9 s (tope 5 s + 0.7 s); contador quieto en 101
OK     pausa hecha en Spotify (fase 0.9)                              se vio como pausa a los 3.2 s (tope 5 s + 0.7 s); contador quieto en 101
OK     pausa con el botón (deja la marca), fase 0.0                   se vio a los 0.2 s (un intervalo de 0.7 s como mucho)
OK     pausa con el botón (deja la marca), fase 0.5                   se vio a los 0.7 s (un intervalo de 0.7 s como mucho)
OK     pausa y reanuda con el botón: sigue desde donde quedó          quieto en 93; al reanudar muestra 93; saltos=0 retrocesos=0
OK     salto de +10 con el botón, la marca ya existía, fase 0.0       el contador mostró el salto a los 0.0 s (tope 0.7 s)
OK     salto de +10 con el botón, la marca ya existía, fase 0.5       el contador mostró el salto a los 0.5 s (tope 0.7 s)
OK     salto de +10 con el botón, primera acción (no había marca), fase 0.0 el contador mostró el salto a los 0.0 s (tope 7.7 s)
OK     salto de +10 con el botón, primera acción (no había marca), fase 0.5 el contador mostró el salto a los 5.4 s (tope 7.7 s)
OK     cambio de canción sin botón: el contador vuelve a cerca de 0, fase 0.0 se vio a los 0.5 s (tope 5 s + 0.7 s)
OK     al final de la canción el contador no pasa de la duración, fase 0.0 máximo mostrado antes del cambio: 214 de 215
OK     cambio de canción sin botón: el contador vuelve a cerca de 0, fase 0.5 se vio a los 0.3 s (tope 5 s + 0.7 s)
OK     al final de la canción el contador no pasa de la duración, fase 0.5 máximo mostrado antes del cambio: 214 de 215
OK     Spotify cerrado                                                texto: "Spotify"; consultas=2 en 10 s
OK     sin permiso de Automatización (-1743)                          texto: "Dar permiso"
OK     error de tiempo agotado (-1712) se muestra como Spotify        texto: "Spotify"
OK     Spotify abierto pero parado (sin canción)                      texto: "Spotify"
OK     ningún texto vacío en 12 corridas de estados distintos         204 textos revisados
OK     salto hecho en la app de Spotify (sin botón), fase 0.0         se vio a los 0.3 s (tope 5 s + 0.7 s)
OK     salto hecho en la app de Spotify (sin botón), fase 0.5         se vio a los 0.1 s (tope 5 s + 0.7 s)
OK     canción de 754 s: sin saltos ni retrocesos                     primer texto "1:40 ▮▯▯▯▯▯▯"
OK     canción de 4000 s: sin saltos ni retrocesos                    primer texto "0:01:40 ▯▯▯▯▯"
OK     termina la última canción y Spotify queda parado, fase 0.0     se vio "Spotify" a los 1.4 s; 4 preguntas en los 20 s siguientes (cada 5 s: 4)
OK     Spotify se queda "sonando" en el final de la canción, fase 0.0 20 preguntas en 20 s (esperado: una por segundo, tope de 15 a 21; con solo la pregunta por reloj serían 4)
OK     pausa antes del final, fase 0.0: sin preguntas de más          4 preguntas en 20 s (cada 5 s: 4)
OK     termina la última canción y Spotify queda parado, fase 0.5     se vio "Spotify" a los 1.2 s; 4 preguntas en los 20 s siguientes (cada 5 s: 4)
OK     Spotify se queda "sonando" en el final de la canción, fase 0.5 20 preguntas en 20 s (esperado: una por segundo, tope de 15 a 21; con solo la pregunta por reloj serían 4)
OK     pausa antes del final, fase 0.5: sin preguntas de más          4 preguntas en 20 s (cada 5 s: 4)

39 pruebas, 0 fallaron
```

### 5.1 Textos y anchos

Textos de los estados (principal y panel; las cifras con sus espacios finos, aquí sin ellos): suena `1:25 ▮▮▮▯▯▯▯▯` y `1:25 ▮▮▮▮▮▯▯▯▯▯▯▯ 3:35`; pausa `1:23‖▮▮▮▯▯▯▯▯`; canción de 12:34 `1:42 ▮▯▯▯▯▯▯` (7 celdas) y `1:42 ▮▯▯▯▯▯▯▯▯▯ 12:34`; de 1:06:40 `0:01:42 ▯▯▯▯▯` y `0:01:42 ▯▯▯▯▯▯▯ 1:06:40`; al final `3:35 ▮▮▮▮▮▮▮▮`; cerrado `Spotify`; sin permiso `Dar permiso`. Ancho de 598 textos de una canción de 599 s medidos con AppKit (`medir-glifos`):

```
textos medidos: 598; ancho mínimo 110.230 pt, máximo 112.134 pt, diferencia total 1.904 pt
cambio de un segundo al siguiente: máximo 0.718 pt, promedio 0.262 pt; centrado: se mueve la mitad: máximo 0.359 pt
SIN las compensaciones de espacio fino (mismos textos sin ellas): diferencia total 8.086 pt; cambio máximo entre segundos 2.659 pt (centrado: 1.329 pt)
(panel)
textos medidos: 598; ancho mínimo 182.468 pt, máximo 184.373 pt, diferencia total 1.904 pt
cambio de un segundo al siguiente: máximo 0.718 pt, promedio 0.262 pt; centrado: se mueve la mitad: máximo 0.359 pt
SIN las compensaciones de espacio fino (mismos textos sin ellas): diferencia total 8.086 pt; cambio máximo entre segundos 2.659 pt (centrado: 1.329 pt)
```

Con canciones de 10 min o más y de una hora o más, el peor caso es 112.52 pt en la barra principal (bisel de 136 − 2 = 134: holgura 21.5 pt) y 184.78 pt en el panel (bisel de 205: holgura 20.2 pt); el mínimo que pide el validador es 17.

### 5.2 Qué pasa sin Spotify abierto y sin el permiso

Con el doble: **Spotify cerrado** el botón dice `Spotify` y solo se pregunta si está abierto (cada 5 s: 2 preguntas en 10 s); **sin permiso** (error -1743) dice `Dar permiso`; **tiempo agotado** (-1712) o **abierto sin canción** dicen `Spotify`; en ningún estado devuelve texto vacío (204 textos revisados). Los botones avisan con una notificación (sección 6): "Spotify no está abierto. Toca el botón verde de música para abrirlo.", "Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Automatización." o "Spotify no tiene una canción cargada.".

### 5.3 Al terminar la canción

Ver 2.3. Además: si Spotify queda parado al terminar la última canción, el botón dice `Spotify` a los 1.2 a 1.4 s y después se pregunta cada 5 s, no cada segundo; si Spotify se quedara diciendo "suena" en la posición final, se pregunta cada segundo (20 en 20 s: el tope); con la música en pausa antes del final no hay preguntas de más.

### 5.4 El guion de D contra las mismas pruebas

```
FALLÓ  termina la última canción y Spotify queda parado, fase 0.0     se vio "Spotify" a los 4.2 s; 4 preguntas en los 20 s siguientes (cada 5 s: 4)
FALLÓ  Spotify se queda "sonando" en el final de la canción, fase 0.0 4 preguntas en 20 s (esperado: una por segundo, tope de 15 a 21; con solo la pregunta por reloj serían 4)
FALLÓ  termina la última canción y Spotify queda parado, fase 0.5     se vio "Spotify" a los 4.0 s; 4 preguntas en los 20 s siguientes (cada 5 s: 4)
FALLÓ  Spotify se queda "sonando" en el final de la canción, fase 0.5 4 preguntas en 20 s (esperado: una por segundo, tope de 15 a 21; con solo la pregunta por reloj serían 4)
39 pruebas, 4 fallaron
```

### 5.5 Costo de una ejecución

`arnes-osa` (compila una vez, ejecuta 400 veces) sobre los dobles de D con el guion de D y con el nuevo, tres corridas alternadas, CPU media por ejecución: **207, 213, 217 µs** contra **213, 209, 217 µs**. La pregunta de más no cuesta nada que se mida.

## 6. `musica-saltar <segundos>` con `TB_SIMULAR` (no se habla con Spotify)

La cuenta del destino corre con el mismo AppleScript que usa el camino de verdad (el manejador `destino`), pero sin hablar con Spotify; `TB_POS` y `TB_DUR` ponen la posición y la duración. Repetido por D2 con `probar_saltar.sh` de D; la salida es idéntica a la que guardó D:

```
== destinos (posición 83.7 s, canción de 215 s)
-10                                                        -> simulado: saltar -10 s desde 83.7 s en una canción de 215 s: destino 73.7 s
+10                                                        -> simulado: saltar 10 s desde 83.7 s en una canción de 215 s: destino 93.7 s
10 (sin signo)                                             -> simulado: saltar 10 s desde 83.7 s en una canción de 215 s: destino 93.7 s
-30                                                        -> simulado: saltar -30 s desde 83.7 s en una canción de 215 s: destino 53.7 s
+30                                                        -> simulado: saltar 30 s desde 83.7 s en una canción de 215 s: destino 113.7 s
== topes
-10 cerca del principio (3.5 s)                            -> simulado: saltar -10 s desde 3.5 s en una canción de 215 s: destino 0 s
-30 en el segundo 0                                        -> simulado: saltar -30 s desde 0 s en una canción de 215 s: destino 0 s
+30 cerca del final (200 s de 215)                         -> simulado: saltar 30 s desde 200 s en una canción de 215 s: destino 214.0 s
+10 justo en 214.5 s                                       -> simulado: saltar 10 s desde 214.5 s en una canción de 215 s: destino 214.0 s
+1 desde 213 s (214 es el último permitido)               -> simulado: saltar 1 s desde 213 s en una canción de 215 s: destino 214.0 s
-5000 (se recorta a -3600)                                 -> simulado: saltar -3600 s desde 500 s en una canción de 900 s: destino 0 s
+5000 (se recorta a +3600) en 215 s                        -> simulado: saltar 3600 s desde 83.7 s en una canción de 215 s: destino 214.0 s
-0                                                         -> simulado: saltar -0 s desde 83.7 s en una canción de 215 s: destino 83.7 s
== argumentos que no valen
(sin argumento)                                            -> AVISO: Salto no válido: "". Usa un número entero de segundos, por ejemplo -10 o 30.
abc                                                        -> AVISO: Salto no válido: "abc". Usa un número entero de segundos, por ejemplo -10 o 30.
2.5 (decimales no)                                         -> AVISO: Salto no válido: "2.5". Usa un número entero de segundos, por ejemplo -10 o 30.
10; touch x                                                -> AVISO: Salto no válido: "10; touch x". Usa un número entero de segundos, por ejemplo -10 o 30.
9999999 (7 cifras)                                         -> AVISO: Salto no válido: "9999999". Usa un número entero de segundos, por ejemplo -10 o 30.
--10                                                       -> AVISO: Salto no válido: "--10". Usa un número entero de segundos, por ejemplo -10 o 30.
== Spotify cerrado y permiso
Spotify cerrado                                            -> AVISO: Spotify no está abierto. Toca el botón verde de música para abrirlo.
falta Automatización                                      -> AVISO: Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seg
== las otras acciones de música dejan la marca
musica (⏯)                                               -> simulado: [/usr/bin/osascript] [-e] [tell application id "com.spotify.client" to playpause]
musica-anterior                                            -> simulado: [/usr/bin/osascript] [-e] [tell application id "com.spotify.client" to previous track]
musica-siguiente                                           -> simulado: [/usr/bin/osascript] [-e] [tell application id "com.spotify.client" to next track]
musica-abrir                                               -> simulado: [/usr/bin/open] [-a] [Spotify]
Spotify cerrado + ⏯                                      -> simulado: [/usr/bin/open] [-a] [Spotify]
```

## 7. Botones de Claude con `TB_SIMULAR` (no se teclea nada)

`acciones.sh` y `sesion-claude.py` no cambiaron (mismas huellas que en la 1.1). Se repitió `probar_claude.sh` de D (sesión lista, trabajando, que te necesita, tty sin sesión, proceso muerto, dos sesiones en la misma tty, Chrome al frente, app al frente desconocida, ttys con forma rara, permisos que fallan, cambio de pestaña antes de teclear y antes del Return): **86 líneas de salida, 0 diferencias** contra la salida que guardó D. Teclear de verdad en Terminal sigue sin probarse.

## 8. Validadores

`validar_v2.py` sobre `revisiones/rev-2/items-v2.json` (el de la v1 con las reglas nuevas: llenar el ancho sin pasarse, holgura del texto, ningún emoji solo, "▸" con width), usando el `acciones.sh` de la raíz:

```
Barra capturas         1085 pt de 1085 (hueco 0)
Barra claudes          1085 pt de 1085 (hueco 0)
Barra control          1085 pt de 1085 (hueco 0)
Barra control/mas      1085 pt de 1085 (hueco 0)
Barra control/musica   1085 pt de 1085 (hueco 0)
Barra principal        1085 pt de 1085 (hueco 0)
Elementos: 71 en total; grupos anidados: ['🟩 Música ▸', 'Más ▸']
Contraste más bajo del texto blanco: #12843C 4.78:1; #12843C 4.78:1; #12843C 4.78:1
Guiones de AppleScript compilados sin correr (osacompile): 14 distintos
INFO        [1]: intervalo 0.5 s, el comando corre cada 5.0 s
INFO        [2].items[2]: intervalo 0.5 s, el comando corre cada 3.0 s
INFO        [2].items[3]: intervalo 0.5 s, el comando corre cada 3.0 s
INFO        [2].items[4]: intervalo 0.5 s, el comando corre cada 3.0 s
INFO        [2].items[5]: intervalo 0.5 s, el comando corre cada 3.0 s
INFO        [3]: intervalo 1 s, el comando corre cada 10.0 s
AVISO       holgura principal#3: '': width 100 y contenido 86.0 (holgura 14.0, mínimo recomendado 17): el texto podría cortarse
AVISO       acciones.sh: acciones que ningún botón llama: ['brillo-mas', 'brillo-menos', 'volumen-mas', 'volumen-menos']
0 error(es), 2 aviso(s)
```

Las 13 fallas hechas a propósito de D (`probar_validador_v2.py`) se repitieron sobre el preset final: **13 de 13 rechazadas**. Y 9 más, de lo que cambia esta revisión (`herramientas-rev2/probar_validador_musica.py`):

```
OK     progreso del panel se pasa 10 pt                                               rechazado ERROR       REGLA       ancho control/musica: se pasa 10 pt del ancho
OK     progreso del panel deja 10 pt de hueco                                         rechazado ERROR       REGLA       ancho control/musica: queda un hueco negro de
OK     progreso de la barra principal deja 10 pt de hueco                             rechazado ERROR       REGLA       ancho principal: queda un hueco negro de 10 p
OK     progreso principal con refreshInterval 0.2 s                                   rechazado ERROR       REGLA       [12].refreshInterval: 0.2 s: el piso medido p
OK     −10 de la barra principal sin ícono y solo con emoji                           rechazado ERROR       REGLA       [8].title: el título '🔙' termina en un emoji 
OK     −30 del panel llama a musica-saltar con otro número (válido: no debe fallar)   aceptado  
OK     progreso sin la cuenta por reloj (property tPregunta)                          rechazado ERROR       REGLA       [12].refreshInterval: 0.7 s: nada se refresca
OK     botón de salto con una acción que no existe                                    rechazado ERROR       REGLA       [4].items[9].items[2].actions[0]: acciones.sh
OK     progreso sin width                                                             rechazado ERROR       REGLA       ancho principal: se pasa 3 pt del ancho de la
9 de 9 como se esperaba
```

`~/touchbar/herramientas/validar-mtmr.py` (el validador general, con las reglas de la v1) da 30 REGLA sobre este preset: todas por reglas que la v2 cambia a propósito (refresco más rápido que 3 s del muñequito, el guardián y el progreso; "grupo dentro de grupo: no probado", que ya estaba en la v1; el presupuesto de 60 pt de margen y "no cabe", cuando la v2 llena los 1085 pt; además suma 8 pt dos veces entre la izquierda, el centro y la derecha, y con la zona derecha vacía solo hay una separación: `BasicView.swift:27-29` arma un `NSStackView` con `leftItems + [scrollArea] + rightItems` y 8 pt entre las vistas que existen, 744 + 341 = 1085 y no 1093). No es el validador de esta revisión.

## 9. Anchos

Suma independiente de `validar_v2.py` y de `vista-v2` (`herramientas-rev2/sumas_anchos.py`: lee los `width` del JSON y aplica el modelo medido en la foto real: bisel = `width` − 2; 8 pt entre botones de la izquierda y de un panel; el centro empieza 8 pt después del último de la izquierda; 1 pt entre los del centro; el ✕ mide 30 pt):

```
principal: izquierda 7 botones = 48+124+110+100+110+128+68 + 6 x 8 = 736; el centro empieza en 744; 6 botones del centro = 40+40+40+40+40+136 + 5 x 1 = 341; fin = 1085 de 1085 (hueco 0)
Claudes           8 botones = 48+30+176+176+176+176+124+123 + 7 x 8 = 1085 de 1085 (hueco 0)
Control          11 botones = 48+30+72+72+72+135+115+150+72+120+119 + 10 x 8 = 1085 de 1085 (hueco 0)
Control/Música   16 botones = 48+30+44+44+44+44+44+44+44+44+44+44+44+64+132+207 + 15 x 8 = 1085 de 1085 (hueco 0)
Control/Más      10 botones = 48+30+136+131+119+119+162+101+91+76 + 9 x 8 = 1085 de 1085 (hueco 0)
Capturas         13 botones = 48+30+62+87+86+52+84+52+103+124+110+99+52 + 12 x 8 = 1085 de 1085 (hueco 0)
TODAS suman 1085
```

El panel Música suma 16 botones: 965 pt de botones + 15 × 8 = 1085. La barra principal sigue llena: 744 + 341 = 1085, con los "▸" de 110, 110 y 128 pt. El modelo se comprobó de nuevo contra la foto real de la v1 (`vistas/foto-real-v1-principal.png`, con los "▸" reales puestos en una copia del preset de la v1): `comparar-foto.py` da los 11 botones con diferencia 0.0 pt y 87.0 pt de negro al final (86 + 1 de bisel). Lo que **no** está comprobado es el borde derecho: que la barra real admita 1085 pt completos (`RESPUESTAS-MTMR.md`, 5.2).

## 10. Reproducibilidad

Con `herramientas/armar_todo.sh --rev 2 --anteriores 3a72686a…` de la raíz, **sin parche**, salieron idénticos byte por byte a lo que dejó D: `items-v2.json` (`1d30572f…`), `acciones.sh`, `sesion-claude.py`, `actualizar-a-v2.sh`, `regresar-a-v1.sh`, los 14 guiones y las 9 vistas `vista-v2-*.png`. Con el parche de `parches/herramientas.diff` aplicado a una copia de `herramientas/` salen los de esta carpeta: cambian solo los dos guiones de progreso, las dos vistas de estados, la huella del preset y la línea `sha_items` de los dos scripts (los scripts son los de D con las correcciones 2.1 y 2.2, comparados línea por línea). La batería propia de D (`preparar_v2.py probar`: invariantes de los 170 cuadros, 5184 etiquetas contra la réplica de Python, ancho de las etiquetas) se corrió sobre la plantilla nueva: **0 errores, 0 distintos**.

## 11. Costos medidos hoy (detalle en `DISENO-V2.md`, sección 6)

MTMR real con la v1 puesta (solo lectura con `ps`, 2 min, 2026-10-24 de 13:11 a 13:13):

```
ventanas de 30 s: 2.17 %  1.60 %  1.73 %  1.93 %  (de un núcleo)
promedio de 2 min: 1.86 %
```

Python como lo lanzan el muñequito y el guardián (`herramientas-rev2/medir_python.py`, CPU de usuario más sistema de los hijos, promedio de 12 corridas, con otras sesiones usando la Mac). La muestra 2 se tomó unos 20 min después de la 1:

```
muestra 1:
sh -c: nada (solo /bin/sh)                                     CPU    5.8 ms   reloj    7.7 ms
python3 del sistema (shim) -c pass                             CPU   35.3 ms   reloj   40.8 ms
python3 directo (CommandLineTools) -c pass                     CPU   27.6 ms   reloj   31.3 ms
claude-barra.py resumen (como lo lanza el muñequito)           CPU   53.6 ms   reloj   59.6 ms
claude-barra.py resumen con python directo                     CPU   50.0 ms   reloj   54.0 ms
ram.py con estado vacío (corre ps)                             CPU   98.7 ms   reloj  105.1 ms
ram.py repetido dentro de 30 s (sin ps)                        CPU   79.7 ms   reloj   84.4 ms
muestra 2:
sh -c: nada (solo /bin/sh)                                     CPU    7.5 ms   reloj    9.7 ms
python3 del sistema (shim) -c pass                             CPU   45.5 ms   reloj   51.7 ms
python3 directo (CommandLineTools) -c pass                     CPU   36.4 ms   reloj   40.7 ms
claude-barra.py resumen (como lo lanza el muñequito)           CPU   58.6 ms   reloj   63.8 ms
claude-barra.py resumen con python directo                     CPU   51.1 ms   reloj   54.9 ms
ram.py con estado vacío (corre ps)                             CPU   84.3 ms   reloj   89.2 ms
ram.py repetido dentro de 30 s (sin ps)                        CPU   91.1 ms   reloj   96.0 ms
```

## 12. Lo real no se tocó

Comprobado al terminar (y de nuevo al entregar) con comandos de solo lectura (`shasum -c`, `ls -lO`, `shasum -a 256`, `ls`, `pgrep`):

```
shasum -c del instalado.sha256 real: 11 archivos en OK, 0 distintos
items.json real: -r--r--r-- uchg, huella 20de87e1… (la de la v1: 20de87e1…)
instalado.sha256 real: -r--r--r-- uchg
v2/respaldos/ real: no existe (no se aplicó nada)
marca de la música real (/tmp/touchbar-501/musica-salto): no existe (ninguna acción real corrió)
raíz de v2/: los 10 archivos tienen la misma huella que al empezar (3a72686a…, 70b66bbc…, 18148f80…, …)
MTMR sigue corriendo (no se tocó)
```

## 13. Lo que no se ensayó

- Nada con MTMR abierta ni con la Touch Bar real: cómo MTMR carga el preset nuevo, que los botones nuevos funcionen, el borde derecho de la barra, la separación de 8 pt entre botones de un panel (SUPUESTO 1) y los permisos de macOS.
- Spotify: ningún evento. Sin comprobar: la unidad de `duration of current track` (el diccionario dice segundos; el guion acepta segundos o milisegundos), que `set player position` funcione en pausa y con anuncios, y qué hace Spotify al llegar al final de una canción por un salto. El bloque del guion que habla con Spotify solo se compiló.
- Teclear de verdad: `/clear` y `Cierre` solo se probaron con `TB_SIMULAR` y compilando el guion que teclea.
- Lo que gasta el servidor de la Touch Bar y los eventos a Spotify (CPU).
- `sdef /Applications/Spotify.app`: no corre en esta Mac (solo hay las herramientas de línea de comandos); se leyó `Spotify.sdef` del paquete de la app [NO ENCONTRADO el comando].
