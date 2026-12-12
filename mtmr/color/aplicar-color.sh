#!/bin/sh
# Pone la barra a color: reemplaza el preset instalado de MTMR por items-color.json y el guardián de memoria instalado
# (scripts/ram.py) por el nuevo, con la acción 'liberar' (en este repo scripts/ram.py ya es el nuevo: se revisa su huella y no se
# copia nada), con el mismo candado y el mismo formato
# de instalado.sha256 que usa instalar.sh. No abre ni cierra MTMR.
#
# Uso:  sh aplicar-color.sh                           enseña lo que haría, sin tocar nada
#       sh aplicar-color.sh --aplicar                 lo hace
#       sh aplicar-color.sh --aplicar --sin-gestos    además apaga los gestos de volumen (2 dedos) y brillo (3 dedos)
#
# Antes de --aplicar: cierra MTMR (ícono en la barra de menús > Quit). MTMR vuelve a leer items.json cada vez que el archivo se
# escribe, y un guardado a medias lo tumba (ItemsParsing.swift:6); con MTMR cerrado no hay carrera. Después: open -a MTMR.
# Para volver al preset y al ram.py anteriores: sh regresar-color.sh --aplicar
#
# El estado para regresar (respaldos/ULTIMO-APLICADO.txt) se escribe justo después de guardar las copias y se completa, línea por
# línea, ANTES de cada candado y de cada cambio de gestos; el reemplazo del preset y el del ram.py se marcan con 'cambiando=' antes de
# empezar y 'listo=' al terminar (así regresar sabe que un archivo raro es una copia cortada a la mitad). Si esto se detiene a la
# mitad, regresar-color.sh puede deshacerlo. Mientras haya una aplicación sin regresar, este script se niega a empezar otra.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1

# Lo que se revisó. Si algo no coincide, el script se niega.
sha_items=20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17
sha_acciones=6f8d159ebb10ab269fc06023c8022897e418a820361ed81ba73567c6cd27d32d
sha_forzar=31e91542987c93eae933fdbc72ba129f1d84c4e16676fe063f7eab5b89c01c4c
sha_brillo=3fb1ace31d2b9a874abb04d1da9dca0858b87b52e65b6bcefc523e7dea78daf4
sha_ram=ea3601a928c199b6fad79ac6a58905edbd57fdd7ba4378dbe05bbdf7d2c7b9ad

id_app=Toxblh.MTMR
clave_gestos=com.toxblh.mtmr.settings.multitouchGestures
touchbar="$HOME/touchbar"
nuevo="$aqui/items-color.json"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
respaldos="$aqui/respaldos"
estado="$respaldos/ULTIMO-APLICADO.txt"
ram_nuevo="$touchbar/scripts/ram.py"              # el guardián con 'liberar' (en este repo, el mismo archivo): se revisa con sha_ram
ram_instalado="$touchbar/scripts/ram.py"          # el que MTMR lanza: con candado, se reemplaza por el nuevo
# archivos nuevos que MTMR lanza con su permiso de Accesibilidad: llevan candado y huella, como los de scripts/
nuevos="$aqui/acciones.sh
$aqui/forzar.sh
$aqui/brillo.py"
# los que ya usaba el preset anterior y siguen en uso
dependencias="$touchbar/scripts/claude-barra.py
$ram_instalado"

uso="Uso: sh aplicar-color.sh [--aplicar [--sin-gestos]]"
modo=simular
gestos=no
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar)
    modo=aplicar
    case "${2:-}" in
      '') [ $# -eq 1 ] || { echo "$uso"; exit 2; } ;;
      --sin-gestos) [ $# -eq 2 ] || { echo "$uso"; exit 2; }; gestos=si ;;
      *) echo "$uso"; exit 2 ;;
    esac ;;
  *) echo "$uso"; exit 2 ;;
