#!/bin/sh
# Instala el vigía que mantiene MTMR siempre en la Touch Bar: copia local.vigia-mtmr.plist a
# ~/Library/LaunchAgents y lo carga en launchd (al iniciar sesión y cada 10 minutos).
#
# Uso:  sh instalar-siempre.sh            enseña lo que haría, sin tocar nada
#       sh instalar-siempre.sh --aplicar  lo hace
#
# Al cargarse, el vigía corre una vez de inmediato (RunAtLoad): si MTMR no está abierta, la abre.
# Para quitarlo:  sh quitar-siempre.sh --aplicar     Más en LEEME.md.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
etiqueta=local.vigia-mtmr
plist_origen="$aqui/$etiqueta.plist"
vigia="$aqui/vigia-mtmr.sh"
carpeta_agentes="$HOME/Library/LaunchAgents"
plist_destino="$carpeta_agentes/$etiqueta.plist"
log_vigia="$HOME/Library/Logs/vigia-mtmr/vigia.log"
app=/Applications/MTMR.app
id_app=Toxblh.MTMR
launchctl=${VIGIA_LAUNCHCTL:-/bin/launchctl}   # solo para ensayos con un launchctl de mentira
dominio="gui/$(id -u)"
# La huella de la copia auditada se lee de instalar.sh, que es su única fuente (líneas 'equipo=' y 'cdhash=').
pin() { sed -n "s/^$1=\([0-9A-Za-z]*\).*/\1/p" "$aqui/../instalar.sh" 2>/dev/null | head -n 1; }
equipo=$(pin equipo)
cdhash=$(pin cdhash)

uso="Uso: sh instalar-siempre.sh [--aplicar]"
modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "$uso"; exit 2; }; modo=aplicar ;;
  *) echo "$uso"; exit 2 ;;
esac
[ "$(id -u)" -ne 0 ] || { echo "No lo corras con sudo: el vigía es de tu usuario ($dominio)."; exit 1; }

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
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

revisar_app() {   # Si algo falla, lo dice y regresa 1. Mismas reglas que instalar.sh.
  [ -d "$app" ] || { echo "no existe $app"; return 1; }
  [ -n "$equipo" ] && [ -n "$cdhash" ] || { echo "no pude leer la huella auditada en $aqui/../instalar.sh"; return 1; }
  codesign --verify --deep --strict "$app" 2>/dev/null || { echo "la firma no es válida (codesign --verify --deep --strict)"; return 1; }
  firma=$(codesign -dvvv "$app" 2>&1)
  f_equipo=$(printf '%s\n' "$firma" | sed -n 's/^TeamIdentifier=//p')
  f_id=$(printf '%s\n' "$firma" | sed -n 's/^Identifier=//p')
  f_cdhash=$(printf '%s\n' "$firma" | sed -n 's/^CDHash=//p')
  [ "$f_equipo" = "$equipo" ] || { echo "Team ID '$f_equipo', se esperaba $equipo"; return 1; }
  [ "$f_id" = "$id_app" ] || { echo "identificador '$f_id', se esperaba $id_app"; return 1; }
  [ "$f_cdhash" = "$cdhash" ] || { echo "CDHash '$f_cdhash', se esperaba $cdhash: no es la copia auditada"; return 1; }
}

mostrar_estado() {   # lo que launchctl print sabe del vigía
  "$launchctl" print "$dominio/$etiqueta" 2>/dev/null |
    grep -E '^[[:space:]]*(state|path|runs|last exit code|run interval) =' | sed 's/^[[:space:]]*/    /'
}

comprobar() {   # tras cargarlo: espera hasta 20 s a que el vigía termine su primera revisión y revisa el resultado
  _t=0
  while :; do
    resumen=$("$launchctl" print "$dominio/$etiqueta" 2>&1) || { echo "  FALLÓ: launchctl print $dominio/$etiqueta no lo encuentra"; return 1; }
    ultimo=$(printf '%s\n' "$resumen" | sed -n 's/^[[:space:]]*last exit code = //p' | head -n 1)
    [ "$ultimo" = "(never exited)" ] || break
    [ "$_t" -lt 20 ] || break
    sleep 1
    _t=$((_t + 1))
  done
  printf '%s\n' "$resumen" | grep -E '^[[:space:]]*(state|path|runs|last exit code|run interval) =' | sed 's/^[[:space:]]*/    /'
  printf '%s\n' "$resumen" | grep -q "path = $plist_destino" || { echo "  FALLÓ: launchd lo cargó desde otra ruta (se esperaba $plist_destino)"; return 1; }
  printf '%s\n' "$resumen" | grep -q 'run interval = 600 seconds' || { echo "  FALLÓ: no veo 'run interval = 600 seconds'"; return 1; }
  case $ultimo in
    0) ok "primera revisión terminada con éxito (last exit code = 0)" ;;
    '') aviso "launchctl print no trae 'last exit code'; revisa a mano: launchctl print $dominio/$etiqueta" ;;
    "(never exited)") aviso "la primera revisión sigue en curso (a veces espera a que MTMR cierre o abra); revisa en un minuto: launchctl print $dominio/$etiqueta" ;;
    *) echo "  FALLÓ: la primera revisión salió con código $ultimo (1 = una acción falló, 3 = entorno sospechoso). Mira $log_vigia"; return 1 ;;
  esac
  if [ -s "$log_vigia" ]; then echo "  última línea del log: $(tail -n 1 "$log_vigia")"; fi
}

