#!/bin/sh
# Pasa la Touch Bar a la v3: reemplaza el preset instalado de MTMR por items-v3.json (el que está junto a este script) y le pone candado a los seis archivos
# de v3/ que el preset lanza o lee (acciones.sh, claude-barra.py, sesion-claude.py, ram.py, pegar.applescript y prompts/goal.md), con el mismo candado y el
# mismo formato de instalado.sha256 que usan instalar.sh y actualizar-a-v2.sh. Solo parte de la v2 revisión 2 (el preset que está instalado hoy): con otro preset instalado se niega. No abre ni cierra MTMR.
#
# Uso:  sh actualizar-a-v3.sh              enseña lo que haría, sin tocar nada
#       sh actualizar-a-v3.sh --aplicar    lo hace
#
# Antes de --aplicar (LEEME.md, 'Cómo aplicarla'): touch instalador/siempre/PAUSA (el vigía reabre MTMR cuando se cierra; con PAUSA no hace nada) y cierra
# MTMR (ícono en la barra de menús > Quit). Después: open /Applications/MTMR.app (con la ruta completa: hay varias copias de MTMR registradas) y borra PAUSA.
# Para volver a la v2 revisión 2: sh regresar-a-v2.sh --aplicar
#
# Un corte a la mitad (kill -9, apagón) nunca deja el preset ni el manifiesto cortados: cada uno se copia a un archivo temporal junto al original, se
# comprueba su huella y se cambia de lugar con mv, que es de un solo paso. En todo momento el preset es o el de la v2 o el de la v3, completo. Además el
# estado para regresar (respaldos/ULTIMO-APLICADO.txt) se escribe de una sola vez, y se completa línea por línea ANTES de cada cambio: 'temporal=' antes de
# crear un archivo temporal, 'cambiando=items' antes de reemplazar el preset ('listo=items' al terminar), 'bloqueado=<modo> <ruta>' antes de cada candado.
# Si esto se detiene a la mitad, regresar-a-v2.sh lo deshace (también un preset cortado por otra causa: 'cambiando=' sin su 'listo=').
#
# Todas las rutas salen de $HOME: con un HOME falso (un ensayo) todo ocurre dentro de esa carpeta y no se toca nada real. En ese caso MTMR y el vigía no se
# miran de verdad, porque lo que se cambia no es lo que MTMR lee: V3_ENSAYO_MTMR=corriendo simula que MTMR está abierta y V3_ENSAYO_VIGIA=cargado, que el
# vigía está cargado (con un HOME de verdad esas dos variables no hacen nada).

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

if [ "$(id -u)" -eq 0 ]; then echo "No lo corras con sudo: MTMR y sus archivos son de tu cuenta."; exit 2; fi
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1

# Lo que se revisó. Si algo no coincide, el script se niega.
# Huellas del 2026-11-10 (con el botón 🎯 Goal y la copia de ram.py de la v3; las de antes, 20e9c69c… y 59282e29…, eran de antes de Goal: ENSAYO.md).
sha_items=2b8f3b7520ade852bab8ff18c14eff341e63273be14e212100335d8623ca9309      # items-v3.json
sha_acciones=a0f2e09e6e5eeb6f1b7c04ff987d607f7c957427b0dcd70a18852674477050e4   # acciones.sh
sha_barra=0797b74d86104ee8a80cbf40d7c836a03ceafd6dafb7336d6250ebd8136872b8      # claude-barra.py de la v3 (copia del de scripts/, que no se toca)
sha_sesion=18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197     # sesion-claude.py
sha_ram=e4ad51151d42803a8d559f761b745d3a558fc1e4c0f4d613409f6c2c0b42af2f        # ram.py de la v3 (lo llama 'liberar'; el guardián sigue con scripts/ram.py)
sha_pegar=a1b982ead718c89f3d9967e4c47ebaae6318b820a4b41b13f91470711c1c07c0      # pegar.applescript (lo llama 🎯 Goal)
sha_goal=f9a44c3ea45ec69bc0e011f54824561b6366c76d5b753450a24fbdb30c4af54b       # prompts/goal.md (el prompt que pega 🎯 Goal)
sha_rev2=2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b       # items-v2.json de la revisión 2: el preset instalado hoy
sha_v1=20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17         # el de la v1 (solo para decir qué hacer si es el que está)
sha_rev11=3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658      # el de la revisión 1.1 de la v2 (ídem)

