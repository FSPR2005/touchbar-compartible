#!/bin/sh
# Regresa a lo que había antes de aplicar el color: vuelve a poner el items.json, el ram.py y el instalado.sha256 que guardó
# aplicar-color.sh (con la huella de cada archivo recalculada, para que `shasum -c instalado.sha256` dé OK), con el mismo candado
# y el mismo formato que usa instalar.sh. No abre ni cierra MTMR.
#
# Uso:  sh regresar-color.sh              enseña lo que haría, sin tocar nada
#       sh regresar-color.sh --aplicar    lo hace
#
# Antes de --aplicar: cierra MTMR (ícono en la barra de menús > Quit). Después: open -a MTMR.
# Lee lo que dejó aplicar-color.sh en respaldos/ULTIMO-APLICADO.txt (COLOR_ESTADO apunta a otro archivo, solo para pruebas).
# Aplicar-color.sh escribe ese estado justo después de guardar las copias y lo completa antes de cada cambio, así que esto
# también deshace una aplicación que se detuvo a la mitad: lo que no llegó a cambiarse se deja como está, y un preset o un ram.py
# que quedó cortado a medio copiar (el estado trae 'cambiando=' sin su 'listo=') se reemplaza por su copia de antes.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
sha_color=20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17
sha_ram=ea3601a928c199b6fad79ac6a58905edbd57fdd7ba4378dbe05bbdf7d2c7b9ad
id_app=Toxblh.MTMR
clave_gestos=com.toxblh.mtmr.settings.multitouchGestures
touchbar="$HOME/touchbar"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
ram_instalado="$touchbar/scripts/ram.py"
estado="${COLOR_ESTADO:-$aqui/respaldos/ULTIMO-APLICADO.txt}"

modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "Uso: sh regresar-color.sh [--aplicar]"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "Uso: sh regresar-color.sh [--aplicar]"; exit 2; }; modo=aplicar ;;
  *) echo "Uso: sh regresar-color.sh [--aplicar]"; exit 2 ;;
