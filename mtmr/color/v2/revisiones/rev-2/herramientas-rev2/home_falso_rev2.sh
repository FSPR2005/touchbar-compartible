#!/bin/sh
# Arma un HOME falso con una copia de lo instalado hoy (el preset de la v1, el manifiesto con sus rutas traducidas y los archivos que lista, con los mismos
# candados 'uchg' que tienen de verdad) y la carpeta v2 TAL COMO ESTÁ: la raíz (revisión 1.1, con acciones.sh y sesion-claude.py) y revisiones/rev-2/.
# Solo lee lo real; solo escribe (y borra) la carpeta que se le pide, que tiene que llamarse hf-… o home-falso….
# Uso: sh home_falso_rev2.sh <HOME falso: ruta absoluta de una carpeta hf-… o home-falso… (se borra y se rehace)>
# Variable REV2: carpeta de la que se copia la revisión 2 (por omisión, la de verdad: revisiones/rev-2 junto a este script).
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
F=${1:?falta la carpeta del HOME falso}
REAL=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory | awk '{print $2}')
case "$F" in /*) ;; *) echo "el HOME falso tiene que ser una ruta absoluta"; exit 1 ;; esac
case "${F##*/}" in hf-*|home-falso*) ;; *) echo "la carpeta del HOME falso tiene que llamarse hf-… o home-falso… (para no borrar otra por error)"; exit 1 ;; esac
[ -n "$REAL" ] && [ "$F" != "$REAL" ] && [ "$F" != "/" ] || { echo "HOME falso no válido"; exit 1; }
RT="$REAL/touchbar"
FT="$F/touchbar"
V="$FT/mtmr/color/v2"
RV="$RT/mtmr/color/v2"
if [ -d "$F" ]; then chflags -R nouchg "${F:?}" 2>/dev/null; rm -rf "${F:?}"; fi
mkdir -p "$F/Library/Application Support/MTMR" "$FT/instalador" "$FT/scripts/iconos" "$FT/mtmr/color/v2/revisiones/rev-2" || exit 1
cp "$REAL/Library/Application Support/MTMR/items.json" "$F/Library/Application Support/MTMR/items.json" || exit 1
sed "s|$REAL|$F|g" "$RT/instalador/instalado.sha256" > "$FT/instalador/instalado.sha256"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  case "$ruta" in "$F/Library/Application Support/MTMR/items.json") continue ;; esac
  mkdir -p "$(dirname "$ruta")"
  cp "$real" "$ruta" || { echo "no pude copiar $real"; exit 1; }
done < "$FT/instalador/instalado.sha256"
chmod 444 "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  if ls -lOd "$real" | awk '{print $5}' | grep -q uchg; then chmod a-w "$ruta"; chflags uchg "$ruta"; fi
done < "$FT/instalador/instalado.sha256"
chflags uchg "$FT/instalador/instalado.sha256"
# la carpeta v2 como está: la raíz (revisión 1.1) y revisiones/rev-2 (todavía sin candados: nada se aplicó)
for f in items-v2.json acciones.sh sesion-claude.py actualizar-a-v2.sh regresar-a-v1.sh; do cp "$RV/$f" "$V/$f" || exit 1; done
for f in items-v2.json actualizar-a-v2.sh regresar-a-v1.sh; do cp "${REV2:-$RV/revisiones/rev-2}/$f" "$V/revisiones/rev-2/$f" || exit 1; done
echo "HOME falso listo: $F"
