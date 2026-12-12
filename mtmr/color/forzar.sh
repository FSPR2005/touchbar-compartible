#!/bin/sh
# Forzar salida sin permisos: no manda teclas ni controla otra app, así que no pide Accesibilidad ni Automatización.
#   1. Lista las apps abiertas con ventana (lsappinfo), sin Finder, Terminal, MTMR ni procesos del sistema.
#   2. Un diálogo de osascript (choose from list) deja elegir una.
#   3. Otro diálogo pide confirmar ('se pierde lo que no hayas guardado').
#   4. kill -TERM y, si a los 3 s sigue viva, kill -KILL.
# Los nombres de las apps van como argumentos de osascript, nunca pegados dentro del guion.
#
# Con TB_SIMULAR=1 solo imprime la lista que mostraría; no abre diálogos ni mata nada.

set -u
set -f   # sin expansión de comodines: los nombres de las apps pueden traer * ? [
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH

simulando() { [ "${TB_SIMULAR:-}" = 1 ]; }

avisar() {
  if simulando; then printf 'AVISO: %s\n' "$1"; return 0; fi
  /usr/bin/osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Touch Bar"' -e 'end run' "$1" >/dev/null 2>&1
}

# pid <TAB> nombre. Solo apps de tipo Foreground (las que tienen ventana y salen en el Dock). Si dos comparten nombre,
# se les agrega el pid para distinguirlas.
apps() {
  /usr/bin/lsappinfo list 2>/dev/null | /usr/bin/awk '
    BEGIN { n = 0 }
    function cierra() {
      if (nombre != "" && tipo == "Foreground" && pid ~ /^[0-9]+$/ && !excluida()) { pids[n] = pid; nombres[n] = nombre; cuenta[nombre]++; n++ }
    }
    function excluida() {
      if (id == "com.apple.finder" || id == "com.apple.Terminal" || id == "Toxblh.MTMR") return 1
      if (ruta ~ /^\/System\/Library\/(CoreServices|PrivateFrameworks)\//) return 1
      return 0
    }
    /^ *[0-9]+\) "/ { cierra(); nombre = $0; sub(/^ *[0-9]+\) "/, "", nombre); sub(/".*/, "", nombre); id = ""; ruta = ""; pid = ""; tipo = ""; next }
    /bundleID=/ { if ($0 !~ /NULL/) { id = $0; sub(/.*bundleID="/, "", id); sub(/".*/, "", id) } }
    /bundle path=/ { ruta = $0; sub(/.*bundle path="/, "", ruta); sub(/".*/, "", ruta) }
    /pid = / { pid = $0; sub(/.*pid = /, "", pid); sub(/ .*/, "", pid); tipo = $0; sub(/.*type="/, "", tipo); sub(/".*/, "", tipo) }
    END { cierra(); for (i = 0; i < n; i++) printf "%s\t%s\n", pids[i], (cuenta[nombres[i]] > 1 ? nombres[i] " (pid " pids[i] ")" : nombres[i]) }'
}

lista=$(apps)
if [ -z "$lista" ]; then
  avisar 'No encontré apps abiertas que se puedan forzar (Finder, Terminal y MTMR no se incluyen).'
  exit 0
fi

if simulando; then
  echo 'simulado: aparecería este diálogo con las apps abiertas (se omiten Finder, Terminal y MTMR):'
  printf '%s\n' "$lista" | /usr/bin/awk -F'\t' '{ print "  - " $2 "  (pid " $1 ")" }'
  exit 0
fi

# los nombres, uno por argumento (sin pid)
tab=$(printf '\t')
nombres=$(printf '%s\n' "$lista" | /usr/bin/awk -F"$tab" '{ print $2 }')
oldifs=$IFS
IFS='
'
set -- $nombres
IFS=$oldifs

elegida=$(/usr/bin/osascript -e 'on run a' -e 'activate' \
  -e 'set r to choose from list a with title "Forzar salida" with prompt "¿Qué app quieres cerrar a la fuerza?" OK button name "Elegir" cancel button name "Cancelar"' \
  -e 'if r is false then return ""' -e 'return item 1 of r' -e 'end run' "$@" 2>&1) || { avisar "No pude mostrar la lista: $(printf '%s' "$elegida" | /usr/bin/tr '\n' ' ' | LC_ALL=en_US.UTF-8 /usr/bin/cut -c1-160)"; exit 1; }
[ -n "$elegida" ] || exit 0

# el pid de la app elegida, buscado por nombre exacto en la misma lista
pid=$(printf '%s\n' "$lista" | /usr/bin/awk -F"$tab" -v n="$elegida" '$2 == n { print $1; exit }')
case $pid in ''|*[!0-9]*) avisar "No encontré '${elegida}' entre las apps abiertas."; exit 1 ;; esac
comando=$(/bin/ps -o comm= -p "$pid" 2>/dev/null) || comando=
[ -n "$comando" ] || { avisar "'${elegida}' ya no está abierta."; exit 0; }

confirma=$(/usr/bin/osascript -e 'on run a' -e 'activate' \
  -e 'display dialog (item 1 of a) buttons {"Cancelar", "Forzar salida"} default button "Cancelar" cancel button "Cancelar" with icon caution' \
  -e 'end run' "¿Forzar la salida de '${elegida}'? Se pierde lo que no hayas guardado." 2>&1)
case $confirma in *'button returned:Forzar salida'*) ;; *) exit 0 ;; esac

kill -TERM "$pid" 2>/dev/null || { avisar "No pude cerrar '${elegida}' (kill -TERM falló)."; exit 1; }
i=0
while [ "$i" -lt 6 ]; do
  /bin/sleep 0.5
  kill -0 "$pid" 2>/dev/null || { avisar "'${elegida}' se cerró."; exit 0; }
  i=$((i + 1))
done
# a los 3 s sigue viva: se confirma que el pid sigue siendo la misma app antes de forzarla
if [ "$(/bin/ps -o comm= -p "$pid" 2>/dev/null)" = "$comando" ]; then
  kill -KILL "$pid" 2>/dev/null
  /bin/sleep 0.3
  if kill -0 "$pid" 2>/dev/null; then avisar "No pude cerrar '${elegida}' ni con kill -KILL."; else avisar "'${elegida}' no respondía: la forcé a cerrar."; fi
else
  avisar "'${elegida}' se cerró."
fi
