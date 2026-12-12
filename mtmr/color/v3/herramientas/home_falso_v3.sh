#!/bin/sh
# Arma un HOME falso con una copia de lo instalado hoy y de la carpeta v3/ TAL COMO ESTÁ, para ensayar actualizar-a-v3.sh y regresar-a-v2.sh con --aplicar sin tocar
# nada real:
#   - el preset instalado: la v2 revisión 2 (v2/revisiones/rev-2/items-v2.json, cuya huella tiene que ser la que dice el manifiesto real);
#   - el manifiesto instalador/instalado.sha256 con sus rutas traducidas al HOME falso y los archivos que lista, con los mismos candados 'uchg' que tienen de verdad;
#   - v3/ con los archivos que revisan los scripts (items-v3.json, acciones.sh, claude-barra.py, sesion-claude.py, ram.py, pegar.applescript y prompts/goal.md)
#     y los dos scripts, con su permiso de verdad y sin candados (nada se aplicó);
#   - uso/registrar.py y uso/uso_nucleo.py, y la carpeta instalador/siempre/ (para PAUSA).
# Solo lee dentro de touchbar/ (nunca ~/Library, ni MTMR, ni su preset instalado); solo escribe (y borra) la carpeta que se le pide, que tiene que llamarse hf-… o home-falso….
# Uso: sh home_falso_v3.sh <HOME falso: ruta absoluta de una carpeta hf-… o home-falso… (se borra y se rehace)>
# Variable V3_FUENTE: carpeta de la que se copian los archivos de v3/ (por omisión, la de verdad: la que tiene este script).
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
F=${1:?falta la carpeta del HOME falso}
REAL=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory | awk '{print $2}')
case "$F" in /*) ;; *) echo "el HOME falso tiene que ser una ruta absoluta"; exit 1 ;; esac
case "${F##*/}" in hf-*|home-falso*) ;; *) echo "la carpeta del HOME falso tiene que llamarse hf-… o home-falso… (para no borrar otra por error)"; exit 1 ;; esac
[ -n "$REAL" ] && [ "$F" != "$REAL" ] && [ "$F" != "/" ] || { echo "HOME falso no válido"; exit 1; }
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
FUENTE=${V3_FUENTE:-$(dirname "$aqui")}
RT="$REAL/touchbar"
FT="$F/touchbar"
V="$FT/mtmr/color/v3"
REV2="$RT/mtmr/color/v2/revisiones/rev-2/items-v2.json"
sha_rev2=2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b

if [ -d "$F" ]; then chflags -R nouchg "${F:?}" 2>/dev/null; rm -rf "${F:?}"; fi
mkdir -p "$F/Library/Application Support/MTMR" "$F/tmp" "$FT/instalador/siempre" "$FT/scripts/iconos" "$FT/mtmr/color/v2" "$FT/uso" "$V/prompts" || exit 1

# el preset instalado es el de la revisión 2: se comprueba que su huella sea la que el manifiesto real dice que tiene el preset instalado
[ "$(shasum -a 256 "$REV2" | awk '{print $1}')" = "$sha_rev2" ] || { echo "items-v2.json de la revisión 2 no tiene la huella esperada"; exit 1; }
[ "$(head -n 1 "$RT/instalador/instalado.sha256" | awk '{print $1}')" = "$sha_rev2" ] || { echo "el manifiesto real no dice que el preset instalado es el de la revisión 2"; exit 1; }
cp "$REV2" "$F/Library/Application Support/MTMR/items.json" || exit 1

# el manifiesto y los archivos que lista (los de dentro de touchbar/; el preset ya está)
sed "s|$REAL|$F|g" "$RT/instalador/instalado.sha256" > "$FT/instalador/instalado.sha256"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  case "$ruta" in "$F/Library/Application Support/MTMR/items.json") continue ;; esac
  mkdir -p "$(dirname "$ruta")"
  cp "$real" "$ruta" || { echo "no pude copiar $real"; exit 1; }
done < "$FT/instalador/instalado.sha256"

# los archivos de v3/ que revisan los scripts, y los scripts: tal como están, sin candado
for f in items-v3.json acciones.sh claude-barra.py sesion-claude.py ram.py pegar.applescript prompts/goal.md actualizar-a-v3.sh regresar-a-v2.sh; do
  cp -p "$FUENTE/$f" "$V/$f" || exit 1
  chflags nouchg "$V/$f"   # sin candado, aunque la fuente lo tuviera (cp -p copia también las banderas)
done
for f in registrar.py uso_nucleo.py; do cp "$RT/uso/$f" "$FT/uso/$f" || exit 1; done

# los candados como están de verdad: el preset, el manifiesto y los archivos del manifiesto que ya los tienen
chmod 444 "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256"
chflags uchg "$F/Library/Application Support/MTMR/items.json"
while IFS= read -r linea; do
  ruta=${linea#*  }
  real=$(printf '%s' "$ruta" | sed "s|^$F|$REAL|")
  case "$ruta" in "$F/Library/Application Support/MTMR/items.json") continue ;; esac
  if ls -lOd "$real" | awk '{print $5}' | grep -q uchg; then chmod a-w "$ruta"; chflags uchg "$ruta"; fi
done < "$FT/instalador/instalado.sha256"
chflags uchg "$FT/instalador/instalado.sha256"
echo "HOME falso listo: $F"
