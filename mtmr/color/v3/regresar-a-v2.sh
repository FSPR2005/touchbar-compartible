#!/bin/sh
# Regresa a la v2 revisión 2: vuelve a poner el items.json y el instalado.sha256 que guardó actualizar-a-v3.sh (con la huella de cada archivo recalculada, para
# que `shasum -c instalado.sha256` dé OK), con el mismo candado y el mismo formato que usa instalar.sh, y quita el candado a los archivos de v3/ que puso
# actualizar-a-v3.sh (acciones.sh, claude-barra.py, sesion-claude.py, ram.py, pegar.applescript y prompts/goal.md: quedan donde están, con el permiso
# que tenían antes; no se borran). No abre ni cierra MTMR.
#
# Uso:  sh regresar-a-v2.sh              enseña lo que haría, sin tocar nada
#       sh regresar-a-v2.sh --aplicar    lo hace
#
# Antes de --aplicar: crea instalador/siempre/PAUSA y cierra MTMR (ícono en la barra de menús > Quit). Después: open /Applications/MTMR.app (con la ruta completa) y borra PAUSA.
# Lee lo que dejó actualizar-a-v3.sh en respaldos/ULTIMO-APLICADO.txt. actualizar-a-v3.sh lo escribe de una sola vez y lo completa antes de cada cambio, así que esto
# también deshace una aplicación que se detuvo a la mitad: lo que no llegó a cambiarse se deja como está, los temporales que dejó un corte se borran, y un preset que
# quedó cortado por otra causa (el estado trae 'cambiando=items' sin su 'listo=items') se reemplaza por su copia de antes. El preset y el manifiesto se ponen igual
# que al aplicar: temporal, huella y mv, de un solo paso. Esto solo regresa a la v2 revisión 2; para ir a la v1, después, el regresar-a-v1.sh de v2/revisiones/rev-2/.
# Todas las rutas salen de $HOME (con un HOME falso, todo ocurre en esa carpeta; V3_ENSAYO_MTMR y V3_ENSAYO_VIGIA simulan MTMR abierta y el vigía cargado, solo ahí).

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

if [ "$(id -u)" -eq 0 ]; then echo "No lo corras con sudo: MTMR y sus archivos son de tu cuenta."; exit 2; fi
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
sha_rev2=2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b      # el preset de la v2 revisión 2: al que se regresa
sha_items=2b8f3b7520ade852bab8ff18c14eff341e63273be14e212100335d8623ca9309      # items-v3.json (huella del 2026-11-10, con el botón 🎯 Goal)
touchbar="$HOME/touchbar"
# La raíz de v3/: ahí deja actualizar-a-v3.sh su estado (respaldos/) y ahí están los archivos con candado, aunque este script se corra desde otra carpeta.
raiz="$touchbar/mtmr/color/v3"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
pausa="$touchbar/instalador/siempre/PAUSA"
respaldos="$raiz/respaldos"
estado="$respaldos/ULTIMO-APLICADO.txt"
# los mismos seis de actualizar-a-v3.sh: solo a estos se les quita el candado (el estado no puede mandar a tocar otro)
archivos_v3="$raiz/acciones.sh
$raiz/claude-barra.py
$raiz/sesion-claude.py
$raiz/ram.py
$raiz/pegar.applescript
$raiz/prompts/goal.md"
# los temporales de actualizar-a-v3.sh y de este script: si un corte los dejó, se borran
temporales="$items.v3-nuevo
$manifiesto.v3-nuevo
$items.v2-regreso
$manifiesto.v2-regreso"
tmp_items="$items.v2-regreso"
tmp_manifiesto="$manifiesto.v2-regreso"

