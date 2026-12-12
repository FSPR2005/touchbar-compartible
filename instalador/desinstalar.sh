#!/bin/sh
# Desinstala MTMR por completo y quita los candados que puso instalar.sh.
#
# Uso:  sh desinstalar.sh            enseña lo que haría, sin tocar nada
#       sh desinstalar.sh --aplicar  lo hace
#
# Si el vigía de MTMR (siempre/, local.vigia-mtmr) está instalado, lo primero que hace es quitarlo con
# siempre/quitar-siempre.sh --aplicar: con el vigía puesto, un Quit solo dura hasta 10 minutos y podría reabrir MTMR entre el
# cierre y el borrado de la app (council 3, CA-4). Sin --aplicar solo anuncia ese paso.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
id_app=Toxblh.MTMR
app=/Applications/MTMR.app
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
plist="$HOME/Library/Preferences/$id_app.plist"
manifiesto="$aqui/instalado.sha256"
respaldos="$aqui/respaldos"
respaldo_original="$HOME/touchbar/respaldo-original-2026-10-23"
etiqueta_vigia=local.vigia-mtmr
plist_vigia="$HOME/Library/LaunchAgents/$etiqueta_vigia.plist"
quitar_vigia="$aqui/siempre/quitar-siempre.sh"
# Lo que macOS crea a nombre de la app (solo se borra si existe)
restos="$HOME/Library/Caches/$id_app
$HOME/Library/HTTPStorages/$id_app
$HOME/Library/HTTPStorages/$id_app.binarycookies
$HOME/Library/Saved Application State/$id_app.savedState"

modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "Uso: sh desinstalar.sh [--aplicar]"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "Uso: sh desinstalar.sh [--aplicar]"; exit 2; }; modo=aplicar ;;
  *) echo "Uso: sh desinstalar.sh [--aplicar]"; exit 2 ;;
esac

tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }
corre() { pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; }
vigia_instalado() { launchctl print "gui/$(id -u)/$etiqueta_vigia" >/dev/null 2>&1 || [ -e "$plist_vigia" ]; }
haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

echo "MTMR — desinstalación (modo: $modo)"
echo
echo "== Qué hay ahora =="
if [ -d "$app" ]; then
  id=$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist" 2>/dev/null)
  if [ "$id" != "$id_app" ]; then
    echo "  BLOQUEO: $app no es MTMR (identificador: ${id:-desconocido}); no toco nada"
    exit 1
  fi
  echo "  está: $app"
else
  echo "  no está: $app"
fi
if corre; then echo "  MTMR está corriendo"; else echo "  MTMR no está corriendo"; fi
if vigia_instalado; then
  hay_vigia=1
  echo "  el vigía de MTMR está instalado ($etiqueta_vigia): lo quito primero, para que no la reabra"
  if [ ! -f "$quitar_vigia" ]; then
    echo "  BLOQUEO: el vigía está instalado pero no encuentro $quitar_vigia; no toco nada."
    echo "           Quítalo a mano (launchctl bootout gui/$(id -u)/$etiqueta_vigia y borra $plist_vigia) y vuelve a correr esto."
    exit 1
  fi
else
  hay_vigia=0
  echo "  el vigía de MTMR no está instalado"
