#!/bin/sh
# Pasa la Touch Bar a la v2: reemplaza el preset instalado de MTMR por items-v2.json (el que está junto a este script) y le pone candado a
# acciones.sh y sesion-claude.py de la raíz de v2/ (los que llaman los botones), con el mismo candado y el mismo formato de instalado.sha256 que
# usan instalar.sh y aplicar-color.sh.
# Parte de la v1 (el preset a color instalado hoy) o de una revisión anterior de la v2. No abre ni cierra MTMR.
# Este script puede estar en la raíz de v2/ (revisión 1.1) o en revisiones/rev-N/ (revisión 2 en adelante): acciones.sh, sesion-claude.py y
# respaldos/ son siempre los de la raíz, que es la carpeta que llama el preset con su ruta absoluta.
#
# Uso:  sh actualizar-a-v2.sh              enseña lo que haría, sin tocar nada
#       sh actualizar-a-v2.sh --aplicar    lo hace
#
# Antes de --aplicar: cierra MTMR (ícono en la barra de menús > Quit). MTMR vuelve a leer items.json cada vez que el archivo se escribe, y un
# guardado a medias lo tumba (ItemsParsing.swift:6); con MTMR cerrado no hay carrera. Después: open -a MTMR. Todo lo necesario va dicho al final.
# Para volver a la v1: sh regresar-a-v1.sh --aplicar
#
# Todas las rutas salen de $HOME: con un HOME falso (un ensayo) todo ocurre dentro de esa carpeta y no se toca nada real. En ese caso no se
# mira si MTMR está abierta ni si el vigía está cargado, porque lo que se cambia no es lo que MTMR lee.
#
# El estado para regresar (respaldos/ULTIMO-APLICADO.txt) se escribe justo después de guardar las copias y se completa, línea por línea, ANTES de
# cada candado; el reemplazo del preset se marca con 'cambiando=' antes de empezar y 'listo=' al terminar (así regresar sabe que un archivo raro es
# una copia cortada a la mitad). Si esto se detiene a la mitad, regresar-a-v1.sh puede deshacerlo. Una actualización de una revisión anterior de la
# v2 conserva las copias de la v1: regresar-a-v1.sh siempre regresa a la v1.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1

# Lo que se revisó. Si algo no coincide, el script se niega.
sha_v1=20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17     # items-color.json, el preset de la v1 que está instalado hoy
sha_items=2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b
sha_acciones=70b66bbcf1e927ab4ba2e1beee04e7f08f8c872f0faa38ca7d3f4c18ed8d10fa
sha_sesion=18148f807064e9e3abecc380ec51d10df5137086cbdd0eec4913dffc7003a197
anteriores="3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658"   # huellas de items-v2.json de revisiones anteriores que ya se hayan aplicado (de aquí se puede actualizar)

touchbar="$HOME/touchbar"
# La raíz de v2/: ahí viven acciones.sh y sesion-claude.py (los que llaman los botones del preset, con su ruta absoluta) y respaldos/ (el estado para
# regresar). Siempre es esta carpeta, aunque el script esté en revisiones/rev-N/: así el candado cae en los archivos que MTMR de verdad lanza y el
# estado que dejó una aplicación anterior (la 1.1, por ejemplo) es el mismo que lee regresar-a-v1.sh.
raiz="$touchbar/mtmr/color/v2"
nuevo="$aqui/items-v2.json"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$touchbar/instalador/instalado.sha256"
respaldos="$raiz/respaldos"
estado="$respaldos/ULTIMO-APLICADO.txt"
# los archivos que MTMR lanza con su permiso de Accesibilidad: llevan candado y huella, como los de scripts/
archivos_v2="$raiz/acciones.sh
$raiz/sesion-claude.py"
# lo que el preset llama y no cambia (la v2 sigue usando el guardián, el muñequito y Forzar de la v1)
dependencias="$touchbar/scripts/claude-barra.py
$touchbar/scripts/ram.py
$touchbar/mtmr/color/forzar.sh
$touchbar/mtmr/color/brillo.py"

uso="Uso: sh actualizar-a-v2.sh [--aplicar]"
modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "$uso"; exit 2; }; modo=aplicar ;;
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

