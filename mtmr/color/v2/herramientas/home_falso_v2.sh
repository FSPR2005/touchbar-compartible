#!/bin/sh
# Arma un HOME falso con una copia de lo instalado hoy (el preset de la v1, el manifiesto con sus rutas traducidas y los archivos que lista, con los
# mismos candados 'uchg' que tienen de verdad) y la carpeta de la v2 sin aplicar. No toca nada real: solo lee.
# Uso: sh home_falso_v2.sh <carpeta de la v2> <carpeta del HOME falso (se borra y se rehace)>
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
v2=${1:?falta la carpeta de la v2}
F=${2:?falta la carpeta del HOME falso}
REAL=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory | awk '{print $2}')
[ -n "$REAL" ] && [ "$F" != "$REAL" ] && [ "$F" != "/" ] || { echo "HOME falso no válido"; exit 1; }
RT="$REAL/touchbar"
FT="$F/touchbar"

limpiar() {
  if [ -d "$F" ]; then chflags -R nouchg "${F:?}" 2>/dev/null; rm -rf "${F:?}"; fi
}
limpiar
mkdir -p "$F/Library/Application Support/MTMR" "$FT/instalador" "$FT/scripts/iconos" "$FT/mtmr/color/v2" || exit 1

# lo que está instalado: el preset y el manifiesto (con las rutas del HOME real cambiadas por las del falso)
cp "$REAL/Library/Application Support/MTMR/items.json" "$F/Library/Application Support/MTMR/items.json"
sed "s|$REAL|$F|g" "$RT/instalador/instalado.sha256" > "$FT/instalador/instalado.sha256"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  case "$ruta" in
    "$F/Library/Application Support/MTMR/items.json") continue ;;
  esac
  mkdir -p "$(dirname "$ruta")"
  cp "$real" "$ruta" || { echo "no pude copiar $real"; exit 1; }
done < "$FT/instalador/instalado.sha256"
# los candados como están de verdad: el preset, el manifiesto y los archivos del manifiesto (menos el mismo preset ya contado)
chmod 444 "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  if ls -lOd "$real" | awk '{print $5}' | grep -q uchg; then chmod a-w "$ruta"; chflags uchg "$ruta"; fi
done < "$FT/instalador/instalado.sha256"
chflags uchg "$FT/instalador/instalado.sha256"
# la v2 (sin candados: todavía no se aplica)
for f in items-v2.json acciones.sh sesion-claude.py actualizar-a-v2.sh regresar-a-v1.sh; do cp "$v2/$f" "$FT/mtmr/color/v2/$f"; done