esac

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }
huella() { shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'; }
dato() { sed -n "s/^$1=//p" "$estado" | head -n 1; }
# Aplicar-color.sh empezó a cambiar $1 (items o ram) y no llegó a terminar: el estado trae 'cambiando=$1' y no trae 'listo=$1'.
en_curso() { [ -f "$estado" ] && grep -qx "cambiando=$1" "$estado" && ! grep -qx "listo=$1" "$estado"; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

echo "Regresar al preset y al ram.py anteriores (modo: $modo)"
echo
echo "== Comprobaciones (no cambian nada) =="

items_resp=
manif_resp=
ram_resp=
gestos_antes=sin-cambio
if [ ! -f "$estado" ]; then
  bloqueo "no hay nada que regresar: no existe $estado (el color todavía no se aplicó con aplicar-color.sh --aplicar)"
else
  items_resp=$(dato items_respaldo)
  manif_resp=$(dato manifiesto_respaldo)
  ram_resp=$(dato ram_respaldo)
  gestos_antes=$(dato gestos_antes)
  [ -f "$items_resp" ] && ok "copia del preset anterior: $items_resp" || bloqueo "falta la copia del preset anterior: ${items_resp:-(sin ruta)}"
  [ -f "$manif_resp" ] && ok "copia del manifiesto anterior: $manif_resp" || bloqueo "falta la copia del manifiesto anterior: ${manif_resp:-(sin ruta)}"
  if [ -z "$ram_resp" ]; then echo "  (aplicar-color.sh no reemplazó el ram.py: no hay copia que regresar)"
  elif [ -f "$ram_resp" ]; then ok "copia del ram.py anterior: $ram_resp"
  else bloqueo "falta la copia del ram.py anterior: $ram_resp"; fi
fi

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then
  bloqueo "no hay preset instalado en $items"
else
  h_items=$(huella "$items")
  if [ "$h_items" = "$sha_color" ]; then
    ok "el items.json instalado es el de color"
  elif [ -f "$items_resp" ] && [ "$h_items" = "$(huella "$items_resp")" ]; then
    ok "el items.json instalado ya es el de antes (aplicar-color.sh se detuvo antes de ponerlo): solo se le vuelve a poner el candado"
  elif en_curso items && [ -f "$items_resp" ]; then
    aviso "el items.json instalado no es el de color ni el de antes (huella $h_items): aplicar-color.sh se cortó a medio copiarlo; se vuelve a poner el de antes"
  elif [ -f "$items_resp" ]; then
    bloqueo "el items.json instalado no es el de color ni el de antes (huella $h_items): no lo piso"
  else
    bloqueo "el items.json instalado no es el de color (huella $h_items): no lo piso"
  fi
fi
if [ -n "$ram_resp" ]; then
  if [ ! -f "$ram_instalado" ]; then
    bloqueo "no hay ram.py instalado en $ram_instalado"
  else
    h_ram=$(huella "$ram_instalado")
    if [ "$h_ram" = "$sha_ram" ]; then
      ok "el ram.py instalado es el nuevo"
    elif [ -f "$ram_resp" ] && [ "$h_ram" = "$(huella "$ram_resp")" ]; then
      ok "el ram.py instalado ya es el de antes (aplicar-color.sh se detuvo antes de ponerlo): solo se le vuelve a poner el candado"
    elif en_curso ram && [ -f "$ram_resp" ]; then
      aviso "el ram.py instalado no es el nuevo ni el de antes (huella $h_ram): aplicar-color.sh se cortó a medio copiarlo; se vuelve a poner el de antes"
    else
      bloqueo "el ram.py instalado no es el nuevo ni el de antes (huella $h_ram): no lo piso. Si aplicar-color.sh se detuvo a medio copiarlo: cp \"$ram_resp\" \"$ram_instalado\" y vuelve a correr esto"
    fi
  fi
fi
if pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo"; fi

# El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
if launchctl print "gui/$(id -u)/local.vigia-mtmr" >/dev/null 2>&1 && [ ! -e "$touchbar/instalador/siempre/PAUSA" ]; then
  aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$touchbar/instalador/siempre/PAUSA\"; al terminar: rm ese archivo"
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se regresa."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi

# La copia del manifiesto de antes, con la huella de cada archivo recalculada. El items.json y el ram.py llevan la huella que tendrán
# cuando los pasos 1 y 2 terminen (la de su copia de respaldo); los demás, la que tienen ahora.
manifiesto_regresado() {
  while IFS= read -r linea; do
    [ -n "$linea" ] || continue
    f=${linea#*  }
    if [ "$f" = "$items" ]; then actual=$(huella "$items_resp")
    elif [ "$f" = "$ram_instalado" ] && [ -n "$ram_resp" ]; then actual=$(huella "$ram_resp")
    elif [ -f "$f" ]; then actual=$(huella "$f")
    else echo "aviso|ya no existe $f: no entra al manifiesto" >&2; continue; fi
    [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f no coincide con lo que registró instalar.sh (registrado ${linea%%  *}, ahora $actual): el manifiesto trae su huella actual" >&2
    printf '%s  %s\n' "$actual" "$f"
  done < "$manif_resp"
}

echo
echo "== Pasos =="
echo "1. Volver a poner el preset anterior, de solo lectura y con candado"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz chmod u+w "$items"
haz cp "${items_resp:-<copia del preset anterior>}" "$items"
haz chmod 444 "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ] && [ "$(huella "$items")" != "$(huella "$items_resp")" ]; then
  echo "  FALLÓ: el items.json que quedó no es idéntico a la copia"; exit 1
fi

echo "2. Volver a poner el ram.py de antes, de solo lectura y con candado"
if [ ! -f "$estado" ]; then
  echo "  (sin estado: no sé si aplicar-color.sh lo reemplazó)"
elif [ -z "$ram_resp" ]; then
  echo "  (aplicar-color.sh no lo reemplazó)"
else
  if tiene_candado "$ram_instalado"; then haz chflags nouchg "$ram_instalado"; fi
  haz chmod u+w "$ram_instalado"
  haz cp "$ram_resp" "$ram_instalado"
  haz chmod 444 "$ram_instalado"
  haz chflags uchg "$ram_instalado"
  if [ "$modo" = aplicar ] && [ "$(huella "$ram_instalado")" != "$(huella "$ram_resp")" ]; then
    echo "  FALLÓ: el ram.py que quedó no es idéntico a la copia"; exit 1
  fi
fi

echo "3. Volver a poner el instalado.sha256 de antes, con la huella de cada archivo recalculada (y con su candado)"
if [ "$modo" = aplicar ]; then
  contenido=$(manifiesto_regresado 2>"${TMPDIR:-/tmp}/regresar-color.$$.avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "${TMPDIR:-/tmp}/regresar-color.$$.avisos"
  rm -f "${TMPDIR:-/tmp}/regresar-color.$$.avisos"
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
  echo "  haría: cp \"<copia del manifiesto anterior>\" \"$manifiesto\", recalculando la huella de cada archivo que lista"
fi

echo "4. Quitar el candado a los archivos que puso aplicar-color.sh (quedan en su carpeta, editables; no se borran)"
lista=
[ -f "$estado" ] && lista=$(sed -n 's/^bloqueado=//p' "$estado")
if [ ! -f "$estado" ]; then
  echo "  (sin estado: no sé qué archivos bloqueó aplicar-color.sh)"
elif [ -z "$lista" ]; then
  echo "  (aplicar-color.sh no puso candado a ningún archivo nuevo)"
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

echo "5. Gestos de MTMR"
case $gestos_antes in
  sin-cambio|'') echo "  (aplicar-color.sh no los tocó)" ;;
  ausente) haz defaults delete "$id_app" "$clave_gestos" ;;
  0) haz defaults write "$id_app" "$clave_gestos" -bool false ;;
  1) haz defaults write "$id_app" "$clave_gestos" -bool true ;;
  *) echo "  aviso: valor raro en el estado ($gestos_antes): no toco los gestos" ;;
esac

echo "6. Comprobar que todas las huellas coinciden (shasum -c instalado.sha256)"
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
  echo "Listo. El preset y el ram.py anteriores quedaron instalados y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: cierra MTMR y corre  sh \"$aqui/regresar-color.sh\" --aplicar"
fi
echo "Ábrelo con  open -a MTMR  (o desde el Finder o Spotlight)."
[ "$bloqueos" -eq 0 ] || exit 1