echo "MTMR siempre en la Touch Bar: instalar el vigía (modo: $modo)"
echo
echo "== Qué hay ahora =="
if [ ! -f "$plist_origen" ]; then
  bloqueo "falta $plist_origen"
elif ! plutil -lint "$plist_origen" >/dev/null 2>&1; then
  bloqueo "$plist_origen no pasa plutil -lint"
else
  etiqueta_plist=$(plutil -extract Label raw -o - "$plist_origen" 2>/dev/null)
  programa=$(plutil -extract ProgramArguments.1 raw -o - "$plist_origen" 2>/dev/null)
  if [ "$etiqueta_plist" != "$etiqueta" ]; then
    bloqueo "la etiqueta del plist es '$etiqueta_plist', se esperaba $etiqueta"
  elif [ "$programa" != "$vigia" ]; then
    bloqueo "el plist apunta a '$programa' y el vigía está en '$vigia'; las rutas del plist son absolutas, corrígelas antes de instalar"
  else
    ok "$plist_origen: plutil -lint bien, etiqueta $etiqueta, corre $programa"
  fi
fi
if [ ! -f "$vigia" ]; then
  bloqueo "falta $vigia"
elif ! sh -n "$vigia" 2>/dev/null; then
  bloqueo "$vigia no pasa sh -n"
else
  ok "$vigia: sh -n bien"
fi
if msg=$(revisar_app); then
  ok "$app: firma válida, Team ID $equipo, CDHash $cdhash (la copia auditada)"
else
  bloqueo "$app: $msg"
fi
if [ -e "$aqui/PAUSA" ]; then aviso "existe $aqui/PAUSA: el vigía no hará nada mientras exista"; fi
existia=0; igual=0
if [ -e "$plist_destino" ]; then
  existia=1
  if cmp -s "$plist_origen" "$plist_destino"; then
    echo "  ya está copiado y es idéntico: $plist_destino"; igual=1
  else
    echo "  ya hay otro $plist_destino (distinto); se reemplaza"
  fi
else
  echo "  no está: $plist_destino"
fi
if cargado; then
  esta_cargado=1; echo "  el vigía ya está cargado en launchd ($dominio/$etiqueta)"
else
  esta_cargado=0; echo "  el vigía no está cargado en launchd ($dominio/$etiqueta)"
fi
pid=$(pid_mtmr)
if [ -n "$pid" ]; then
  echo "  MTMR está corriendo (pid $pid); el vigía no la toca mientras su memoria esté bajo el umbral"
else
  echo "  MTMR no está corriendo: al cargarse, el vigía la abre con open -a"
fi
if [ "$bloqueos" -gt 0 ]; then
  echo
  echo "No hago nada: arregla los $bloqueos bloqueo(s) de arriba."
  exit 1
fi

echo
echo "== Pasos =="
if [ "$igual" = 1 ] && [ "$esta_cargado" = 1 ]; then
  echo "(ya está instalado y cargado: no hay nada que hacer)"
  mostrar_estado
  exit 0
fi
echo "1. Copiar el plist a ~/Library/LaunchAgents con permisos 644 (launchd rechaza plists que otros pueden escribir)"
haz mkdir -p "$carpeta_agentes"
haz cp "$plist_origen" "$plist_destino"
haz chmod 644 "$plist_destino"
echo "2. Descargar la versión anterior, si estaba cargada"
if [ "$esta_cargado" = 1 ]; then haz "$launchctl" bootout "$dominio/$etiqueta"; else echo "  (no estaba cargada)"; fi
echo "3. Cargarlo en launchd"
if [ "$modo" = aplicar ]; then
  if "$launchctl" bootstrap "$dominio" "$plist_destino"; then
    echo "  hecho: $launchctl bootstrap $dominio $plist_destino"
  else
    echo "  FALLÓ: $launchctl bootstrap $dominio $plist_destino"
    echo "         si dice 'Input/output error', mira si está deshabilitado: launchctl print-disabled $dominio"
    if [ "$existia" = 0 ]; then rm -f "$plist_destino"; echo "  deshice la copia del plist: todo quedó como estaba"; fi
    exit 1
  fi
else
  echo "  haría: $launchctl bootstrap $dominio $plist_destino"
fi
echo "4. Comprobar con launchctl print"
if [ "$modo" = aplicar ]; then
  comprobar || exit 1
else
  echo "  haría: $launchctl print $dominio/$etiqueta   (debe decir path = $plist_destino y run interval = 600 seconds)"
  echo "         y esperaría hasta 20 s a que el vigía termine su primera revisión (last exit code = 0)"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo: el vigía quedó cargado. MTMR se queda en la Touch Bar y vuelve sola si se cierra (en 10 min como máximo)."
else
  echo "No cambié nada. Para hacerlo de verdad: sh \"$aqui/instalar-siempre.sh\" --aplicar"
fi
cat <<EOF
Pausarlo (por ejemplo para cerrar MTMR a propósito): crea el archivo $aqui/PAUSA
Quitarlo:  sh "$aqui/quitar-siempre.sh" --aplicar   (no cierra MTMR; solo deja de vigilarla)
EOF