esac

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }
huella() { shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

# Apunta una línea en el estado para regresar. Se llama ANTES de poner el candado o cambiar el ajuste que describe: si lo que sigue
# falla, regresar-color.sh ya sabe que existe (y lo que no llegó a ponerse lo deshace sin daño).
anotar_estado() {
  if [ "$modo" = aplicar ]; then
    echo "$1" >> "$estado" || { echo "  FALLÓ: no pude escribir en $estado"; exit 1; }
  else
    echo "  anotaría en $estado: $1"
  fi
}

# Comprueba que una copia de respaldo quedó idéntica a su original (si no, se detiene antes de tocar nada).
copia_fiel() {   # $1 = original, $2 = copia
  h=$(huella "$2")
  [ -n "$h" ] && [ "$h" = "$(huella "$1")" ] || { echo "  FALLÓ: la copia ${2##*/} no quedó idéntica a $1; no cambio nada"; exit 1; }
}

echo "Barra a color de MTMR (modo: $modo)"
echo
echo "== Comprobaciones (no cambian nada) =="

verifica() {   # $1 = archivo, $2 = huella esperada
  if [ ! -f "$1" ]; then bloqueo "no existe $1"; return; fi
  h=$(huella "$1")
  if [ "$h" = "$2" ]; then ok "huella igual a la revisada: ${1##*/} ($h)"
  else bloqueo "${1##*/} no es el archivo que se revisó (huella $h, se esperaba $2)"; fi
}
verifica "$nuevo" "$sha_items"
verifica "$aqui/acciones.sh" "$sha_acciones"
verifica "$aqui/forzar.sh" "$sha_forzar"
verifica "$aqui/brillo.py" "$sha_brillo"
verifica "$ram_nuevo" "$sha_ram"

while IFS= read -r d; do
  [ -n "$d" ] || continue
  if [ -f "$d" ]; then ok "existe ${d##*/} (lo usa el preset)"; else bloqueo "falta $d, que el preset llama"; fi
done <<EOF
$dependencias
EOF

if grep -q liberar "$ram_nuevo" 2>/dev/null; then ok "el ram.py nuevo trae la acción 'liberar' (el toque del guardián)"
else bloqueo "el ram.py nuevo no trae la acción 'liberar' (el toque del guardián la necesita)"; fi

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then bloqueo "no hay preset instalado en $items: instala MTMR primero (instalar.sh)"; fi
if [ ! -f "$manifiesto" ]; then bloqueo "no está $manifiesto: MTMR no se instaló con instalar.sh"; fi
if pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo"; fi

# El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
if launchctl print "gui/$(id -u)/local.vigia-mtmr" >/dev/null 2>&1 && [ ! -e "$touchbar/instalador/siempre/PAUSA" ]; then
  aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$touchbar/instalador/siempre/PAUSA\"; al terminar: rm ese archivo"
fi

# Qué falta por poner: el preset y el ram.py. Si solo uno de los dos está puesto, es una aplicación a medias de otra versión.
items_puesto=no
if [ -f "$items" ]; then
  h_inst=$(huella "$items")
  if [ "$h_inst" = "$sha_items" ]; then items_puesto=si; aviso "el preset instalado ya es el de color"; fi
  if [ -f "$manifiesto" ]; then
    h_reg=$(sed -n "s|^\([0-9a-f]*\)  $items\$|\1|p" "$manifiesto" | head -n 1)
    if [ -n "$h_reg" ] && [ "$h_reg" != "$h_inst" ]; then aviso "el items.json instalado no coincide con el que registró instalar.sh (instalado $h_inst, registrado $h_reg)"; fi
  fi
fi
ram_puesto=no
if [ -f "$ram_instalado" ] && [ "$(huella "$ram_instalado")" = "$sha_ram" ]; then ram_puesto=si; aviso "el ram.py instalado ya es el nuevo"; fi
if [ "$items_puesto" = si ] && [ "$ram_puesto" = no ]; then
  bloqueo "el preset de color ya está puesto pero el ram.py instalado no es el nuevo: una aplicación a medias. Corre regresar-color.sh --aplicar y vuelve a empezar (si no, la copia del preset 'de antes' sería la de color)"
fi
ya_puesto=no
if [ "$items_puesto" = si ] && [ "$ram_puesto" = si ]; then ya_puesto=si; fi
# Una aplicación que se cortó (o que ya se aplicó) deja su estado en respaldos/. Empezar otra encima haría que la copia 'de antes' fuera
# la de un preset a medio poner: primero hay que regresar (regresar-color.sh archiva el estado y entonces esto vuelve a poder correr).
if [ -f "$estado" ] && [ "$ya_puesto" = no ]; then
  bloqueo "hay una aplicación anterior que no se regresó ($estado): corre regresar-color.sh --aplicar primero (si no, la copia 'de antes' de esta vez sería la de un preset a medio poner)"
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se aplica."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi
if [ "$ya_puesto" = si ] && [ "$modo" = aplicar ]; then echo "No hay nada que hacer."; exit 0; fi

# El nuevo manifiesto: items.json primero, luego lo que ya tenía (con su huella al día, avisando si algo cambió; el ram.py, con la
# huella fijada del nuevo) y los archivos nuevos.
manifiesto_nuevo() {
  printf '%s  %s\n' "$sha_items" "$items"
  vistos=
  if [ -f "$manifiesto" ]; then
    while IFS= read -r linea; do
      f=${linea#*  }
      [ "$f" != "$items" ] || continue
      [ -f "$f" ] || { echo "aviso|ya no existe $f: no entra al manifiesto nuevo" >&2; continue; }
      if [ "$f" = "$ram_instalado" ]; then
        printf '%s  %s\n' "$sha_ram" "$f"          # el ram.py nuevo (con --aplicar ya está puesto y revisado)
      else
        actual=$(huella "$f")
        [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f cambió desde instalar.sh (¿otro ayudante?): el manifiesto nuevo trae su huella actual" >&2
        printf '%s  %s\n' "$actual" "$f"
      fi
      vistos="$vistos$f
"
    done < "$manifiesto"
  fi
  case "$vistos" in *"$ram_instalado"*) ;; *) printf '%s  %s\n' "$sha_ram" "$ram_instalado" ;; esac
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "$vistos" in *"$f"*) continue ;; esac
    printf '%s  %s\n' "$(huella "$f")" "$f"
  done <<EOF
$nuevos
EOF
}

