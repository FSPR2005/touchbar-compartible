#!/bin/sh
# Ensayo de actualizar-a-v3.sh y regresar-a-v2.sh con --aplicar, SOLO dentro de un HOME falso (una carpeta hf-… que tú le das): no toca nada real (ni MTMR, ni el vigía,
# ni el preset instalado). El HOME falso lo arma home_falso_v3.sh: la v2 revisión 2 instalada (copia), el manifiesto con sus candados y la carpeta v3/ tal como está.
#
# Uso: sh ensayo_flujo_v3.sh <HOME falso: ruta absoluta de una carpeta hf-… (se borra y se rehace)>
# Recorre: ver lo que haría (sin --aplicar), aplicar, aplicar otra vez, ver lo que regresaría, regresar, regresar otra vez, volver a aplicar y regresar.
# 'IDÉNTICO' es que huella, permiso y candado de los 16 archivos que importan, y lo que hay en las carpetas del preset y del manifiesto, son iguales a la foto de
# referencia, y que `shasum -c instalado.sha256` da OK en todas las líneas. Termina con una línea 'RESUMEN flujo: N comprobaciones, M fallaron'.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
F=${1:?falta la carpeta del HOME falso}
aqui=$(cd "$(dirname "$0")" && pwd)
FT="$F/touchbar"
V="$FT/mtmr/color/v3"
sh "$aqui/home_falso_v3.sh" "$F" > /dev/null || exit 1
comprobaciones=0
fallaron=0

foto() {   # permisos, candado, huella y ruta de lo que importa; y lo que hay en las carpetas donde se dejan los temporales
  for f in "$F/Library/Application Support/MTMR/items.json" "$FT/instalador/instalado.sha256" "$FT/scripts/ram.py" "$FT/scripts/claude-barra.py" \
           "$FT/mtmr/color/acciones.sh" "$FT/mtmr/color/forzar.sh" "$FT/mtmr/color/brillo.py" "$FT/mtmr/color/v2/acciones.sh" "$FT/mtmr/color/v2/sesion-claude.py" \
           "$V/items-v3.json" "$V/acciones.sh" "$V/claude-barra.py" "$V/sesion-claude.py" "$V/ram.py" "$V/pegar.applescript" "$V/prompts/goal.md"; do
    printf '%s  %s  %s\n' "$(ls -lO "$f" | awk '{print $1, $5}')" "$(shasum -a 256 "$f" | awk '{print substr($1,1,12)}')" "${f#$F/}"
  done
  printf 'carpeta MTMR: %s\n' "$(ls -A "$F/Library/Application Support/MTMR" | tr '\n' ' ')"
  printf 'carpeta instalador: %s\n' "$(ls -A "$FT/instalador" | tr '\n' ' ')"
}
verifica() {   # shasum -c del instalado.sha256 de ese HOME
  ( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | sed 's|^'"$F"'|…|' )
}
cuenta_ok() { ( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | grep -c ': OK$' ); }
cuenta_mal() { ( cd / && shasum -a 256 -c "$FT/instalador/instalado.sha256" 2>&1 | grep -vc ': OK$' ); }
corre() {   # corre un script con HOME falso y recorta las rutas y las líneas de huellas completas
  HOME="$F" TMPDIR="$F/tmp" nice -n 15 sh "$@" 2>&1 | sed "s|$F|…|g" | grep -v '^      [0-9a-f]\{64\}  '
}
paso() { echo; echo "################ $*"; }
cuenta() {   # cuenta una comprobación: $1 = 0 si pasó
  comprobaciones=$((comprobaciones + 1))
  [ "$1" -eq 0 ] || fallaron=$((fallaron + 1))
}
igual_a() {   # compara la foto de ahora contra un archivo de fotos, y shasum -c
  foto > "$F/foto-ahora.txt"
  if cmp -s "$F/foto-ahora.txt" "$1"; then
    echo ">> IDÉNTICO a $2: huellas, permisos, candados y carpetas"; cuenta 0
  else
    echo ">> DIFERENCIAS contra $2:"; diff "$1" "$F/foto-ahora.txt"; cuenta 1
  fi
}
esperar_salida() {   # $1 = código esperado, $2 = código real, $3 = qué se probó
  if [ "$1" = "$2" ]; then echo ">> salida $2, como se esperaba ($3)"; cuenta 0; else echo ">> SALIDA $2 y se esperaba $1 ($3)"; cuenta 1; fi
}
corre_y_sale() {   # corre un script mostrando su salida y deja su código en $codigo (la salida va a un archivo para no perder el código en la tubería)
  HOME="$F" TMPDIR="$F/tmp" nice -n 15 sh "$@" > "$F/salida.txt" 2>&1
  codigo=$?
  sed "s|$F|…|g" "$F/salida.txt" | grep -v '^      [0-9a-f]\{64\}  '
}