# Apunta una línea en el estado para regresar. Se llama ANTES de poner el candado o de reemplazar el archivo que describe: si lo que sigue
# falla, regresar-a-v1.sh ya sabe que existe (y lo que no llegó a ponerse lo deshace sin daño).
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

# ¿Es un HOME falso? El HOME de la cuenta es el que dice el directorio de usuarios del sistema, no la variable de entorno.
home_cuenta=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory 2>/dev/null | awk '{print $2}')
ensayo=no
if [ -n "$home_cuenta" ] && [ "$HOME" != "$home_cuenta" ]; then ensayo=si; fi

echo "Barra v2 de MTMR (modo: $modo)"
[ "$ensayo" = si ] && echo "ENSAYO: HOME falso ($HOME): no se toca nada real y no se mira MTMR ni el vigía."
echo
echo "== Comprobaciones (no cambian nada) =="

verifica() {   # $1 = archivo, $2 = huella esperada
  if [ ! -f "$1" ]; then bloqueo "no existe $1"; return; fi
  h=$(huella "$1")
  if [ "$h" = "$2" ]; then ok "huella igual a la revisada: ${1##*/} ($h)"
  else bloqueo "${1##*/} no es el archivo que se revisó (huella $h, se esperaba $2)"; fi
}
verifica "$nuevo" "$sha_items"
verifica "$raiz/acciones.sh" "$sha_acciones"
verifica "$raiz/sesion-claude.py" "$sha_sesion"
case "$aqui" in
  "$raiz"|"$raiz"/revisiones/*) ;;
  *) aviso "este script no está en $raiz ni en su carpeta revisiones/: igual se usan, y se les pone candado, los acciones.sh y sesion-claude.py de esa raíz, que son los que llama el preset" ;;
esac

while IFS= read -r d; do
  [ -n "$d" ] || continue
  if [ -f "$d" ]; then ok "existe ${d##*/} (lo usa el preset)"; else bloqueo "falta $d, que el preset llama"; fi
done <<EOF
$dependencias
EOF

if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ ! -f "$items" ]; then bloqueo "no hay preset instalado en $items: instala MTMR primero (instalar.sh)"; fi
if [ ! -f "$manifiesto" ]; then bloqueo "no está $manifiesto: MTMR no se instaló con instalar.sh"; fi
if [ "$ensayo" = no ]; then
  if pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; then bloqueo "MTMR está corriendo; ciérralo antes (ícono en la barra de menús > Quit)"; else ok "MTMR no está corriendo"; fi
  # El vigía 'siempre' (instalador/siempre) reabre MTMR cuando se cierra; con el archivo PAUSA no hace nada.
  if launchctl print "gui/$(id -u)/local.vigia-mtmr" >/dev/null 2>&1 && [ ! -e "$touchbar/instalador/siempre/PAUSA" ]; then
    aviso "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA: puede volver a abrir MTMR mientras trabajas. Antes: touch \"$touchbar/instalador/siempre/PAUSA\"; al terminar: rm ese archivo"
  fi
fi

# ¿De dónde se parte? De la v1, de una revisión anterior de la v2, o ya está puesta la de ahora.
inicio=
ya_puesto=no
if [ -f "$items" ]; then
  h_inst=$(huella "$items")
  if [ "$h_inst" = "$sha_items" ]; then ya_puesto=si; inicio=actual; aviso "el preset instalado ya es el de esta revisión de la v2"
  elif [ "$h_inst" = "$sha_v1" ]; then inicio=v1; ok "el preset instalado es el de la v1 (el que se respalda y al que regresar-a-v1.sh vuelve)"
  else
    for a in $anteriores; do
      if [ "$h_inst" = "$a" ]; then inicio=anterior; ok "el preset instalado es una revisión anterior de la v2 ($h_inst): se actualiza; las copias de la v1 se conservan"; fi
    done
    [ -n "$inicio" ] || bloqueo "el items.json instalado no es el de la v1 ni una revisión de la v2 (huella $h_inst): no lo piso"
  fi
  if [ -f "$manifiesto" ]; then
    h_reg=$(sed -n "s|^\([0-9a-f]*\)  $items\$|\1|p" "$manifiesto" | head -n 1)
    if [ -n "$h_reg" ] && [ "$h_reg" != "$h_inst" ]; then aviso "el items.json instalado no coincide con el que registró instalar.sh (instalado $h_inst, registrado $h_reg)"; fi
  fi
