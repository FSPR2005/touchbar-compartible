#!/bin/sh
# Instala MTMR 0.27: la copia exacta que se auditó el 2026-10-23 (ver AUDITORIA.md).
#
# Uso:  sh instalar.sh                 enseña lo que haría, sin tocar nada
#       sh instalar.sh --aplicar       lo hace
#       sh instalar.sh --preset RUTA   simula con otro preset, para revisar un borrador (nunca instala)
#
# No abre MTMR. Ábrelo después desde el Finder o Spotlight, o con:  open -a MTMR
# Nunca ejecutes el binario directo ni con variables DYLD_* (AUDITORIA.md, sección 7).

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema
export PATH

aqui=$(cd "$(dirname "$0")" && pwd) || exit 1

# Lo que se auditó. Si algo no coincide, el script se niega.
dmg="$aqui/MTMR-0.27.dmg"
sha_dmg=cf0b1b8cb9d6758cd0b69d2c4c5f9f1a067416126a7daa76a8d94fea8189d608   # sha256 del cask de Homebrew
app="$aqui/MTMR.app"
equipo=D6D8BR2QNB                                   # Team ID de Anton Palgunov
cdhash=b57b008dfc6be32278adda7481cba7e75c63dbe6     # huella de la firma de esta copia
id_app=Toxblh.MTMR

destino=/Applications/MTMR.app
preset_aprobado="$HOME/touchbar/mtmr/items.json"
preset=$preset_aprobado
dir_scripts="$HOME/touchbar/scripts"
dir_mtmr="$HOME/Library/Application Support/MTMR"
items="$dir_mtmr/items.json"
manifiesto="$aqui/instalado.sha256"
respaldos="$aqui/respaldos"
# MTMR busca actualizaciones en cada arranque y pisa SUEnableAutomaticChecks (AppDelegate.swift, líneas 21-23).
# Sparkle 1.20 lee SUFeedURL de las preferencias antes que del Info.plist: se apunta a la propia Mac
# (127.0.0.1, puerto 9, donde nada escucha). La búsqueda falla sin salir de la Mac y sin avisos.
feed_apagado='https://127.0.0.1:9/actualizaciones-apagadas.xml'

uso="Uso: sh instalar.sh [--aplicar | --preset RUTA]"
modo=simular
case "${1:-}" in
  '') [ $# -eq 0 ] || { echo "$uso"; exit 2; } ;;
  --aplicar) [ $# -eq 1 ] || { echo "$uso"; exit 2; }; modo=aplicar ;;
  --preset) [ $# -eq 2 ] || { echo "$uso"; exit 2; }; preset=$2 ;;
  *) echo "$uso"; exit 2 ;;
esac

bloqueos=0
ok()      { echo "  ok: $*"; }
aviso()   { echo "  aviso: $*"; }
bloqueo() { echo "  BLOQUEO: $*"; bloqueos=$((bloqueos + 1)); }
tiene_candado() { ls -lOd "$1" 2>/dev/null | awk '{print $5}' | grep -q uchg; }

haz() {
  if [ "$modo" = aplicar ]; then
    "$@" || { echo "  FALLÓ: $*"; exit 1; }
    echo "  hecho: $*"
  else
    echo "  haría: $*"
  fi
}

revisar_app() {   # $1 = una MTMR.app. Si algo falla, lo dice y regresa 1.
  [ -d "$1" ] || { echo "no existe $1"; return 1; }
  codesign --verify --deep --strict "$1" 2>/dev/null || { echo "la firma no es válida (codesign --verify --deep --strict)"; return 1; }
  firma=$(codesign -dvvv "$1" 2>&1)
  f_equipo=$(printf '%s\n' "$firma" | sed -n 's/^TeamIdentifier=//p')
  f_id=$(printf '%s\n' "$firma" | sed -n 's/^Identifier=//p')
  f_cdhash=$(printf '%s\n' "$firma" | sed -n 's/^CDHash=//p')
  [ "$f_equipo" = "$equipo" ] || { echo "Team ID '$f_equipo', se esperaba $equipo"; return 1; }
  [ "$f_id" = "$id_app" ] || { echo "identificador '$f_id', se esperaba $id_app"; return 1; }
  [ "$f_cdhash" = "$cdhash" ] || { echo "CDHash '$f_cdhash', se esperaba $cdhash: no es la copia auditada"; return 1; }
}

