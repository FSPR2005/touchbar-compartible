#!/bin/sh
# Regresa a la v1: vuelve a poner el items.json y el instalado.sha256 que guardó actualizar-a-v2.sh (con la huella de cada archivo recalculada,
# para que `shasum -c instalado.sha256` dé OK), con el mismo candado y el mismo formato que usa instalar.sh, y quita el candado a los archivos que
# puso la v2 (acciones.sh y sesion-claude.py de la raíz de v2/: quedan donde están, editables; no se borran). No abre ni cierra MTMR.
# Este script puede estar en la raíz de v2/ o en revisiones/rev-N/: el estado (respaldos/) y esos dos archivos son siempre los de la raíz de v2/.
#
# Uso:  sh regresar-a-v1.sh              enseña lo que haría, sin tocar nada
#       sh regresar-a-v1.sh --aplicar    lo hace
#
# Antes de --aplicar: cierra MTMR (ícono en la barra de menús > Quit). Después: open -a MTMR.
# Lee lo que dejó actualizar-a-v2.sh en respaldos/ULTIMO-APLICADO.txt (V2_ESTADO apunta a otro archivo, solo para pruebas). actualizar-a-v2.sh
# escribe ese estado justo después de guardar las copias y lo completa antes de cada cambio, así que esto también deshace una aplicación que se
# detuvo a la mitad: lo que no llegó a cambiarse se deja como está, y un preset que quedó cortado a medio copiar (el estado trae 'cambiando=items'
# sin su 'listo=items') se reemplaza por su copia de antes. Regresa siempre a la v1, aunque se haya actualizado de una revisión a otra de la v2.
# Todas las rutas salen de $HOME (con un HOME falso, todo ocurre en esa carpeta).

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
sha_v1=20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17
sha_items=2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b
anteriores="3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658"
touchbar="$HOME/touchbar"
# La raíz de v2/: ahí deja actualizar-a-v2.sh su estado (respaldos/) y ahí están los archivos con candado, aunque este script esté en revisiones/rev-N/.
raiz="$touchbar/mtmr/color/v2"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
estado="${V2_ESTADO:-$raiz/respaldos/ULTIMO-APLICADO.txt}"

modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "Uso: sh regresar-a-v1.sh [--aplicar]"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "Uso: sh regresar-a-v1.sh [--aplicar]"; exit 2; }; modo=aplicar ;;
  *) echo "Uso: sh regresar-a-v1.sh [--aplicar]"; exit 2 ;;
