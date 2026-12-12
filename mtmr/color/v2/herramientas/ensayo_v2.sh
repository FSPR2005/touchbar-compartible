#!/bin/sh
# Ensayo de actualizar-a-v2.sh y regresar-a-v1.sh con --aplicar, SOLO dentro de un HOME falso: no toca nada real (ni MTMR, ni launchd, ni el preset instalado).
#
# Uso: sh ensayo_v2.sh <carpeta de la v2 con los scripts y el preset> <carpeta del HOME falso (se borra y se rehace)> [<carpeta de una revisión nueva de la v2>]
# Con la tercera carpeta, después de aplicar la primera revisión llega la nueva: se copian solo sus archivos sin candado (preset y scripts) y se
# actualiza de una a otra sin pasar por la v1; al final regresar-a-v1.sh tiene que dejar todo como estaba al principio.
#
# Arma en el HOME falso una copia de lo instalado (el preset de la v1, el manifiesto con sus rutas traducidas y los archivos que lista, todos
# con los mismos candados 'uchg' que tienen de verdad) y corre, con HOME apuntando ahí: actualizar-a-v2.sh sin y con --aplicar, otra vez con --aplicar
# ('nada que hacer'), regresar-a-v1.sh sin y con --aplicar, y compara contra el estado de antes (huellas, permisos y candados).
# Los scripts detectan que el HOME es falso y no miran MTMR ni el vigía (lo que cambian no es lo que MTMR lee).

set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
v2=${1:?falta la carpeta de la v2}
F=${2:?falta la carpeta del HOME falso}
REAL=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory | awk '{print $2}')
aqui=$(cd "$(dirname "$0")" && pwd)
RT="$REAL/touchbar"
FT="$F/touchbar"
V="$FT/mtmr/color/v2"
sh "$aqui/home_falso_v2.sh" "$v2" "$F" || exit 1

foto() {   # huella, permisos y candados de lo que importa
  for f in "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256" "$FT/scripts/ram.py" "$FT/scripts/claude-barra.py" \
           "$FT/mtmr/color/acciones.sh" "$FT/mtmr/color/forzar.sh" "$FT/mtmr/color/brillo.py" "$V/acciones.sh" "$V/sesion-claude.py"; do
    printf '%s  %s  %s\n' "$(ls -lO "$f" | awk '{print $1, $5}')" "$(shasum -a 256 "$f" | awk '{print substr($1,1,12)}')" "${f#$F/}"
  done
}

echo "################ HOME falso: $F"
echo "== estado de antes (lo instalado hoy, copiado)"
foto | tee "$F/foto-antes.txt"
( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | sed 's|^'"$F"'|…|' )

HOME="$F"; export HOME
echo; echo "################ 1) actualizar-a-v2.sh SIN --aplicar (solo enseña)"
sh "$V/actualizar-a-v2.sh" | sed "s|$F|…|g"
foto > "$F/foto-simulado.txt"; cmp -s "$F/foto-antes.txt" "$F/foto-simulado.txt" && echo ">> sin --aplicar no cambió nada (huellas, permisos y candados iguales)" || echo ">> ¡CAMBIÓ ALGO SIN --aplicar!"
echo; echo "################ 2) actualizar-a-v2.sh --aplicar"
sh "$V/actualizar-a-v2.sh" --aplicar | sed "s|$F|…|g"
echo; echo "== estado después de aplicar"
foto
echo; echo "################ 3) actualizar-a-v2.sh --aplicar otra vez"
sh "$V/actualizar-a-v2.sh" --aplicar | sed "s|$F|…|g" | sed -n '/Comprobaciones/,$p' | head -30
if [ -n "${3:-}" ]; then
  nueva=$3
  echo; echo "################ 3b) llega una revisión nueva de la v2: se actualiza desde la anterior, sin pasar por la v1"
  for f in items-v2.json actualizar-a-v2.sh regresar-a-v1.sh; do cp "$nueva/$f" "$V/$f"; done
  if cmp -s "$nueva/acciones.sh" "$V/acciones.sh" && cmp -s "$nueva/sesion-claude.py" "$V/sesion-claude.py"; then
    echo ">> acciones.sh y sesion-claude.py de la revisión nueva son idénticos a los que ya tienen candado"
  else
    echo ">> ¡acciones.sh o sesion-claude.py cambiaron (están bloqueados)!"
  fi
  echo "-- sin --aplicar"
  sh "$V/actualizar-a-v2.sh" | sed "s|$F|…|g" | grep -v "^      [0-9a-f]\{64\}" | sed -n '1,25p'
  echo "-- con --aplicar"
  sh "$V/actualizar-a-v2.sh" --aplicar | sed "s|$F|…|g" | sed -n '/== Pasos/,$p' | head -32
  echo "-- el estado para regresar conserva las copias de la v1 y anota la actualización"
  sed "s|$F|…|g" "$V/respaldos/ULTIMO-APLICADO.txt"
  echo "-- otra vez con --aplicar"
  sh "$V/actualizar-a-v2.sh" --aplicar | sed "s|$F|…|g" | tail -3
fi
echo; echo "################ 4) regresar-a-v1.sh SIN --aplicar"
sh "$V/regresar-a-v1.sh" | sed "s|$F|…|g"
echo; echo "################ 5) regresar-a-v1.sh --aplicar"
sh "$V/regresar-a-v1.sh" --aplicar | sed "s|$F|…|g"
echo; echo "== estado después de regresar"
foto > "$F/foto-despues.txt"
diff "$F/foto-antes.txt" "$F/foto-despues.txt" > /dev/null && echo ">> IDÉNTICO al de antes: huellas, permisos y candados" || { echo ">> DIFERENCIAS contra el estado de antes:"; diff "$F/foto-antes.txt" "$F/foto-despues.txt"; }
cat "$F/foto-despues.txt"
( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | sed 's|^'"$F"'|…|' )
echo; echo "== el manifiesto de antes y el de después"
sed "s|$F|…|g" "$F/foto-antes.txt" > /dev/null
ls "$V/respaldos"
