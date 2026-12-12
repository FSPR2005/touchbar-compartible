#!/bin/sh
# Ensayo de la revisión 2 con --aplicar, SOLO dentro de un HOME falso (una carpeta hf-… que tú le das): no toca nada real (ni MTMR, ni el vigía, ni el preset instalado).
# La carpeta v2 se arma TAL COMO ESTÁ de verdad: la raíz (revisión 1.1, con acciones.sh y sesion-claude.py) y revisiones/rev-2/.
#
# Uso: sh ensayo_rev2.sh <directo|desde-1.1|volver-a-1.1> <HOME falso: ruta absoluta de una carpeta hf-… (se borra y se rehace)>
#   directo        v1 -> 2 (script de revisiones/rev-2) -> regresar a la v1
#   desde-1.1      v1 -> 1.1 (script de la raíz) -> 2 (script de revisiones/rev-2, sin pasar por la v1) -> regresar a la v1
#   volver-a-1.1   v1 -> 1.1 -> 2 -> regresar a la v1 -> 1.1 otra vez (script de la raíz) -> regresar a la v1
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
flujo=${1:?falta el flujo}
F=${2:?falta la carpeta del HOME falso}
aqui=$(cd "$(dirname "$0")" && pwd)
FT="$F/touchbar"
V="$FT/mtmr/color/v2"
R2="$V/revisiones/rev-2"
sh "$aqui/home_falso_rev2.sh" "$F" > /dev/null || exit 1

foto() {   # permisos, candado, huella y ruta de lo que importa
  for f in "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256" "$FT/scripts/ram.py" "$FT/scripts/claude-barra.py" \
           "$FT/mtmr/color/acciones.sh" "$FT/mtmr/color/forzar.sh" "$FT/mtmr/color/brillo.py" "$V/acciones.sh" "$V/sesion-claude.py"; do
    printf '%s  %s  %s\n' "$(ls -lO "$f" | awk '{print $1, $5}')" "$(shasum -a 256 "$f" | awk '{print substr($1,1,12)}')" "${f#$F/}"
  done
}
verifica() {   # shasum -c del instalado.sha256 de ese HOME
  ( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | sed 's|^'"$F"'|…|' )
}
cuenta_ok() { ( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | grep -c ': OK$' ); }
corre() {   # corre un script con HOME falso y recorta las rutas
  HOME="$F" sh "$@" 2>&1 | sed "s|$F|…|g" | grep -v '^      [0-9a-f]\{64\}  '
}
paso() { echo; echo "################ $*"; }

echo "################ HOME falso ($flujo): $F"
echo "== estado de antes (lo instalado hoy, copiado): la v1"
foto | tee "$F/foto-v1.txt"
verifica | sed 's/^/  /'

igual_a() {   # compara la foto de ahora contra un archivo de fotos
  foto > "$F/foto-ahora.txt"
  if cmp -s "$F/foto-ahora.txt" "$1"; then echo ">> IDÉNTICO a $2: huellas, permisos y candados"; else echo ">> DIFERENCIAS contra $2:"; diff "$1" "$F/foto-ahora.txt"; fi
}

case "$flujo" in
directo)
  paso "1) revisiones/rev-2/actualizar-a-v2.sh SIN --aplicar (solo enseña)"
  corre "$R2/actualizar-a-v2.sh"
  igual_a "$F/foto-v1.txt" "la v1 (sin --aplicar no cambia nada)"
  paso "2) revisiones/rev-2/actualizar-a-v2.sh --aplicar"
  corre "$R2/actualizar-a-v2.sh" --aplicar
  echo; echo "== estado después de aplicar"; foto; echo "shasum -c: $(cuenta_ok) archivos en OK"
  echo "== respaldos/ (en la raíz de v2/)"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'
  echo "== estado para regresar"; sed "s|$F|…|g; s/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/g" "$V/respaldos/ULTIMO-APLICADO.txt"
  paso "3) otra vez --aplicar"
  corre "$R2/actualizar-a-v2.sh" --aplicar | sed -n '/Comprobaciones/,$p' | head -24
  paso "4) revisiones/rev-2/regresar-a-v1.sh SIN --aplicar"
  corre "$R2/regresar-a-v1.sh"
  paso "5) revisiones/rev-2/regresar-a-v1.sh --aplicar"
  corre "$R2/regresar-a-v1.sh" --aplicar
  echo; echo "== estado después de regresar"; foto
  verifica | sed 's/^/  /'
  igual_a "$F/foto-v1.txt" "lo de antes (la v1)"
  ;;