touchbar="$HOME/touchbar"
# La raíz de v3/: ahí viven los archivos que llama el preset con su ruta absoluta y respaldos/ (el estado para regresar). Siempre es esta carpeta.
raiz="$touchbar/mtmr/color/v3"
nuevo="$aqui/items-v3.json"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
pausa="$touchbar/instalador/siempre/PAUSA"
respaldos="$raiz/respaldos"
estado="$respaldos/ULTIMO-APLICADO.txt"
# los archivos de v3/ que MTMR lanza o lee (con su permiso de Accesibilidad): llevan candado y huella, como los de scripts/ y los de v2/. Salen de lo que
# llaman items-v3.json (acciones.sh y claude-barra.py) y acciones.sh ($aqui/sesion-claude.py, $aqui/ram.py, $aqui/pegar.applescript, $aqui/prompts/goal.md).
archivos_v3="$raiz/acciones.sh
$raiz/claude-barra.py
$raiz/sesion-claude.py
$raiz/ram.py
$raiz/pegar.applescript
$raiz/prompts/goal.md"
# lo que el preset llama desde fuera de v3/ y no cambia (con candado y en el manifiesto desde la v1)
dependencias="$touchbar/scripts/ram.py
$touchbar/mtmr/color/forzar.sh
$touchbar/mtmr/color/brillo.py"
# lo que la v3 usa y vive fuera de v3/ sin candado ni huella: si faltan, la barra sigue (no registra toques y los lugares de Claudes salen 'sesión·N')
opcionales="$touchbar/uso/registrar.py
$touchbar/uso/uso_nucleo.py"
tmp_items="$items.v3-nuevo"
tmp_manifiesto="$manifiesto.v3-nuevo"

uso="Uso: sh actualizar-a-v3.sh [--aplicar]"
modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "$uso"; exit 2; }; modo=aplicar ;;
  *) echo "$uso"; exit 2 ;;
esac

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }
huella() { shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

# Apunta una línea en el estado para regresar. Se llama ANTES del cambio que describe: si lo que sigue falla o se corta, regresar-a-v2.sh ya sabe que
# existe (y lo que no llegó a hacerse lo deshace sin daño).
anotar_estado() {
  if [ "$modo" = aplicar ]; then
    echo "$1" >> "$estado" || { echo "  FALLÓ: no pude escribir en $estado"; exit 1; }
  else
    echo "  anotaría en $estado: $1"
  fi
}

# Comprueba que una copia de respaldo quedó idéntica a su original (si no, se detiene antes de tocar nada).
copia_fiel() {   # $1 = original, $2 = copia
  h=$(huella "$2")
  [ -n "$h" ] && [ "$h" = "$(huella "$1")" ] || { echo "  FALLÓ: la copia ${2##*/} no quedó idéntica a $1; no cambio nada"; exit 1; }
}

# ¿Es un HOME falso? El HOME de la cuenta es el que dice el directorio de usuarios del sistema, no la variable de entorno.
home_cuenta=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory 2>/dev/null | awk '{print $2}')
ensayo=no
if [ -n "$home_cuenta" ] && [ "$HOME" != "$home_cuenta" ]; then ensayo=si; fi
simulado=
[ "$ensayo" = si ] && simulado=" (simulado)"

mtmr_corriendo() {
  if [ "$ensayo" = si ]; then [ "${V3_ENSAYO_MTMR:-}" = corriendo ]; else pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; fi
}
vigia_cargado() {
  if [ "$ensayo" = si ]; then [ "${V3_ENSAYO_VIGIA:-}" = cargado ]; else launchctl print "gui/$(id -u)/local.vigia-mtmr" >/dev/null 2>&1; fi
}

echo "Barra v3 de MTMR (modo: $modo)"
[ "$ensayo" = si ] && echo "ENSAYO: HOME falso ($HOME): no se toca nada real y no se mira MTMR ni el vigía de verdad (V3_ENSAYO_MTMR y V3_ENSAYO_VIGIA los simulan)."
echo
echo "== Comprobaciones (no cambian nada) =="

verifica() {   # $1 = archivo, $2 = huella esperada
  if [ ! -f "$1" ]; then bloqueo "no existe $1"; return; fi
  h=$(huella "$1")
  if [ "$h" = "$2" ]; then ok "huella igual a la revisada: ${1##*/} ($h)"
  else bloqueo "${1##*/} no es el archivo que se revisó (huella $h, se esperaba $2)"; fi
}
verifica "$nuevo" "$sha_items"
verifica "$raiz/acciones.sh" "$sha_acciones"
verifica "$raiz/claude-barra.py" "$sha_barra"
verifica "$raiz/sesion-claude.py" "$sha_sesion"
verifica "$raiz/ram.py" "$sha_ram"
verifica "$raiz/pegar.applescript" "$sha_pegar"
verifica "$raiz/prompts/goal.md" "$sha_goal"
case "$aqui" in
  "$raiz") ;;
  *) aviso "este script no está en $raiz: igual se usan, y se les pone candado, los archivos de esa carpeta, que son los que llama el preset" ;;