escanear_preset() {   # Python aislado (-I): el código entra por stdin y las rutas como argumentos
  /usr/bin/python3 -I - "$1" "$dir_scripts" <<'PY'
import json, os, re, sys

ruta, dir_scripts = sys.argv[1], os.path.normpath(sys.argv[2])
casa = os.path.expanduser("~")
real_scripts = os.path.realpath(dir_scripts)

def bloqueo(msg):
    print("BLOQUEO|" + msg)
    sys.exit(0)

try:
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
except (OSError, UnicodeDecodeError) as e:
    bloqueo("no pude leer el preset: %s" % e)

# MTMR 0.27 quita los comentarios con esta misma expresión antes de leer el JSON (SupportHelpers.swift).
limpio = re.sub(r'((\s|,)/\*[\s\S]*?\*/)|(( |, ")//.*)', "", texto)
try:
    datos = json.loads(limpio)
except ValueError as e:
    bloqueo("MTMR 0.27 no podría leer el preset (%s) y se cerraría al arrancar" % e)
if not isinstance(datos, list):
    bloqueo("el preset debe ser una lista [ ... ] de botones")

RED = {
    "weather": "clima: manda tu ubicación a api.openweathermap.org",
    "yandexWeather": "clima: manda tu ubicación a yandex.ru",
    "currency": "tipo de cambio: consulta api.coinbase.com",
}
OJO = {
    "dnd": "al tocarlo cambia com.apple.notificationcenterui y reinicia el Centro de notificaciones",
    "music": "lee por AppleScript la canción y las pestañas de Safari y Chrome (pedirá Automatización)",
    "upnext": "lee tu Calendario (pedirá acceso)",
}
CON_CODIGO = {"appleScriptTitledButton", "shellScriptTitledButton", "swipe"}
SISTEMA = ("/bin/", "/sbin/", "/usr/bin/", "/usr/sbin/", "/usr/libexec/", "/System/")
P_CASA = re.compile(r'(?:~|\$HOME|\$\{HOME\})(/[^\s"\'`;|&<>()$]*)')
P_ABS = re.compile(r'(?<![\w.~}/:$])(/(?:[\w.+-]+/)*[\w.+-]+)')
P_RED = re.compile(r'https?://|\b(?:curl|wget|nc|ncat|ssh|scp|sftp|rsync|ftp|telnet|nscurl)\b')
P_PYC = re.compile(r'pycache_prefix=([^\s"\'`;|&<>()]+)')

tipos, rutas, red, cache_pyc = {}, set(), set(), set()
con_codigo = 0

def cadenas(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from cadenas(v)
    elif isinstance(x, list):
        for v in x:
            yield from cadenas(v)

def corre_codigo(it):
    if it.get("type") in CON_CODIGO:
        return True
    acciones = it.get("actions") if isinstance(it.get("actions"), list) else []
    if any(isinstance(a, dict) and a.get("action") in ("shellScript", "appleScript") for a in acciones):
        return True
    return it.get("action") in ("shellScript", "appleScript") or it.get("longAction") in ("shellScript", "appleScript")

def recorrer(lista):
    global con_codigo
    for it in lista:
        if not isinstance(it, dict) or not isinstance(it.get("type"), str):
            bloqueo('hay un elemento sin "type": MTMR 0.27 se cerraría al leer el preset')
        t = it["type"]
        tipos[t] = tipos.get(t, 0) + 1
        if t == "group":
            if not isinstance(it.get("items", []), list):
                bloqueo('un "group" debe tener una lista "items"')
            recorrer(it.get("items", []))
            continue
        if corre_codigo(it):
            con_codigo += 1
        for s in cadenas(it):
            for m in P_CASA.finditer(s):
                rutas.add(casa + m.group(1))
            for m in P_ABS.finditer(s):
                rutas.add(m.group(1))
            if P_RED.search(s):
                red.add(" ".join(s.split())[:70])
            for m in P_PYC.finditer(s):
                cache_pyc.add(os.path.normpath(os.path.expanduser(m.group(1))))

recorrer(datos)

print("INFO|tipos: " + ", ".join("%s ×%d" % kv for kv in sorted(tipos.items())))
print("INFO|%d botón(es) corren bash o AppleScript, con el permiso de Accesibilidad de MTMR" % con_codigo)
for t, por_que in RED.items():
    if t in tipos:
        print("BLOQUEO|usa el widget %s (%s); la decisión es no usar nada que vaya a la red" % (t, por_que))
for t, por_que in OJO.items():
    if t in tipos:
        print("AVISO|usa el widget %s: %s" % (t, por_que))
for s in sorted(red):
    print("AVISO|algo del preset parece usar la red o abrir una dirección: %s" % s)
for d in sorted(cache_pyc):
    print("AVISO|python usa -X pycache_prefix=%s: carga de ahí el código ya compilado de su biblioteca estándar, "
          "y esa carpeta no tiene candado (quien la cambie corre código con la Accesibilidad de MTMR)" % d)
for r in sorted(rutas):
    norm = os.path.normpath(r)
    real = os.path.realpath(norm)
    destino = "" if real == norm else " (enlace a %s)" % real
    if norm in cache_pyc:
        continue
    if norm == dir_scripts:
        print("INFO|usa la carpeta scripts/ completa; solo le pongo candado a archivos con ruta completa")
    elif norm.startswith(dir_scripts + "/") or real.startswith(real_scripts + "/"):
        if not real.startswith(real_scripts + "/"):
            print("AVISO|%s es un enlace que sale de scripts/ (apunta a %s): no le pongo candado" % (norm, real))
        elif os.path.isdir(real):
            print("INFO|%s es una carpeta: no le pongo candado" % norm)
        else:
            print("SCRIPT|" + real)
    elif norm.startswith(SISTEMA):
        print("INFO|usa %s (del sistema, protegido por SIP)" % norm)
    elif norm.startswith(casa + "/"):
        print("AVISO|usa %s%s, fuera de scripts/: no le pongo candado" % (norm, destino))
    else:
        print("AVISO|usa %s%s, fuera de tu carpeta y sin protección de SIP: no le pongo candado" % (norm, destino))
PY
}

echo "MTMR 0.27 — instalación (modo: $modo)"
echo
echo "== Comprobaciones (no cambian nada) =="

if [ ! -f "$dmg" ]; then
  bloqueo "no está el DMG: $dmg"
else
  s=$(shasum -a 256 "$dmg" | awk '{print $1}')
  if [ "$s" = "$sha_dmg" ]; then ok "sha256 del DMG igual al del cask: $s"
  else bloqueo "el sha256 del DMG es $s, no el del cask ($sha_dmg)"; fi
fi

if r=$(revisar_app "$app"); then
  ok "MTMR.app: firma válida, Team ID $equipo, CDHash $cdhash (la copia auditada)"
else
  bloqueo "MTMR.app: $r"
fi

if xattr -p com.apple.quarantine "$app" >/dev/null 2>&1; then
  aviso "MTMR.app tiene marca de cuarentena: al abrirla, Gatekeeper la frenará (no está notarizada)"
else
  ok "MTMR.app sin marca de cuarentena (se bajó con curl): Gatekeeper no pedirá aprobación; la revisión es la de este script"
fi

if [ -e "$destino" ] || [ -L "$destino" ]; then
  bloqueo "ya existe $destino; no la piso. Para reinstalar, corre antes desinstalar.sh"
else
  ok "no hay otra MTMR en /Applications"
fi
[ -w /Applications ] || bloqueo "este usuario no puede escribir en /Applications"
if pgrep -U "$(id -u)" -x MTMR >/dev/null 2>&1; then bloqueo "MTMR está corriendo; ciérralo antes"; fi
if [ -e "$manifiesto" ]; then bloqueo "queda $manifiesto de una instalación anterior; corre antes desinstalar.sh"; fi
if [ -L "$dir_mtmr" ] || [ -L "$items" ]; then bloqueo "$dir_mtmr o su items.json es un enlace simbólico; revísalo a mano"; fi
if [ -e "$items" ]; then aviso "ya hay un items.json: lo respaldo en $respaldos/ antes de reemplazarlo"; fi
if defaults read "$id_app" >/dev/null 2>&1; then aviso "ya hay preferencias de MTMR ($id_app); solo cambio las de actualizaciones"; fi

scripts_a_bloquear=''
if [ ! -f "$preset" ]; then
  bloqueo "no existe el preset $preset; créalo y apruébalo antes de instalar"
elif ! xcode-select -p >/dev/null 2>&1; then
  bloqueo "no puedo revisar el preset: falta /usr/bin/python3 (Command Line Tools)"
else
  ok "preset: $preset"
  echo "      sha256 $(shasum -a 256 "$preset" | awk '{print $1}')"
  escaneo=$(escanear_preset "$preset") || escaneo='BLOQUEO|no pude revisar el preset con /usr/bin/python3'
  while IFS= read -r linea; do
    case "$linea" in
      'BLOQUEO|'*) bloqueo "${linea#BLOQUEO|}" ;;
      'AVISO|'*)   aviso "${linea#AVISO|}" ;;
      'INFO|'*)    echo "      ${linea#INFO|}" ;;
      'SCRIPT|'*)
        s=${linea#SCRIPT|}
        if [ -f "$s" ]; then
          echo "      archivo de scripts/ que usa el preset: $s (le pondré candado)"
          scripts_a_bloquear="$scripts_a_bloquear$s
"
        else
          aviso "el preset llama $s, que no existe todavía: no le pongo candado. Cuando lo crees: chmod a-w \"$s\" && chflags uchg \"$s\""
        fi ;;
    esac
  done <<EOF
$escaneo
EOF
fi

echo
if [ "$bloqueos" -gt 0 ]; then
  echo "BLOQUEADO: $bloqueos problema(s) arriba. Así no se instala."
  [ "$modo" = aplicar ] && exit 1
  echo "(Simulación: abajo, lo que haría si no hubiera bloqueos.)"
fi
[ "$preset" = "$preset_aprobado" ] || echo "(--preset solo simula: la instalación real usa $preset_aprobado)"

echo
echo "== Pasos =="
echo "1. Copiar la app a /Applications y volver a revisarla"
haz ditto "$app" "$destino"
if [ "$modo" = aplicar ]; then
  if r=$(revisar_app "$destino"); then echo "  ok: la copia de /Applications es la auditada"
  else echo "  FALLÓ: la copia de /Applications no pasó la revisión ($r); la borro"; rm -rf "$destino"; exit 1; fi
else
  echo "  haría: revisar otra vez firma, Team ID y CDHash de $destino"
fi

echo "2. Apagar las búsquedas de actualizaciones (Sparkle 1.20)"
haz defaults write "$id_app" SUFeedURL -string "$feed_apagado"
haz defaults write "$id_app" SUAutomaticallyUpdate -bool false
haz defaults write "$id_app" SUSendProfileInfo -bool false

echo "3. Poner el preset aprobado, de solo lectura y con candado (MTMR se recarga solo si el archivo cambia)"
haz mkdir -p "$dir_mtmr"
if [ -e "$items" ]; then
  respaldo="$respaldos/items-$(date +%Y%m%d-%H%M%S).json"
  haz mkdir -p "$respaldos"
  haz cp "$items" "$respaldo"
  if tiene_candado "$items"; then haz chflags nouchg "$items"; fi
  haz chmod u+w "$items"
fi
haz cp "$preset" "$items"
haz chmod 444 "$items"
haz chflags uchg "$items"

echo "4. Candado a los archivos de scripts/ que usa el preset"
[ -n "$scripts_a_bloquear" ] || echo "  (el preset no usa archivos de $dir_scripts que ya existan)"
while IFS= read -r s; do
  [ -n "$s" ] || continue
  if tiene_candado "$s"; then echo "  ya tenía candado: $s"; continue; fi
  haz chmod a-w "$s"
  haz chflags uchg "$s"
done <<EOF
$scripts_a_bloquear
EOF

echo "5. Guardar las huellas de lo que quedó con candado"
if [ "$modo" = aplicar ]; then
  { shasum -a 256 "$items"
    printf '%s' "$scripts_a_bloquear" | while IFS= read -r s; do
      if [ -n "$s" ]; then shasum -a 256 "$s"; fi
    done
  } > "$manifiesto" || { echo "  FALLÓ: no pude escribir $manifiesto"; exit 1; }
  { chmod 444 "$manifiesto" && chflags uchg "$manifiesto"; } || { echo "  FALLÓ: no pude ponerle candado a $manifiesto"; exit 1; }
  echo "  hecho: $manifiesto (con candado)"
else
  echo "  haría: escribir en $manifiesto el sha256 de items.json y de cada archivo con candado, y ponerle candado"
fi

echo
if [ "$modo" = aplicar ]; then
  echo "Listo. MTMR quedó en /Applications y NO lo abrí."
else
  echo "No cambié nada. Para hacerlo de verdad: sh \"$aqui/instalar.sh\" --aplicar"
fi
cat <<EOF
Ábrelo solo desde el Finder o Spotlight, con  open -a MTMR  o al iniciar sesión.
Desde una terminal, solo si  env | grep -E '^(DYLD_|BASH_ENV=|ENV=)'  no imprime nada.
Nunca ejecutes el binario directo (.../MTMR.app/Contents/MacOS/MTMR) ni lo arranques con variables DYLD_*:
MTMR no tiene hardened runtime y una biblioteca inyectada heredaría su permiso de Accesibilidad.

Antes de abrirlo, si aún no lo hiciste: Bloq Mayús como Escape (Configuración del Sistema > Teclado > Funciones
rápidas de teclado… > Teclas modificadoras). Es tu Esc de respaldo.

Van a saltar 4 permisos. Los 4 son esperados; acéptalos (Configuración del Sistema > Privacidad y seguridad):
  1. Accesibilidad para MTMR, al abrirlo. Sin ella no funcionan la Esc de MTMR ni las teclas de brillo y silencio.
     Si la Esc no responde después de darla, cierra MTMR y vuelve a abrirlo.
  2. Automatización para Terminal: los botones que saltan a una sesión de Claude.
  3. Automatización para System Events: los atajos de teclado (capturas, emoji, forzar salida, bloquear) y el modo oscuro.
  4. Automatización para Spotify: el botón de música.
Además, permite las notificaciones del Editor de Scripts (Configuración del Sistema > Notificaciones): las usa el
guardián de memoria; sin eso, su aviso no se ve.

La ✕ es la única salida de un panel. Si la barra se congela: ícono de MTMR en la barra de menús > Quit.
Después corre la revisión de AUDITORIA.md, sección 8 (incluye medir la memoria de MTMR a la 1 h y a las 4 h).
EOF
[ "$bloqueos" -eq 0 ] || exit 1