desde-1.1|volver-a-1.1)
  paso "1) 1.1: actualizar-a-v2.sh de la raíz SIN --aplicar y con --aplicar"
  corre "$V/actualizar-a-v2.sh" | sed -n '/Comprobaciones/,/Pasos/p' | head -16
  corre "$V/actualizar-a-v2.sh" --aplicar | sed -n '/== Pasos/,$p' | head -50
  echo; echo "== estado con la 1.1 puesta"; foto | tee "$F/foto-1.1.txt"; echo "shasum -c: $(cuenta_ok) archivos en OK"
  echo "== respaldos/ (en la raíz de v2/)"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'
  paso "2) revisión 2 como actualización de la 1.1: revisiones/rev-2/actualizar-a-v2.sh SIN --aplicar"
  corre "$R2/actualizar-a-v2.sh" | sed -n '1,45p'
  igual_a "$F/foto-1.1.txt" "la 1.1 (sin --aplicar no cambia nada)"
  paso "3) revisiones/rev-2/actualizar-a-v2.sh --aplicar"
  corre "$R2/actualizar-a-v2.sh" --aplicar | sed -n '/== Pasos/,$p' | head -60
  echo; echo "== estado con la 2 puesta"; foto | tee "$F/foto-2.txt"; echo "shasum -c: $(cuenta_ok) archivos en OK"
  echo "== estado para regresar (conserva las copias de la v1 y anota la actualización)"; sed "s|$F|…|g; s/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/g" "$V/respaldos/ULTIMO-APLICADO.txt"
  paso "4) otra vez --aplicar"
  corre "$R2/actualizar-a-v2.sh" --aplicar | tail -3
  paso "5) el regresar-a-v1.sh de la RAÍZ (1.1) con la 2 puesta: se niega y no toca nada"
  corre "$V/regresar-a-v1.sh" --aplicar | sed -n '/Comprobaciones/,$p' | head -12
  igual_a "$F/foto-2.txt" "la 2 (el regresar de la 1.1 no cambió nada)"
  paso "6) revisiones/rev-2/regresar-a-v1.sh SIN --aplicar"
  corre "$R2/regresar-a-v1.sh" | sed -n '1,40p'
  paso "7) revisiones/rev-2/regresar-a-v1.sh --aplicar (desde la 2, hasta la v1)"
  corre "$R2/regresar-a-v1.sh" --aplicar | sed -n '/== Pasos/,$p'
  echo; echo "== estado después de regresar"; foto
  verifica | sed 's/^/  /'
  igual_a "$F/foto-v1.txt" "lo de antes de aplicar nada (la v1)"
  if [ "$flujo" = volver-a-1.1 ]; then
    paso "8) volver a la 1.1: el actualizar-a-v2.sh de la raíz --aplicar (después de regresar a la v1)"
    corre "$V/actualizar-a-v2.sh" --aplicar | sed -n '/Comprobaciones/,$p' | head -50
    igual_a "$F/foto-1.1.txt" "la 1.1 de la primera vez"
    echo "shasum -c: $(cuenta_ok) archivos en OK"
    paso "9) y otra vez a la v1 con el regresar-a-v1.sh de la raíz (1.1)"
    corre "$V/regresar-a-v1.sh" --aplicar | sed -n '/== Pasos/,$p' | tail -8
    igual_a "$F/foto-v1.txt" "lo de antes de aplicar nada (la v1)"
    echo "== respaldos/ al final"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'
  fi
  ;;
*) echo "flujo desconocido: $flujo"; exit 2 ;;
esac