esac

while IFS= read -r d; do
  [ -n "$d" ] || continue
  if [ -f "$d" ]; then ok "existe ${d##*/} (lo usa el preset)"; else bloqueo "falta $d, que el preset llama"; fi
done <<EOF
$dependencias
EOF
while IFS= read -r d; do
  [ -n "$d" ] || continue
  if [ -f "$d" ]; then ok "existe ${d##*/} (lo usa la v3)"; else aviso "falta $d: la barra sigue, pero sin lo que ese archivo hace"; fi
done <<EOF
$opcionales
EOF

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then bloqueo "no hay preset instalado en $items: instala MTMR primero (instalar.sh)"; fi
if [ ! -f "$manifiesto" ]; then bloqueo "no está $manifiesto: MTMR no se instaló con instalar.sh"; fi

# ¿De dónde se parte? De la v2 revisión 2, o ya está puesta la v3.
inicio=
ya_puesto=no
if [ -f "$items" ]; then
  h_inst=$(huella "$items")
  if [ "$h_inst" = "$sha_items" ]; then ya_puesto=si; inicio=v3; aviso "el preset instalado ya es el de la v3"
  elif [ "$h_inst" = "$sha_rev2" ]; then inicio=rev2; ok "el preset instalado es el de la v2 revisión 2 (el que se respalda y al que regresar-a-v2.sh vuelve)"
  elif [ "$h_inst" = "$sha_v1" ]; then bloqueo "el preset instalado es el de la v1: la v3 se aplica sobre la v2 revisión 2 (primero v2/revisiones/rev-2/actualizar-a-v2.sh)"
  elif [ "$h_inst" = "$sha_rev11" ]; then bloqueo "el preset instalado es el de la v2 revisión 1.1: la v3 se aplica sobre la revisión 2 (primero v2/revisiones/rev-2/actualizar-a-v2.sh)"
  else bloqueo "el items.json instalado no es el de la v2 revisión 2 ni uno que yo conozca (huella $h_inst): no lo piso"; fi
  if [ -f "$manifiesto" ]; then
    h_reg=$(sed -n "s|^\([0-9a-f]*\)  $items\$|\1|p" "$manifiesto" | head -n 1)
    if [ -n "$h_reg" ] && [ "$h_reg" != "$h_inst" ]; then aviso "el items.json instalado no coincide con el que registró el manifiesto (instalado $h_inst, registrado $h_reg)"; fi
  fi
fi
# Una aplicación que se cortó (o que ya se aplicó y no se regresó) deja su estado en respaldos/. Desde la revisión 2 no se empieza otra encima: primero hay que regresar.
if [ "$inicio" = rev2 ] && [ -f "$estado" ]; then
  bloqueo "hay una aplicación anterior que no se regresó ($estado): corre regresar-a-v2.sh --aplicar primero (si no, la copia 'de antes' de esta vez sería la de un preset a medio poner)"
fi

if [ "$ya_puesto" = si ]; then
  # Ya está puesta: se revisa que esté completa (preset con candado, los seis archivos de v3/ con candado y el manifiesto al día). Si lo está, no hay nada que hacer.
  faltas=0
  falta() { echo "  BLOQUEO: $*"; faltas=$((faltas + 1)); }
  if tiene_candado "$items"; then ok "el preset instalado tiene candado"; else falta "el preset instalado no tiene candado"; fi
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    if [ ! -f "$f" ]; then falta "no existe $f"; continue; fi
    if tiene_candado "$f"; then ok "ya tiene candado: ${f##*/}"; else falta "${f##*/} no tiene candado"; fi
    if grep -Fxq "$(huella "$f")  $f" "$manifiesto" 2>/dev/null; then ok "${f##*/} está en el manifiesto con su huella"; else falta "${f##*/} no está en el manifiesto con su huella"; fi
  done <<EOF
$archivos_v3
EOF
  if resultado=$(cd / && shasum -a 256 -c "$manifiesto" 2>&1); then ok "shasum -c instalado.sha256: $(printf '%s\n' "$resultado" | grep -c ': OK$') archivos en OK, ninguno distinto"
  else falta "shasum -c instalado.sha256 no da OK en todas las líneas"; fi
  echo
  if [ "$faltas" -eq 0 ] && [ "$bloqueos" -eq 0 ]; then echo "No hay nada que hacer: la v3 ya está puesta y completa."; exit 0; fi
  echo "La v3 está puesta pero incompleta (quizá una aplicación que se cortó): corre regresar-a-v2.sh --aplicar y vuelve a aplicarla."
  exit 1