esac

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }
huella() { shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'; }
dato() { sed -n "s/^$1=//p" "$estado" | head -n 1; }
# actualizar-a-v2.sh empezó a reemplazar el preset y no llegó a terminar: lo último que apuntó sobre él es 'cambiando=items', no 'listo=items'.
# Se mira la ÚLTIMA de las dos líneas: en una actualización de una revisión a otra el estado ya trae el 'listo=items' de la aplicación anterior.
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

echo "Regresar a la v1 (modo: $modo)"
[ "$ensayo" = si ] && echo "ENSAYO: HOME falso ($HOME): no se toca nada real y no se mira MTMR ni el vigía."
echo
echo "== Comprobaciones (no cambian nada) =="

items_resp=
manif_resp=
estado_incompleto=no
if [ ! -f "$estado" ]; then
  bloqueo "no hay nada que regresar: no existe $estado (la v2 todavía no se aplicó con actualizar-a-v2.sh --aplicar)"
else
  items_resp=$(dato items_respaldo)
  manif_resp=$(dato manifiesto_respaldo)
  if { [ -z "$items_resp" ] || [ ! -f "$items_resp" ] || [ -z "$manif_resp" ] || [ ! -f "$manif_resp" ]; } && [ -f "$items" ] && [ "$(huella "$items")" = "$sha_v1" ]; then
    # un corte justo mientras se escribía el estado: todavía no se había cambiado nada
    estado_incompleto=si
    aviso "el estado para regresar quedó incompleto (actualizar-a-v2.sh se cortó antes de terminar de guardarlo) y el preset instalado sigue siendo el de la v1: no hay nada que deshacer"
  else
    [ -f "$items_resp" ] && ok "copia del preset de la v1: $items_resp" || bloqueo "falta la copia del preset de la v1: ${items_resp:-(sin ruta)}"
    [ -f "$manif_resp" ] && ok "copia del manifiesto de la v1: $manif_resp" || bloqueo "falta la copia del manifiesto de la v1: ${manif_resp:-(sin ruta)}"
    if [ -f "$items_resp" ] && [ "$(huella "$items_resp")" != "$sha_v1" ]; then
      bloqueo "la copia del preset guardada no es el preset de la v1 (huella $(huella "$items_resp")): no regreso a algo que no sé qué es"
    fi
  fi
fi

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then
  bloqueo "no hay preset instalado en $items"
else
  h_items=$(huella "$items")
  if [ "$h_items" = "$sha_items" ]; then
    ok "el items.json instalado es el de la v2"
  elif [ "$h_items" = "$sha_v1" ]; then
    ok "el items.json instalado ya es el de la v1 (actualizar-a-v2.sh se detuvo antes de ponerlo): solo se le vuelve a poner el candado"
  else
    anterior=no
    for a in $anteriores; do [ "$h_items" = "$a" ] && anterior=si; done
    if [ "$anterior" = si ]; then
      ok "el items.json instalado es una revisión anterior de la v2"
    elif en_curso items && [ -f "$items_resp" ]; then
      aviso "el items.json instalado no es el de la v2 ni el de antes (huella $h_items): actualizar-a-v2.sh se cortó a medio copiarlo; se vuelve a poner el de la v1"
    else
      bloqueo "el items.json instalado no es el de la v2 ni el de la v1 (huella $h_items): no lo piso"
    fi
  fi
fi
if [ "$ensayo" = no ]; then
  if pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo"; fi
  # El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
  if launchctl print "gui/$(id -u)/local.vigia-mtmr" >/dev/null 2>&1 && [ ! -e "$touchbar/instalador/siempre/PAUSA" ]; then
    aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$touchbar/instalador/siempre/PAUSA\"; al terminar: rm ese archivo"
  fi
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se regresa."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi

if [ "$estado_incompleto" = si ]; then
  echo
  echo "== Pasos =="
  if [ "$modo" = aplicar ]; then
    mv "$estado" "${estado%.txt}-incompleto-$(date +%Y%m%d-%H%M%S).txt" && echo "  hecho: el estado incompleto quedó archivado; no había nada que regresar"
    echo
    echo "Listo. El preset de la v1 sigue instalado y NO abrí MTMR."
  else
    echo "  archivaría el estado incompleto; no hay nada más que hacer"
    echo
    echo "No cambié nada. Para hacerlo de verdad: corre  sh \"$aqui/regresar-a-v1.sh\" --aplicar"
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
    [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f no coincide con lo que registró instalar.sh (registrado ${linea%%  *}, ahora $actual): el manifiesto trae su huella actual" >&2
    printf '%s  %s\n' "$actual" "$f"
  done < "$manif_resp"
}

echo
echo "== Pasos =="
echo "1. Volver a poner el preset de la v1, de solo lectura y con candado"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz chmod u+w "$items"
haz cp "${items_resp:-<copia del preset de la v1>}" "$items"
haz chmod 444 "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ] && [ "$(huella "$items")" != "$(huella "$items_resp")" ]; then
  echo "  FALLÓ: el items.json que quedó no es idéntico a la copia"; exit 1
fi

echo "2. Volver a poner el instalado.sha256 de antes, con la huella de cada archivo recalculada (y con su candado)"
if [ "$modo" = aplicar ]; then
  avisos="${TMPDIR:-/tmp}/regresar-v2.$$.avisos"
  contenido=$(manifiesto_regresado 2>"$avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "$avisos"
  rm -f "$avisos"
  [ -n "$contenido" ] || { echo "  FALLÓ: el manifiesto recalculado salió vacío; no lo escribo"; exit 1; }
  if tiene_candado "$manifiesto"; then chflags nouchg "$manifiesto" || { echo "  FALLÓ: no pude quitar el candado de $manifiesto"; exit 1; }; fi
  chmod u+w "$manifiesto" 2>/dev/null
  printf '%s\n' "$contenido" > "$manifiesto" || { echo "  FALLÓ: no pude escribir $manifiesto"; exit 1; }
  { chmod 444 "$manifiesto" && chflags uchg "$manifiesto"; } || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado), con $(printf '%s\n' "$contenido" | wc -l | tr -d ' ') huellas"
elif [ -f "$manif_resp" ]; then
  echo "  escribiría en $manifiesto:"
  manifiesto_regresado 2>&1 | while IFS= read -r l; do
    case "$l" in aviso\|*) echo "  aviso: ${l#aviso|}" ;; *) echo "      $l" ;; esac
  done
else
  echo "  haría: cp \"<copia del manifiesto de la v1>\" \"$manifiesto\", recalculando la huella de cada archivo que lista"
fi

echo "3. Quitar el candado a los archivos que puso actualizar-a-v2.sh (quedan en su carpeta, editables; no se borran)"
lista=
[ -f "$estado" ] && lista=$(sed -n 's/^bloqueado=//p' "$estado")
if [ ! -f "$estado" ]; then
  echo "  (sin estado: no sé qué archivos bloqueó actualizar-a-v2.sh)"
elif [ -z "$lista" ]; then
  echo "  (actualizar-a-v2.sh no puso candado a ningún archivo)"
else
  while IFS= read -r f; do
    if [ -e "$f" ]; then
      if tiene_candado "$f"; then haz chflags nouchg "$f"; fi
      haz chmod u+w "$f"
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
  mv "$estado" "${estado%.txt}-regresado-$(date +%Y%m%d-%H%M%S).txt" && echo "  hecho: el estado quedó archivado, para no regresar dos veces"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. El preset de la v1 quedó instalado y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: cierra MTMR y corre  sh \"$aqui/regresar-a-v1.sh\" --aplicar"
fi
echo "Ábrelo con  open -a MTMR  (o desde el Finder o Spotlight)."
[ "$bloqueos" -eq 0 ] || exit 1