echo "################ HOME falso: $F"
echo "== estado de antes (lo instalado hoy, copiado): la v2 revisión 2"
foto | tee "$F/foto-rev2.txt"
verifica | sed 's/^/  /'
echo "shasum -c: $(cuenta_ok) archivos en OK"
[ "$(cuenta_mal)" -eq 0 ]; cuenta $?

paso "1) actualizar-a-v3.sh SIN --aplicar (solo enseña)"
corre_y_sale "$V/actualizar-a-v3.sh"
esperar_salida 0 "$codigo" "sin --aplicar"
igual_a "$F/foto-rev2.txt" "la v2 revisión 2 (sin --aplicar no cambia nada)"
[ ! -e "$V/respaldos" ]; cuenta $?; echo ">> no existe v3/respaldos/ (nada se guardó)"

paso "2) actualizar-a-v3.sh --aplicar"
corre_y_sale "$V/actualizar-a-v3.sh" --aplicar
esperar_salida 0 "$codigo" "--aplicar"
echo; echo "== estado después de aplicar"; foto | tee "$F/foto-v3.txt"
echo "shasum -c: $(cuenta_ok) archivos en OK"
[ "$(cuenta_ok)" -eq 19 ] && [ "$(cuenta_mal)" -eq 0 ]; cuenta $?
echo "== v3/respaldos/"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'
echo "== estado para regresar"; sed "s|$F|…|g; s/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/g" "$V/respaldos/ULTIMO-APLICADO.txt"
echo "== el manifiesto que quedó (rutas recortadas)"; sed "s|$F|…|g" "$FT/instalador/instalado.sha256" | awk '{print substr($1,1,12) "  " $2 " " $3}'

paso "3) otra vez --aplicar"
corre_y_sale "$V/actualizar-a-v3.sh" --aplicar
esperar_salida 0 "$codigo" "ya estaba puesta"
igual_a "$F/foto-v3.txt" "la v3 (la segunda vez no cambia nada)"

paso "4) regresar-a-v2.sh SIN --aplicar (con la v3 puesta)"
corre_y_sale "$V/regresar-a-v2.sh"
esperar_salida 0 "$codigo" "sin --aplicar"
igual_a "$F/foto-v3.txt" "la v3 (sin --aplicar no cambia nada)"

paso "5) regresar-a-v2.sh --aplicar"
corre_y_sale "$V/regresar-a-v2.sh" --aplicar
esperar_salida 0 "$codigo" "--aplicar"
echo; echo "== estado después de regresar"; foto
verifica | sed 's/^/  /'
igual_a "$F/foto-rev2.txt" "lo de antes de aplicar nada (la v2 revisión 2)"
[ "$(cuenta_ok)" -eq 13 ] && [ "$(cuenta_mal)" -eq 0 ]; cuenta $?; echo ">> shasum -c: $(cuenta_ok) archivos en OK"
echo "== v3/respaldos/ después de regresar"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'

paso "6) otra vez regresar-a-v2.sh --aplicar (ya no hay nada que regresar)"
corre_y_sale "$V/regresar-a-v2.sh" --aplicar
esperar_salida 1 "$codigo" "se niega: no hay estado"
igual_a "$F/foto-rev2.txt" "la v2 revisión 2 (el regresar sin estado no cambió nada)"

paso "7) volver a aplicar la v3 (después de regresar)"
corre_y_sale "$V/actualizar-a-v3.sh" --aplicar
esperar_salida 0 "$codigo" "--aplicar otra vez"
igual_a "$F/foto-v3.txt" "la v3 de la primera vez (huellas, permisos y candados)"
echo "shasum -c: $(cuenta_ok) archivos en OK"
[ "$(cuenta_ok)" -eq 19 ] && [ "$(cuenta_mal)" -eq 0 ]; cuenta $?
echo "== v3/respaldos/"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'

paso "8) y otra vez a la v2 revisión 2"
corre_y_sale "$V/regresar-a-v2.sh" --aplicar
esperar_salida 0 "$codigo" "--aplicar"
igual_a "$F/foto-rev2.txt" "lo de antes de aplicar nada (la v2 revisión 2)"
echo "shasum -c: $(cuenta_ok) archivos en OK"
[ "$(cuenta_ok)" -eq 13 ] && [ "$(cuenta_mal)" -eq 0 ]; cuenta $?
echo "== v3/respaldos/ al final"; ls "$V/respaldos" | sed 's/[0-9]\{8\}-[0-9]\{6\}/AAAAMMDD-HHMMSS/'
echo
echo "RESUMEN flujo: $comprobaciones comprobaciones, $fallaron fallaron"
[ "$fallaron" -eq 0 ]