fi
if defaults read "$id_app" >/dev/null 2>&1; then echo "  hay preferencias: $id_app"; else echo "  no hay preferencias: $id_app"; fi
if [ -e "$dir_mtmr" ]; then echo "  está: $dir_mtmr"; else echo "  no está: $dir_mtmr"; fi
if [ -e "$items" ] && tiene_candado "$items"; then echo "  items.json tiene candado (uchg)"; fi
if [ -e "$manifiesto" ]; then
  echo "  está el manifiesto de instalar.sh: $manifiesto"
  while IFS= read -r linea; do
    f=${linea#*  }
    [ "$f" = "$items" ] || echo "    archivo con candado de instalar.sh: $f"
  done < "$manifiesto"
else
  echo "  no hay manifiesto de instalar.sh (no hay scripts con candado que quitar)"
fi
printf '%s\n' "$restos" | while IFS= read -r r; do
  if [ -e "$r" ]; then echo "  resto: $r"; fi
done
echo "  elemento de inicio: no se ve sin preguntarle a System Events; con --aplicar lo busco y lo quito"

echo
echo "== Pasos =="
echo "1. Quitar el vigía de MTMR si está instalado (antes de cerrarla: con el vigía, un Quit dura hasta 10 minutos y podría reabrirla)"
if [ "$hay_vigia" = 1 ]; then
  haz sh "$quitar_vigia" --aplicar
else
  echo "  (no está instalado)"
fi

echo "2. Cerrar MTMR si corre"
if corre; then
  haz pkill -TERM -U "$(id -u)" -x MTMR
  if [ "$modo" = aplicar ]; then
    n=0
    while corre && [ "$n" -lt 10 ]; do sleep 0.5; n=$((n + 1)); done
    if corre; then haz pkill -KILL -U "$(id -u)" -x MTMR; fi
  fi
else
  echo "  (no corre)"
fi

echo "3. Quitar su elemento de inicio (MTMR solo lo crea si eliges 'Start at login' en su menú)"
if [ "$modo" = aplicar ]; then
  if osascript -e 'tell application "System Events" to if exists login item "MTMR" then delete login item "MTMR"' >/dev/null 2>&1; then
    echo "  hecho: revisé los elementos de inicio (si MTMR estaba, lo quité)"
  else
    echo "  aviso: no pude revisarlos (quizá macOS negó el permiso de Automatización)."
    echo "         Revisa a mano: Configuración del Sistema > General > Ítems de inicio; si aparece MTMR, quítalo con '–'"
  fi
else
  echo "  haría: osascript -e 'tell application \"System Events\" to if exists login item \"MTMR\" then delete login item \"MTMR\"'"
  echo "         (la primera vez, macOS puede pedir permiso de Automatización para la Terminal)"
fi

echo "4. Quitar los candados que puso instalar.sh"
if [ -e "$manifiesto" ]; then
  while IFS= read -r linea; do
    f=${linea#*  }
    [ "$f" != "$items" ] || continue
    [ -e "$f" ] || { echo "  ya no existe: $f"; continue; }
    if tiene_candado "$f"; then haz chflags nouchg "$f"; fi
    haz chmod u+w "$f"     # el script queda tuyo y editable; no se borra
  done < "$manifiesto"
  if tiene_candado "$manifiesto"; then haz chflags nouchg "$manifiesto"; fi
  haz rm -f "$manifiesto"
fi
if [ -e "$items" ]; then
  haz mkdir -p "$respaldos"
  haz cp "$items" "$respaldos/items-desinstalado-$(date +%Y%m%d-%H%M%S).json"
  if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
fi
[ -e "$manifiesto" ] || [ -e "$items" ] || echo "  (no hay candados que quitar)"

echo "5. Borrar la app, sus preferencias y su carpeta"
if [ -d "$app" ]; then haz rm -rf "$app"; else echo "  (no hay app en /Applications)"; fi
if defaults read "$id_app" >/dev/null 2>&1; then haz defaults delete "$id_app"; fi
if [ -e "$plist" ]; then haz rm -f "$plist"; fi
if [ -e "$dir_mtmr" ]; then haz rm -rf "$dir_mtmr"; fi
printf '%s\n' "$restos" | while IFS= read -r r; do
  if [ -e "$r" ]; then haz rm -rf "$r"; fi
done || exit 1

echo "6. Quitarle sus permisos de privacidad (Accesibilidad y cualquier otro)"
if [ "$modo" = aplicar ]; then
  if tccutil reset All "$id_app" >/dev/null 2>&1; then
    echo "  hecho: tccutil reset All $id_app"
  else
    echo "  aviso: no pude; quítalo a mano en Configuración del Sistema > Privacidad y seguridad > Accesibilidad"
  fi
else
  echo "  haría: tccutil reset All $id_app"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo: MTMR quedó desinstalado."
else
  echo "No cambié nada. Para hacerlo de verdad: sh \"$aqui/desinstalar.sh\" --aplicar"
fi
if [ "$hay_vigia" = 1 ] && [ "$modo" = aplicar ]; then
  echo "El vigía de MTMR quedó quitado (se quitó antes de cerrarla). Si reinstalas MTMR y lo quieres otra vez: sh \"$aqui/siempre/instalar-siempre.sh\" --aplicar"
fi
cat <<EOF
La barra de Apple regresa sola en cuanto MTMR se cierra: MTMR solo pone su barra encima mientras corre
y no cambia los ajustes de la Touch Bar.
Si aun así algo se ve distinto, el respaldo de cómo estaba vive en $respaldo_original/
  enseña lo que haría:  sh "$respaldo_original/restaurar.sh"
  lo hace:              sh "$respaldo_original/restaurar.sh" --aplicar
EOF
