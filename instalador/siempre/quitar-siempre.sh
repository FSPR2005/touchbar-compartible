#!/bin/sh
# Quita el vigía de MTMR: lo descarga de launchd y borra su plist de ~/Library/LaunchAgents.
# NO cierra MTMR: solo deja de vigilarla. Los registros (~/Library/Logs/vigia-mtmr/) y el archivo PAUSA no se tocan.
#
# Uso:  sh quitar-siempre.sh            enseña lo que haría, sin tocar nada
#       sh quitar-siempre.sh --aplicar  lo hace

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
etiqueta=local.vigia-mtmr
plist_destino="$HOME/Library/LaunchAgents/$etiqueta.plist"
logs="$HOME/Library/Logs/vigia-mtmr"
launchctl=${VIGIA_LAUNCHCTL:-/bin/launchctl}   # solo para ensayos con un launchctl de mentira
dominio="gui/$(id -u)"

uso="Uso: sh quitar-siempre.sh [--aplicar]"
modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "$uso"; exit 2; }; modo=aplicar ;;
  *) echo "$uso"; exit 2 ;;
esac
[ "$(id -u)" -ne 0 ] || { echo "No lo corras con sudo: el vigía es de tu usuario ($dominio)."; exit 1; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}
cargado() { "$launchctl" print "$dominio/$etiqueta" >/dev/null 2>&1; }
pid_mtmr() { pgrep -U "$(id -u)" -x MTMR | head -n 1; }

echo "MTMR siempre en la Touch Bar: quitar el vigía (modo: $modo)"
echo
echo "== Qué hay ahora =="
if cargado; then esta_cargado=1; echo "  el vigía está cargado en launchd ($dominio/$etiqueta)"
else esta_cargado=0; echo "  el vigía no está cargado en launchd ($dominio/$etiqueta)"; fi
if [ -e "$plist_destino" ]; then hay_plist=1; echo "  está: $plist_destino"
else hay_plist=0; echo "  no está: $plist_destino"; fi
pid=$(pid_mtmr)
if [ -n "$pid" ]; then echo "  MTMR está corriendo (pid $pid): no se toca"; else echo "  MTMR no está corriendo: no se toca"; fi
if [ -e "$logs" ]; then echo "  hay registros en $logs: no se tocan"; fi
if [ -e "$aqui/PAUSA" ]; then echo "  existe $aqui/PAUSA: no se toca"; fi

echo
echo "== Pasos =="
if [ "$esta_cargado" = 0 ] && [ "$hay_plist" = 0 ]; then
  echo "(no hay nada que quitar)"
  exit 0
fi
echo "1. Descargarlo de launchd"
if [ "$esta_cargado" = 1 ]; then haz "$launchctl" bootout "$dominio/$etiqueta"; else echo "  (no estaba cargado)"; fi
echo "2. Borrar su plist de ~/Library/LaunchAgents (el original sigue en $aqui)"
if [ "$hay_plist" = 1 ]; then haz rm -f "$plist_destino"; else echo "  (no estaba)"; fi
echo "3. Comprobar"
if [ "$modo" = aplicar ]; then
  if cargado; then echo "  FALLÓ: launchctl print $dominio/$etiqueta todavía lo encuentra"; exit 1; fi
  echo "  ok: launchctl print $dominio/$etiqueta ya no lo encuentra"
  if [ -e "$plist_destino" ]; then echo "  FALLÓ: sigue existiendo $plist_destino"; exit 1; fi
  echo "  ok: ya no existe $plist_destino"
else
  echo "  haría: $launchctl print $dominio/$etiqueta   (debe fallar: ya no está cargado)"
  echo "         y comprobaría que ya no existe $plist_destino"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo: el vigía ya no vigila. MTMR quedó como estaba (abierta si lo estaba); si la cierras, ya no vuelve sola."
else
  echo "No cambié nada. Para hacerlo de verdad: sh \"$aqui/quitar-siempre.sh\" --aplicar"
fi
echo "Para volver a ponerlo:  sh \"$aqui/instalar-siempre.sh\" --aplicar"