fi
# Una aplicación que se cortó (o que ya se aplicó) deja su estado en respaldos/. Desde la v1 no se empieza otra encima: primero hay que regresar.
if [ "$inicio" = v1 ] && [ -f "$estado" ]; then
  bloqueo "hay una aplicación anterior que no se regresó ($estado): corre regresar-a-v1.sh --aplicar primero (si no, la copia 'de antes' de esta vez sería la de un preset a medio poner)"
fi
if [ "$inicio" = anterior ] && [ ! -f "$estado" ]; then
  bloqueo "el preset instalado es de una revisión anterior de la v2 pero no hay $estado: sin él no sé a qué copia de la v1 regresar"
fi
# Los archivos de la v2 con candado tienen que ser los revisados: con candado no se pueden reemplazar.
while IFS= read -r f; do
  [ -n "$f" ] || continue
  if tiene_candado "$f"; then ok "ya tiene candado: ${f##*/}"; fi
done <<EOF
$archivos_v2
EOF

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se aplica."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi
if [ "$ya_puesto" = si ] && [ "$modo" = aplicar ]; then echo "No hay nada que hacer."; exit 0; fi

# El nuevo manifiesto: items.json primero, luego lo que ya tenía (con su huella al día, avisando si algo cambió) y los archivos de la v2.
manifiesto_nuevo() {
  printf '%s  %s\n' "$sha_items" "$items"
  vistos=
  if [ -f "$manifiesto" ]; then
    while IFS= read -r linea; do
      [ -n "$linea" ] || continue
      f=${linea#*  }
      [ "$f" != "$items" ] || continue
      [ -f "$f" ] || { echo "aviso|ya no existe $f: no entra al manifiesto nuevo" >&2; continue; }
      actual=$(huella "$f")
      [ "$actual" = "${linea%%  *}" ] || echo "aviso|$f cambió desde que se registró (¿otro ayudante?): el manifiesto nuevo trae su huella actual" >&2
      printf '%s  %s\n' "$actual" "$f"
      vistos="$vistos$f
"
    done < "$manifiesto"
  fi
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "$vistos" in *"$f"*) continue ;; esac
    printf '%s  %s\n' "$(huella "$f")" "$f"
  done <<EOF
$archivos_v2
EOF
}

ts=$(date +%Y%m%d-%H%M%S)
echo
echo "== Pasos =="
if [ "$inicio" = anterior ]; then
  echo "1. Es una actualización: las copias de la v1 ya están en respaldos/; se apunta la actualización en el estado"
  anotar_estado "actualizacion=$ts desde=${h_inst:-?}"
else
  echo "1. Guardar copia del preset instalado y del manifiesto (para regresar con regresar-a-v1.sh), y apuntar el estado"
  haz mkdir -p "$respaldos"
  haz cp "$items" "$respaldos/items-antes-v2-$ts.json"
  haz cp "$manifiesto" "$respaldos/instalado-antes-v2-$ts.sha256"
  if [ "$modo" = aplicar ]; then
    copia_fiel "$items" "$respaldos/items-antes-v2-$ts.json"
    copia_fiel "$manifiesto" "$respaldos/instalado-antes-v2-$ts.sha256"
    echo "  ok: las copias quedaron idénticas a sus originales"
    {
      echo "fecha=$ts"
      echo "items_respaldo=$respaldos/items-antes-v2-$ts.json"
      echo "manifiesto_respaldo=$respaldos/instalado-antes-v2-$ts.sha256"
    } > "$estado" || { echo "  FALLÓ: no pude escribir $estado"; exit 1; }
    echo "  hecho: $estado (lo lee regresar-a-v1.sh; desde aquí regresar puede deshacer aunque lo que sigue falle a la mitad)"
  else
    echo "  escribiría $estado con fecha, items_respaldo y manifiesto_respaldo; después le sumaría una línea por cada candado"
  fi
fi