ts=$(date +%Y%m%d-%H%M%S)
echo
echo "== Pasos =="
echo "1. Guardar copia del preset instalado, del manifiesto y del ram.py instalado (para regresar con regresar-color.sh), y apuntar el estado"
haz mkdir -p "$respaldos"
haz cp "$items" "$respaldos/items-antes-color-$ts.json"
haz cp "$manifiesto" "$respaldos/instalado-antes-color-$ts.sha256"
if [ "$ram_puesto" = no ]; then
  haz cp "$ram_instalado" "$respaldos/ram-antes-color-$ts.py"
else
  echo "  (el ram.py instalado ya es el nuevo: no hay copia que guardar)"
fi
if [ "$modo" = aplicar ]; then
  copia_fiel "$items" "$respaldos/items-antes-color-$ts.json"
  copia_fiel "$manifiesto" "$respaldos/instalado-antes-color-$ts.sha256"
  [ "$ram_puesto" = si ] || copia_fiel "$ram_instalado" "$respaldos/ram-antes-color-$ts.py"
  echo "  ok: las copias quedaron idénticas a sus originales"
  {
    echo "fecha=$ts"
    echo "items_respaldo=$respaldos/items-antes-color-$ts.json"
    echo "manifiesto_respaldo=$respaldos/instalado-antes-color-$ts.sha256"
    [ "$ram_puesto" = si ] || echo "ram_respaldo=$respaldos/ram-antes-color-$ts.py"
  } > "$estado" || { echo "  FALLÓ: no pude escribir $estado"; exit 1; }
  echo "  hecho: $estado (lo lee regresar-color.sh; desde aquí regresar puede deshacer aunque lo que sigue falle a la mitad)"
else
  echo "  escribiría $estado con fecha, items_respaldo, manifiesto_respaldo y ram_respaldo; después le sumaría una línea por cada candado y por los gestos"
fi

echo "2. Quitar el candado del preset instalado, poner el de color, y volver a ponerle solo lectura y candado"
anotar_estado "cambiando=items"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz chmod u+w "$items"
haz cp "$nuevo" "$items"
haz chmod 444 "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ]; then
  h=$(huella "$items")
  [ "$h" = "$sha_items" ] || { echo "  FALLÓ: el items.json instalado tiene huella $h y debía ser $sha_items; regresa con regresar-color.sh"; exit 1; }
  echo "  ok: huella del preset instalado igual a la revisada"
fi
anotar_estado "listo=items"

echo "3. Reemplazar el ram.py instalado por el nuevo: quitar el candado, copiar, solo lectura y candado"
if [ "$ram_puesto" = si ]; then
  echo "  (ya es el nuevo: no se toca)"
else
  anotar_estado "cambiando=ram"
  if tiene_candado "$ram_instalado"; then haz chflags nouchg "$ram_instalado"; fi
  haz chmod u+w "$ram_instalado"
  haz cp "$ram_nuevo" "$ram_instalado"
  haz chmod 444 "$ram_instalado"
  haz chflags uchg "$ram_instalado"
  if [ "$modo" = aplicar ]; then
    h=$(huella "$ram_instalado")
    [ "$h" = "$sha_ram" ] || { echo "  FALLÓ: el ram.py instalado tiene huella $h y debía ser $sha_ram; regresa con regresar-color.sh"; exit 1; }
    echo "  ok: huella del ram.py instalado igual a la revisada"
  fi
  anotar_estado "listo=ram"
