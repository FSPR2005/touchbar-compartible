#!/bin/sh
# Rehace las vistas de la v3 desde items-v3.json: compila vista-v3.swift y dibuja la barra principal con Terminal, Chrome y otra app al frente,
# los cinco paneles, vista-v3-huecos.png y hoja-v3.png (todas en una sola imagen). Con --prueba-huecos hace además
# prueba-huecos-con-defecto.png: la misma vista de huecos con un preset roto a propósito, para ver cómo se ve un hueco (rayas rojas).
#
# Uso: sh hacer_vistas_v3.sh <carpeta de trabajo (se crea; ahí queda el programa compilado)> [<carpeta de salida; por omisión v3/vistas>] [--prueba-huecos]
# Sale con 0 si las ocho barras llenan 1085 pt sin negro de más y sin textos cortados; con 1 si no (la tabla dice cuál).
# Todo con prioridad baja (nice -n 15), uno a la vez, y solo con la Mac descansada: si la carga (vm.loadavg, el primer número) pasa de 8 espera hasta 20 minutos.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
v3=$(dirname "$aqui")
trabajo=${1:?falta la carpeta de trabajo}
salida=$v3/vistas
prueba=no
shift
for a in "$@"; do
  case $a in
    --prueba-huecos) prueba=si ;;
    *) salida=$a ;;
  esac
done
SDK=${SDK:-/Library/Developer/CommandLineTools/SDKs/MacOSX15.5.sdk}
if [ -d "$SDK" ]; then sdk="-sdk $SDK"; else sdk=; fi

esperar_carga() {
  n=0
  while :; do
    c=$(sysctl -n vm.loadavg | awk '{print $2}')
    if awk -v c="$c" 'BEGIN { exit !(c + 0 <= 8) }'; then return 0; fi
    n=$((n + 1))
    [ "$n" -le 60 ] || { echo "la Mac sigue cargada (carga $c): lo dejo para después"; exit 3; }
    echo "carga $c (más de 8): espero 20 s ($n de 60)"
    sleep 20
  done
}

mkdir -p "$trabajo" "$salida" || exit 1
echo "== 1. compilar vista-v3 (nice -n 15)"
esperar_carga
# shellcheck disable=SC2086
nice -n 15 swiftc $sdk -swift-version 5 -O -o "$trabajo/vista-v3" "$aqui/vista-v3.swift" || exit 1

echo "== 2. dibujar las vistas en $salida"
esperar_carga
nice -n 15 "$trabajo/vista-v3" vistas "$v3/items-v3.json" "$v3/modelo-v3.json" "$aqui/escenario-vista-v3.json" "$salida"
resultado=$?

if [ "$prueba" = si ]; then
  echo "== 3. prueba de huecos: un preset roto a propósito tiene que salir rayado en rojo y con código 1"
  esperar_carga
  /usr/bin/python3 -I - "$v3/items-v3.json" "$trabajo/items-roto.json" <<'EOF' || exit 1
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
d.pop(13)                                  # sin el progreso de la barra principal
d[4]["items"][11]["items"].pop()           # sin el último botón de Capturas (dentro de Control)
d[2]["items"][5]["width"] = 130            # un lugar de Claudes más angosto (155 → 130): el panel se queda corto
json.dump(d, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
EOF
  mkdir -p "$trabajo/vistas-roto"
  nice -n 15 "$trabajo/vista-v3" vistas "$trabajo/items-roto.json" "$v3/modelo-v3.json" "$aqui/escenario-vista-v3.json" "$trabajo/vistas-roto" > "$trabajo/vistas-roto.txt"
  codigo=$?
  grep -E '^(HUECO|NEGRO|[0-9]+ problema)' "$trabajo/vistas-roto.txt"
  if [ "$codigo" -ne 1 ] || ! grep -q '^HUECO: Barra principal' "$trabajo/vistas-roto.txt" || ! grep -q '^HUECO: .*Capturas' "$trabajo/vistas-roto.txt" || ! grep -q '^HUECO: .*Claudes' "$trabajo/vistas-roto.txt"; then
    echo "la prueba de huecos NO encontró los tres huecos puestos a propósito (salida $codigo)"; exit 1
  fi
  cp "$trabajo/vistas-roto/vista-v3-huecos.png" "$salida/prueba-huecos-con-defecto.png" || exit 1
  echo "hecho: $salida/prueba-huecos-con-defecto.png (lo esperado: 3 barras con hueco y salida 1)"
fi
exit $resultado