echo "2. Quitar el candado del preset instalado, poner el de la v2, y volver a ponerle solo lectura y candado"
anotar_estado "cambiando=items"
if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
haz chmod u+w "$items"
haz cp "$nuevo" "$items"
haz chmod 444 "$items"
haz chflags uchg "$items"
if [ "$modo" = aplicar ]; then
  h=$(huella "$items")
  [ "$h" = "$sha_items" ] || { echo "  FALLÓ: el items.json instalado tiene huella $h y debía ser $sha_items; regresa con regresar-a-v1.sh"; exit 1; }
  echo "  ok: huella del preset instalado igual a la revisada"
fi
anotar_estado "listo=items"

echo "3. Candado a los archivos que MTMR lanza (acciones.sh y sesion-claude.py de la v2); cada uno se apunta en el estado antes de bloquearlo"
while IFS= read -r f; do
  [ -n "$f" ] || continue
  if tiene_candado "$f"; then echo "  ya tenía candado: $f"; continue; fi
  anotar_estado "bloqueado=$f"
  haz chmod a-w "$f"
  haz chflags uchg "$f"
done <<EOF
$archivos_v2
EOF

echo "4. Guardar las huellas en instalado.sha256 (mismo formato y mismo candado que usa instalar.sh)"
if [ "$modo" = aplicar ]; then
  avisos="${TMPDIR:-/tmp}/actualizar-v2.$$.avisos"
  contenido=$(manifiesto_nuevo 2>"$avisos")
  while IFS='|' read -r tipo texto; do [ "$tipo" = aviso ] && aviso "$texto"; done < "$avisos"
  rm -f "$avisos"
  [ -n "$contenido" ] || { echo "  FALLÓ: el manifiesto nuevo salió vacío; no lo escribo"; exit 1; }
  if tiene_candado "$manifiesto"; then chflags nouchg "$manifiesto" || { echo "  FALLÓ: no pude quitar el candado de $manifiesto"; exit 1; }; fi
  chmod u+w "$manifiesto" 2>/dev/null
  printf '%s\n' "$contenido" > "$manifiesto" || { echo "  FALLÓ: no pude escribir $manifiesto"; exit 1; }
  { chmod 444 "$manifiesto" && chflags uchg "$manifiesto"; } || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado), con $(printf '%s\n' "$contenido" | wc -l | tr -d ' ') huellas"
  if resultado=$(cd / && shasum -a 256 -c "$manifiesto" 2>&1); then
    ok "shasum -c instalado.sha256: $(printf '%s\n' "$resultado" | grep -c ': OK$') archivos en OK, ninguno distinto"
  else
    printf '%s\n' "$resultado" | grep -v ': OK$' | sed 's/^/    /'
    echo "  FALLÓ: shasum -c $manifiesto no da OK en todas las líneas; regresa con regresar-a-v1.sh"; exit 1
  fi
else
  echo "  escribiría en $manifiesto:"
  manifiesto_nuevo 2>&1 | while IFS= read -r l; do
    case "$l" in aviso\|*) echo "  aviso: ${l#aviso|}" ;; *) echo "      $l" ;; esac
  done
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. El preset de la v2 quedó instalado y NO abrí MTMR."
else
  echo "No cambié nada. Para hacerlo de verdad: cierra MTMR y corre  sh \"$aqui/actualizar-a-v2.sh\" --aplicar"
fi
cat <<EOF
Ábrelo con  open -a MTMR  (o desde el Finder o Spotlight).
Antes de probar los botones nuevos, en Configuración del Sistema > Privacidad y seguridad:
  - Automatización: acepta Terminal y System Events (los botones /clear y Cierre leen la pestaña de Terminal y escriben con System Events) y Spotify.
  - Accesibilidad: MTMR ya la tiene si la barra a color funciona (los botones /clear y Cierre escriben con teclas).
Los botones /clear y Cierre solo escriben en la pestaña de Terminal que esté al frente y solo si es una sesión de Claude.
Para volver a la v1: sh "$aqui/regresar-a-v1.sh" --aplicar
Con el vigía instalado, para salir de MTMR del todo: crea PAUSA, sh "$touchbar/instalador/siempre/quitar-siempre.sh" --aplicar, Quit, y luego regresar-a-v1.sh o desinstalar.sh.
EOF
[ "$bloqueos" -eq 0 ] || exit 1