uso="Uso: sh regresar-a-v2.sh [--aplicar]"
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
dato() { sed -n "s/^$1=//p" "$estado" | head -n 1; }
# actualizar-a-v3.sh empezó a reemplazar el preset y no llegó a terminar: lo último que apuntó sobre él es 'cambiando=items', no 'listo=items'.
en_curso() { [ -f "$estado" ] && [ "$(grep -x -e "cambiando=$1" -e "listo=$1" "$estado" | tail -n 1)" = "cambiando=$1" ]; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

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

echo "Regresar a la v2 revisión 2 (modo: $modo)"
[ "$ensayo" = si ] && echo "ENSAYO: HOME falso ($HOME): no se toca nada real y no se mira MTMR ni el vigía de verdad (V3_ENSAYO_MTMR y V3_ENSAYO_VIGIA los simulan)."
echo
echo "== Comprobaciones (no cambian nada) =="

items_resp=
manif_resp=
estado_incompleto=no
if [ ! -f "$estado" ]; then
  bloqueo "no hay nada que regresar: no existe $estado (la v3 todavía no se aplicó con actualizar-a-v3.sh --aplicar, o ya se regresó)"
else
  items_resp=$(dato items_respaldo)
  manif_resp=$(dato manifiesto_respaldo)
  if { [ -z "$items_resp" ] || [ ! -f "$items_resp" ] || [ -z "$manif_resp" ] || [ ! -f "$manif_resp" ]; } && [ -f "$items" ] && [ "$(huella "$items")" = "$sha_rev2" ]; then
    # un estado que no llegó a completarse y el preset sigue siendo el de la v2: todavía no se había cambiado nada
    estado_incompleto=si
    aviso "el estado para regresar quedó incompleto y el preset instalado sigue siendo el de la v2 revisión 2: no hay nada que deshacer"
  else
    case "$items_resp" in "$respaldos"/*) ;; *) bloqueo "el estado apunta a una copia del preset fuera de $respaldos: no la uso (${items_resp:-sin ruta})"; items_resp= ;; esac
    case "$manif_resp" in "$respaldos"/*) ;; *) bloqueo "el estado apunta a una copia del manifiesto fuera de $respaldos: no la uso (${manif_resp:-sin ruta})"; manif_resp= ;; esac
    if [ -n "$items_resp" ]; then
      if [ -f "$items_resp" ]; then ok "copia del preset de la v2: $items_resp"; else bloqueo "falta la copia del preset de la v2: $items_resp"; fi
    fi
    if [ -n "$manif_resp" ]; then
      if [ -f "$manif_resp" ]; then ok "copia del manifiesto de la v2: $manif_resp"; else bloqueo "falta la copia del manifiesto de la v2: $manif_resp"; fi
    fi
    if [ -f "$items_resp" ] && [ "$(huella "$items_resp")" != "$sha_rev2" ]; then
      bloqueo "la copia del preset guardada no es el preset de la v2 revisión 2 (huella $(huella "$items_resp")): no regreso a algo que no sé qué es"
    fi
  fi
fi

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then
  bloqueo "no hay preset instalado en $items"
else
  h_items=$(huella "$items")
  if [ "$h_items" = "$sha_items" ]; then
    ok "el items.json instalado es el de la v3"
  elif [ "$h_items" = "$sha_rev2" ]; then
    ok "el items.json instalado ya es el de la v2 revisión 2 (actualizar-a-v3.sh se detuvo antes de ponerlo): solo se le vuelve a poner el candado"
  elif en_curso items && [ -f "$items_resp" ]; then
    aviso "el items.json instalado no es el de la v3 ni el de antes (huella $h_items): actualizar-a-v3.sh se cortó a medio copiarlo; se vuelve a poner el de la v2 revisión 2"
  else
    bloqueo "el items.json instalado no es el de la v3 ni el de la v2 revisión 2 (huella $h_items): no lo piso"
  fi
fi
if mtmr_corriendo; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo$simulado"; fi
# El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
if vigia_cargado && [ ! -e "$pausa" ]; then
  aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$pausa\"; al terminar: rm ese archivo$simulado"
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se regresa."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi

# Una marca de tiempo que no choque con otro estado archivado el mismo segundo.
ts=$(date +%Y%m%d-%H%M%S)
base_ts=$ts
n=1
while [ -e "${estado%.txt}-regresado-$ts.txt" ] || [ -e "${estado%.txt}-incompleto-$ts.txt" ]; do n=$((n + 1)); ts="$base_ts-$n"; done

if [ "$estado_incompleto" = si ]; then
  echo
  echo "== Pasos =="
  if [ "$modo" = aplicar ]; then
    mv "$estado" "${estado%.txt}-incompleto-$ts.txt" && echo "  hecho: el estado incompleto quedó archivado; no había nada que regresar"
    echo
    echo "Listo. El preset de la v2 revisión 2 sigue instalado y NO abrí MTMR."
  else
    echo "  archivaría el estado incompleto; no hay nada más que hacer"
    echo
    echo "No cambié nada. Para hacerlo de verdad: corre  sh \"$aqui/regresar-a-v2.sh\" --aplicar"
  fi
  exit 0
fi

# La copia del manifiesto de antes, con la huella de cada archivo recalculada. El items.json lleva la huella que tendrá cuando el paso 1 termine
# (la de su copia de respaldo); los demás, la que tienen ahora.
manifiesto_regresado() {
  while IFS= read -r linea; do
    [ -n "$linea" ] || continue
    f=${linea#*  }
    if [ "$f" = "$items" ]; then actual=$(huella "$items_resp")
    elif [ -f "$f" ]; then actual=$(huella "$f")
    else echo "aviso|ya no existe $f: no entra al manifiesto" >&2; continue; fi
    [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f no coincide con lo que registró el manifiesto de antes (registrado ${linea%%  *}, ahora $actual): el manifiesto trae su huella actual" >&2
    printf '%s  %s\n' "$actual" "$f"
  done < "$manif_resp"
}

echo
echo "== Pasos =="
echo "0. Borrar los temporales que dejó un corte (si hay)"
hubo=no
while IFS= read -r t; do
  [ -n "$t" ] || continue
  if [ -e "$t" ] || [ -L "$t" ]; then
    hubo=si
    if tiene_candado "$t"; then haz chflags nouchg "$t"; fi
    haz rm -f "$t"
  fi
done <<EOF
$temporales
EOF
[ "$hubo" = si ] || echo "  no hay temporales"

echo "1. Volver a poner el preset de la v2 revisión 2: temporal junto al preset, huella y cambio de lugar de un solo paso; de solo lectura y con candado"
haz cp "${items_resp:-<copia del preset de la v2>}" "$tmp_items"
if [ "$modo" = aplicar ] && [ "$(huella "$tmp_items")" != "$(huella "$items_resp")" ]; then
  rm -f "$tmp_items"; echo "  FALLÓ: el temporal no quedó idéntico a la copia; no toqué el preset"; exit 1
fi
haz chmod 444 "$tmp_items"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz mv -f "$tmp_items" "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ] && [ "$(huella "$items")" != "$(huella "$items_resp")" ]; then
  echo "  FALLÓ: el items.json que quedó no es idéntico a la copia"; exit 1
fi

echo "2. Volver a poner el instalado.sha256 de antes, con la huella de cada archivo recalculada (y con su candado); también con temporal y cambio de lugar de un solo paso"
if [ "$modo" = aplicar ]; then
  avisos="${TMPDIR:-/tmp}/regresar-v3.$$.avisos"
  contenido=$(manifiesto_regresado 2>"$avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "$avisos"
  rm -f "$avisos"
  [ -n "$contenido" ] || { echo "  FALLÓ: el manifiesto recalculado salió vacío; no lo escribo"; exit 1; }
  printf '%s\n' "$contenido" > "$tmp_manifiesto" || { echo "  FALLÓ: no pude escribir $tmp_manifiesto"; exit 1; }
  chmod 444 "$tmp_manifiesto" || { echo "  FALLÓ: no pude cerrar el temporal del manifiesto"; exit 1; }
  if tiene_candado "$manifiesto"; then chflags nouchg "$manifiesto" || { echo "  FALLÓ: no pude quitar el candado de $manifiesto"; exit 1; }; fi
  mv -f "$tmp_manifiesto" "$manifiesto" || { echo "  FALLÓ: no pude poner el manifiesto de antes"; exit 1; }
  chflags uchg "$manifiesto" || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado), con $(printf '%s\n' "$contenido" | wc -l | tr -d ' ') huellas"
elif [ -f "$manif_resp" ]; then
  echo "  escribiría en $manifiesto (primero en un temporal):"
  manifiesto_regresado 2>&1 | while IFS= read -r l; do
    case "$l" in aviso\|*) echo "  aviso: ${l#aviso|}" ;; *) echo "      $l" ;; esac
  done
else
  echo "  haría: cp \"<copia del manifiesto de la v2>\" \"$manifiesto\", recalculando la huella de cada archivo que lista"
fi

echo "3. Quitar el candado a los archivos de v3/ que puso actualizar-a-v3.sh (quedan en su carpeta, con el permiso que tenían; no se borran)"
lista=
[ -f "$estado" ] && lista=$(sed -n 's/^bloqueado=//p' "$estado")
if [ ! -f "$estado" ]; then
  echo "  (sin estado: no sé qué archivos bloqueó actualizar-a-v3.sh)"
elif [ -z "$lista" ]; then
  echo "  (actualizar-a-v3.sh no puso candado a ningún archivo)"
else
  while IFS= read -r l; do
    [ -n "$l" ] || continue
    modo_f=${l%% *}
    f=${l#* }
    case "$modo_f" in [0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) ;; *) modo_f=644 ;; esac
    # solo los seis archivos de v3/: el estado no puede mandar a tocar otro
    esperado=no
    while IFS= read -r a; do [ "$a" = "$f" ] && esperado=si; done <<EOF
$archivos_v3
EOF
    if [ "$esperado" = no ]; then aviso "el estado menciona $f, que no es uno de los archivos de v3/: no lo toco"; continue; fi
    if [ -e "$f" ]; then
      if tiene_candado "$f"; then haz chflags nouchg "$f"; fi
      haz chmod "$modo_f" "$f"
    else
      echo "  ya no existe: $f"
    fi
  done <<EOF
$lista
EOF
fi

echo "4. Comprobar que todas las huellas coinciden (shasum -c instalado.sha256)"
if [ "$modo" = aplicar ]; then
  if resultado=$(cd / && shasum -a 256 -c "$manifiesto" 2>&1); then
    ok "shasum -c: $(printf '%s\n' "$resultado" | grep -c ': OK$') archivos en OK, ninguno distinto"
  else
    printf '%s\n' "$resultado" | grep -v ': OK$' | sed 's/^/    /'
    echo "  FALLÓ: shasum -c $manifiesto no da OK en todas las líneas (arriba, las que no)"; exit 1
  fi
else
  echo "  haría: shasum -a 256 -c \"$manifiesto\"   (cada línea debe decir OK)"
fi

if [ "$modo" = aplicar ] && [ -f "$estado" ]; then
  mv "$estado" "${estado%.txt}-regresado-$ts.txt" && echo "  hecho: el estado quedó archivado, para no regresar dos veces"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. El preset de la v2 revisión 2 quedó instalado y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: crea PAUSA, cierra MTMR y corre  sh \"$aqui/regresar-a-v2.sh\" --aplicar"
fi
echo "Ábrelo con la ruta completa:  open /Applications/MTMR.app   (nunca por nombre: hay varias copias de MTMR registradas). Después borra PAUSA:  rm \"$pausa\""
echo "Para volver a la v3 otra vez: sh \"$aqui/actualizar-a-v3.sh\" --aplicar"
[ "$bloqueos" -eq 0 ] || exit 1
