#!/bin/sh
# Rehace todo lo de la v2: compila los programas de Swift, arma acciones.sh, construye el preset, lo valida, dibuja las vistas y deja la carpeta
# de la v2 lista (con las huellas de los scripts al día).
#
# Uso: sh armar_todo.sh <carpeta de trabajo (se crea)> <carpeta de la v2 de destino> [--rev 1|2] [--sep-panel N] [--anteriores huella,huella]
#
# Necesita: swiftc con el SDK de macOS (en esta Mac: /Library/Developer/CommandLineTools/SDKs/MacOSX15.5.sdk), /usr/bin/python3 y osacompile.
# Todo corre con prioridad baja (nice -n 15). Los programas de Swift se compilan dentro de la carpeta de trabajo, no en /tmp.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
trabajo=${1:?falta la carpeta de trabajo}
destino=${2:?falta la carpeta de la v2 de destino}
shift 2
rev=2; sep=8; anteriores=
while [ $# -gt 0 ]; do
  case $1 in
    --rev) rev=$2; shift 2 ;;
    --sep-panel) sep=$2; shift 2 ;;
    --anteriores) anteriores=$2; shift 2 ;;
    *) echo "argumento desconocido: $1"; exit 2 ;;
  esac
done
SDK=${SDK:-/Library/Developer/CommandLineTools/SDKs/MacOSX15.5.sdk}
PY="/usr/bin/python3 -I -S -B"
mkdir -p "$trabajo/compilados" "$trabajo/salida" || exit 1
V1="$HOME/touchbar/mtmr/color"

echo "== 1. compilar vista-v2"
nice -n 15 swiftc -sdk "$SDK" -swift-version 5 -O -o "$trabajo/compilados/vista-v2" "$aqui/vista-v2.swift" || exit 1
export VISTA_V2="$trabajo/compilados/vista-v2"

echo "== 2. acciones.sh de la v2 (a partir del de la v1, con los cambios puntuales)"
nice -n 15 $PY "$aqui/construir_acciones_v2.py" "$V1/acciones.sh" "$trabajo/salida/acciones.sh" || exit 1
/bin/sh -n "$trabajo/salida/acciones.sh" || exit 1

echo "== 3. el preset (revisión $rev)"
nice -n 15 $PY "$aqui/construir_v2.py" "$trabajo/salida" --rev "$rev" --sep-panel "$sep" || exit 1

echo "== 4. validar"
if [ "$rev" = 1 ]; then permite="--permite-hueco control/musica"; else permite=""; fi
# shellcheck disable=SC2086
nice -n 15 /usr/bin/python3 -I -B "$aqui/validar_v2.py" "$trabajo/salida/items-v2.json" "$trabajo/salida/acciones.sh" "$trabajo/salida/escenario-vista.json" $permite || exit 1

echo "== 5. vistas"
( cd "$trabajo/salida" && nice -n 15 "$VISTA_V2" barras items-v2.json escenario-vista.json . vista && nice -n 15 "$VISTA_V2" huecos items-v2.json escenario-vista.json huecos.png ) || exit 1
for n in principal panel; do
  if [ -f "$trabajo/salida/estados-$n.json" ]; then
    ( cd "$trabajo/salida" && nice -n 15 "$VISTA_V2" chips items-v2.json "estados-$n.json" "vista-estados-$n.png" "$(cat "estados-$n.json.clave")" 2 ) || exit 1
  fi
done

echo "== 6. la carpeta de la v2"
if [ -n "$anteriores" ]; then ant="--anteriores $anteriores"; else ant=; fi
# shellcheck disable=SC2086
nice -n 15 $PY "$aqui/finalizar_v2.py" "$trabajo/salida/items-v2.json" "$trabajo/salida/acciones.sh" "$destino/sesion-claude.py" "$destino" $ant || exit 1
mkdir -p "$destino/vistas" "$destino/guiones" "$destino/iconos"
for n in principal claudes control control-mas control-musica capturas; do cp "$trabajo/salida/vista-$n.png" "$destino/vistas/vista-v2-$n.png"; done
cp "$trabajo/salida/huecos.png" "$destino/vistas/vista-v2-huecos.png"
for n in principal panel; do [ -f "$trabajo/salida/vista-estados-$n.png" ] && cp "$trabajo/salida/vista-estados-$n.png" "$destino/vistas/vista-v2-progreso-estados-$n.png"; done
cp "$trabajo/salida/guiones/"*.applescript "$destino/guiones/"
cp "$trabajo/salida/escenario-vista.json" "$destino/escenario-vista.json"
nice -n 15 $PY "$aqui/iconos_v2.py" "$destino/iconos" > /dev/null
echo "listo: $destino"