fi

echo "4. Candado a los archivos nuevos que MTMR lanza (acciones.sh, forzar.sh, brillo.py); cada uno se apunta en el estado antes de bloquearlo"
while IFS= read -r f; do
  [ -n "$f" ] || continue
  if tiene_candado "$f"; then echo "  ya tenía candado: $f"; continue; fi
  anotar_estado "bloqueado=$f"
  haz chmod a-w "$f"
  haz chflags uchg "$f"
done <<EOF
$nuevos
EOF

echo "5. Guardar las huellas en instalado.sha256 (mismo formato y mismo candado que usa instalar.sh; el ram.py con la huella del nuevo)"
if [ "$modo" = aplicar ]; then
  contenido=$(manifiesto_nuevo 2>"${TMPDIR:-/tmp}/aplicar-color.$$.avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "${TMPDIR:-/tmp}/aplicar-color.$$.avisos"
  rm -f "${TMPDIR:-/tmp}/aplicar-color.$$.avisos"
  if tiene_candado "$manifiesto"; then chflags nouchg "$manifiesto" || { echo "  FALLÓ: no pude quitar el candado de $manifiesto"; exit 1; }; fi
  chmod u+w "$manifiesto" 2>/dev/null
  printf '%s\n' "$contenido" > "$manifiesto" || { echo "  FALLÓ: no pude escribir $manifiesto"; exit 1; }
  { chmod 444 "$manifiesto" && chflags uchg "$manifiesto"; } || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado), con $(printf '%s\n' "$contenido" | wc -l | tr -d ' ') huellas"
  if (cd / && shasum -a 256 -c "$manifiesto" >/dev/null 2>&1); then ok "shasum -c instalado.sha256: todas las huellas coinciden"
  else echo "  FALLÓ: shasum -c $manifiesto no da OK en todas; regresa con regresar-color.sh"; exit 1; fi
else
  echo "  escribiría en $manifiesto:"
  manifiesto_nuevo 2>&1 | while IFS= read -r l; do
    case "$l" in aviso\|*) echo "  aviso: ${l#aviso|}" ;; *) echo "      $l" ;; esac
  done
fi

echo "6. Gestos de MTMR (volumen con 2 dedos, brillo con 3 dedos sobre la barra principal)"
if [ "$gestos" = si ]; then
  antes=$(defaults read "$id_app" "$clave_gestos" 2>/dev/null) || antes=ausente
  anotar_estado "gestos_antes=$antes"
  haz defaults write "$id_app" "$clave_gestos" -bool false
else
  echo "  (no se tocan; con --sin-gestos se apagan: ningún gesto saca de la barra, pero esos dos cambian el volumen y el brillo)"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. El preset a color quedó instalado, el ram.py nuevo (con 'liberar') quedó en scripts/ y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: cierra MTMR y corre  sh \"$aqui/aplicar-color.sh\" --aplicar"
fi
cat <<EOF
Ábrelo con  open -a MTMR  (o desde el Finder o Spotlight).
Antes de probar los botones, en Configuración del Sistema > Privacidad y seguridad:
  - Accesibilidad: activa MTMR (esc, teclado del Mac, capturas, bloquear, emoji y escritorio mandan teclas). Sin ese permiso
    esos botones no hacen nada; la barra te lo avisa con una notificación. Si la Esc no responde, cierra y vuelve a abrir MTMR.
  - Automatización: acepta System Events, Spotify y Terminal cuando macOS pregunte (modo oscuro, música y saltar de sesión).
  - Notificaciones: permite las del Editor de Scripts; los avisos de la barra salen por ahí.
Brillo, volumen, Wi-Fi, 'No te duermas', pantalla, Mission Control, Launchpad, protector, Forzar y la carpeta de capturas no piden permisos.
Para volver al preset y al ram.py anteriores: sh "$aqui/regresar-color.sh" --aplicar
Con el vigía instalado, para salir de MTMR del todo: crea PAUSA, sh "$touchbar/instalador/siempre/quitar-siempre.sh" --aplicar, Quit, y luego regresar-color.sh o desinstalar.sh.
EOF
[ "$bloqueos" -eq 0 ] || exit 1