fi

# MTMR y el vigía solo importan si de verdad se va a cambiar algo.
if mtmr_corriendo; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo$simulado"; fi
# El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
if vigia_cargado && [ ! -e "$pausa" ]; then
  aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$pausa\"; al terminar: rm ese archivo$simulado"
fi
if [ "$ensayo" = no ]; then
  if [ -d /Applications/MTMR.app ]; then ok "existe /Applications/MTMR.app (la copia que se abre al final)"; else aviso "no existe /Applications/MTMR.app: abre la MTMR que usas con su ruta completa"; fi
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se aplica."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi

# El nuevo manifiesto: items.json primero, luego lo que ya tenía (con su huella al día, avisando si algo cambió) y los archivos de v3/.
manifiesto_nuevo() {
  printf '%s  %s\n' "$sha_items" "$items"
  vistos='
'
  if [ -f "$manifiesto" ]; then
    while IFS= read -r linea; do
      [ -n "$linea" ] || continue
      f=${linea#*  }
      [ "$f" != "$items" ] || continue
      [ -f "$f" ] || { echo "aviso|ya no existe $f: no entra al manifiesto nuevo" >&2; continue; }
      actual=$(huella "$f")
      [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f cambió desde que se registró (¿otro ayudante?): el manifiesto nuevo trae su huella actual" >&2
      printf '%s  %s\n' "$actual" "$f"
      vistos="$vistos$f
"
    done < "$manifiesto"
  fi
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "$vistos" in *"
$f
"*) continue ;; esac   # la ruta entera, de línea a línea (no un pedazo de otra)
    printf '%s  %s\n' "$(huella "$f")" "$f"
  done <<EOF
$archivos_v3
EOF
}

# Una marca de tiempo que no choque con una aplicación anterior hecha en el mismo segundo.
ts=$(date +%Y%m%d-%H%M%S)
base_ts=$ts
n=1
while [ -e "$respaldos/items-antes-v3-$ts.json" ] || [ -e "$respaldos/ULTIMO-APLICADO-regresado-$ts.txt" ]; do n=$((n + 1)); ts="$base_ts-$n"; done

echo
echo "== Pasos =="
echo "1. Guardar copia del preset instalado y del manifiesto (para regresar con regresar-a-v2.sh) y apuntar el estado"
haz mkdir -p "$respaldos"
haz cp "$items" "$respaldos/items-antes-v3-$ts.json"
haz cp "$manifiesto" "$respaldos/instalado-antes-v3-$ts.sha256"
if [ "$modo" = aplicar ]; then
  copia_fiel "$items" "$respaldos/items-antes-v3-$ts.json"
  copia_fiel "$manifiesto" "$respaldos/instalado-antes-v3-$ts.sha256"
  echo "  ok: las copias quedaron idénticas a sus originales"
  # el estado se escribe de una sola vez (archivo temporal y mv): nunca queda a medias
  {
    echo "fecha=$ts"
    echo "items_respaldo=$respaldos/items-antes-v3-$ts.json"
    echo "manifiesto_respaldo=$respaldos/instalado-antes-v3-$ts.sha256"
  } > "$estado.nuevo" && mv -f "$estado.nuevo" "$estado" || { echo "  FALLÓ: no pude escribir $estado"; exit 1; }
  echo "  hecho: $estado (lo lee regresar-a-v2.sh; desde aquí regresar puede deshacer aunque lo que sigue falle a la mitad)"
else
  echo "  escribiría $estado con fecha, items_respaldo y manifiesto_respaldo; después le sumaría una línea por cada archivo temporal, cambio y candado"
fi

echo "2. Poner el preset de la v3: se copia a un temporal junto al preset, se comprueba su huella y se cambia de lugar de un solo paso (nunca queda cortado); de solo lectura y con candado"
anotar_estado "temporal=$tmp_items"
anotar_estado "cambiando=items"
[ "$modo" = aplicar ] && rm -f "$tmp_items"
haz cp "$nuevo" "$tmp_items"
if [ "$modo" = aplicar ]; then
  h=$(huella "$tmp_items")
  [ "$h" = "$sha_items" ] || { echo "  FALLÓ: el temporal tiene huella $h y debía ser $sha_items; no toqué el preset (regresa con regresar-a-v2.sh)"; exit 1; }
  echo "  ok: huella del temporal igual a la revisada"
fi
haz chmod 444 "$tmp_items"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz mv -f "$tmp_items" "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ]; then
  h=$(huella "$items")
  [ "$h" = "$sha_items" ] || { echo "  FALLÓ: el items.json instalado tiene huella $h y debía ser $sha_items; regresa con regresar-a-v2.sh"; exit 1; }
  echo "  ok: huella del preset instalado igual a la revisada"
fi
anotar_estado "listo=items"

echo "3. Candado a los archivos de v3/ que MTMR lanza o lee; cada uno se apunta en el estado, con su permiso de antes, antes de bloquearlo"
while IFS= read -r f; do
  [ -n "$f" ] || continue
  if tiene_candado "$f"; then echo "  ya tenía candado: $f"; continue; fi
  anotar_estado "bloqueado=$(stat -f '%Lp' "$f") $f"
  haz chmod a-w "$f"
  haz chflags uchg "$f"
done <<EOF
$archivos_v3
EOF

echo "4. Guardar las huellas en instalado.sha256 (mismo formato y mismo candado que usa instalar.sh); también con temporal y cambio de lugar de un solo paso"
if [ "$modo" = aplicar ]; then
  avisos="${TMPDIR:-/tmp}/actualizar-v3.$$.avisos"
  contenido=$(manifiesto_nuevo 2>"$avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "$avisos"
  rm -f "$avisos"
  [ -n "$contenido" ] || { echo "  FALLÓ: el manifiesto nuevo salió vacío; no lo escribo"; exit 1; }
  anotar_estado "temporal=$tmp_manifiesto"
  rm -f "$tmp_manifiesto"
  printf '%s\n' "$contenido" > "$tmp_manifiesto" || { echo "  FALLÓ: no pude escribir $tmp_manifiesto"; exit 1; }
  chmod 444 "$tmp_manifiesto" || { echo "  FALLÓ: no pude cerrar el temporal del manifiesto"; exit 1; }
  echo "  hecho: manifiesto nuevo escrito en un temporal, con $(printf '%s\n' "$contenido" | wc -l | tr -d ' ') huellas"
  if tiene_candado "$manifiesto"; then chflags nouchg "$manifiesto" || { echo "  FALLÓ: no pude quitar el candado de $manifiesto"; exit 1; }; fi
  mv -f "$tmp_manifiesto" "$manifiesto" || { echo "  FALLÓ: no pude poner el manifiesto nuevo"; exit 1; }
  chflags uchg "$manifiesto" || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado)"
  if resultado=$(cd / && shasum -a 256 -c "$manifiesto" 2>&1); then
    ok "shasum -c instalado.sha256: $(printf '%s\n' "$resultado" | grep -c ': OK$') archivos en OK, ninguno distinto"
  else
    printf '%s\n' "$resultado" | grep -v ': OK$' | sed 's/^/    /'
    echo "  FALLÓ: shasum -c $manifiesto no da OK en todas las líneas; regresa con regresar-a-v2.sh"; exit 1
  fi
else
  echo "  escribiría en $manifiesto (primero en un temporal):"
  manifiesto_nuevo 2>&1 | while IFS= read -r l; do
    case "$l" in aviso\|*) echo "  aviso: ${l#aviso|}" ;; *) echo "      $l" ;; esac
  done
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. El preset de la v3 quedó instalado y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: crea PAUSA, cierra MTMR y corre  sh \"$aqui/actualizar-a-v3.sh\" --aplicar"
fi
cat <<EOF
Ábrelo con la ruta completa:  open /Applications/MTMR.app   (nunca por nombre: hay varias copias de MTMR registradas). Después borra PAUSA:  rm "$pausa"
Para comprobarla: cd "$touchbar/instalador" && shasum -a 256 -c instalado.sha256 (todas las líneas OK), y a los 60 s  pgrep -x MTMR  tiene que imprimir un pid.
Antes de probar los botones nuevos, en Configuración del Sistema > Privacidad y seguridad:
  - Automatización: acepta Terminal y System Events (/clear, Cierre e ir a Chrome escriben o activan con ellos) y Spotify.
  - Accesibilidad: MTMR ya la tiene si la barra de la v2 funcionaba.
Los botones /clear y Cierre solo escriben en la pestaña de Terminal que esté al frente, solo si es una sesión de Claude y solo cuando la ranura lleva 1.5 s mostrándolos.
Para volver a la v2 revisión 2: sh "$aqui/regresar-a-v2.sh" --aplicar
Para volver más atrás, a la v1, después de regresar a la v2: sh "$touchbar/mtmr/color/v2/revisiones/rev-2/regresar-a-v1.sh" --aplicar
EOF
[ "$bloqueos" -eq 0 ] || exit 1
